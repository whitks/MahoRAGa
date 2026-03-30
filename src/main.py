import argparse
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.datastructures import Headers

from fastmcp import FastMCP
from .tools import register_tools


LOGGER = logging.getLogger(__name__)

# Setup file logging for debugging
_log_file = f"mahoraga_sse_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
_file_handler = logging.FileHandler(_log_file)
_file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
logging.getLogger().addHandler(_file_handler)
logging.getLogger().setLevel(logging.DEBUG)
LOGGER.debug(f"Debug logging started to file: {_log_file}")

mcp = FastMCP("knowledge-graph")

register_tools(mcp)


def _env_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return max(minimum, int(raw))
    except ValueError:
        LOGGER.warning("Invalid %s=%r; using default=%d", name, raw, default)
        return default


DEFAULT_MAX_HTTP_BODY_BYTES = _env_int("MAHORAGA_MAX_HTTP_BODY_BYTES", 1048576)
DEFAULT_RATE_LIMIT_REQUESTS = _env_int("MAHORAGA_RATE_LIMIT_REQUESTS", 60)
DEFAULT_RATE_LIMIT_WINDOW_SECONDS = _env_int("MAHORAGA_RATE_LIMIT_WINDOW_SECONDS", 60)


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_body_bytes: int = DEFAULT_MAX_HTTP_BODY_BYTES):
        super().__init__(app)
        self.max_body_bytes = max_body_bytes

    async def dispatch(self, request: Request, call_next):
        # Skip body size checks for streaming endpoints (SSE, health checks)
        if request.url.path in ("/sse", "/health", "/metrics"):
            return await call_next(request)
        
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > self.max_body_bytes:
                    return JSONResponse(
                        {
                            "error": "request body too large",
                            "max_bytes": self.max_body_bytes,
                        },
                        status_code=413,
                    )
            except ValueError:
                return JSONResponse({"error": "invalid content-length header"}, status_code=400)

        return await call_next(request)


class SimpleRateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        max_requests: int = DEFAULT_RATE_LIMIT_REQUESTS,
        window_seconds: int = DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
    ):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._request_times: dict[str, deque[float]] = {}

    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for streaming endpoints (SSE, health checks)
        if request.url.path in ("/sse", "/health", "/metrics"):
            return await call_next(request)
        
        client_host = request.client.host if request.client else "unknown"
        now = time.monotonic()

        with self._lock:
            history = self._request_times.setdefault(client_host, deque())
            cutoff = now - self.window_seconds
            while history and history[0] <= cutoff:
                history.popleft()

            if len(history) >= self.max_requests:
                return JSONResponse(
                    {
                        "error": "rate limit exceeded",
                        "limit": self.max_requests,
                        "window_seconds": self.window_seconds,
                    },
                    status_code=429,
                )

            history.append(now)

        return await call_next(request)


class ErrorSanitizationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except Exception:
            LOGGER.exception("Unhandled HTTP transport error")
            return JSONResponse({"error": "internal server error"}, status_code=500)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all incoming requests and responses for debugging."""
    async def dispatch(self, request: Request, call_next):
        # Log incoming request
        LOGGER.info(f"→ {request.method} {request.url.path}")
        LOGGER.debug(f"  Headers: {dict(request.headers)}")
        
        try:
            body = await request.body()
            if body:
                LOGGER.debug(f"  Body: {body[:500].decode('utf-8', errors='ignore')}")
        except Exception:
            pass
        
        # Call next middleware/handler
        response = await call_next(request)
        
        # Log response
        LOGGER.info(f"← {response.status_code} {request.url.path}")
        return response


def _http_middleware() -> list[Middleware]:
    return [
        Middleware(ErrorSanitizationMiddleware),
        Middleware(RequestLoggingMiddleware),
        Middleware(SimpleRateLimitMiddleware),
        Middleware(BodySizeLimitMiddleware),
    ]


def _add_health_check_routes(app):
    """Add health check routes to the app."""
    from starlette.routing import Route
    from starlette.responses import PlainTextResponse
    
    async def health(request):
        return PlainTextResponse("OK")
    
    if not hasattr(app, 'routes') or not any(r.path == '/health' for r in app.routes if hasattr(r, 'path')):
        if hasattr(app, 'add_route'):
            app.add_route('/health', health, methods=['GET'])
    
    return app


def main() -> None:
    """Entry point for the MCP server CLI.

    Supports multiple transports:
      - stdio   (default) : one client per process (classic MCP)
      - sse              : shared HTTP server, multiple clients can connect
      - streamable-http  : modern bidirectional HTTP (recommended for multi-client)

    Usage:
      mahoraga-kg                          # stdio (default)
      mahoraga-kg --transport sse          # SSE on port 8000
      mahoraga-kg --transport sse --port 8080
    """
    parser = argparse.ArgumentParser(
        prog="mahoraga-kg",
        description="MahoRAGa Knowledge-Graph MCP Server",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="Transport protocol (default: stdio). Use 'sse' or 'streamable-http' to run a shared server that multiple clients can connect to simultaneously.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host to bind the HTTP server to (default: 127.0.0.1). Only used with sse/streamable-http.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for the HTTP server (default: 8000). Only used with sse/streamable-http.",
    )
    args = parser.parse_args()

    if args.transport == "stdio":
        mcp.run(transport="stdio")
    else:
        # SSE transport doesn't work well with Starlette middleware; use it only for UDP/HTTP
        middleware = _http_middleware() if args.transport != "sse" else []
        mcp.run(
            transport=args.transport,
            host=args.host,
            port=args.port,
            middleware=middleware,
        )


if __name__ == "__main__":
    main()
