# MahoRAGa SSE Debug Logs - Session 03/31/26

## Log Storage Location

**Primary Logs Directory:** `MahoRAGa/debug_logs/`

**Current Session Log:** `mahoraga_sse_20260331_004515.log`

## What's Being Logged

1. **Server Initialization** - FastMCP server setup and tool registration
2. **Request/Response Logging** - All HTTP requests including:
   - Request method and path
   - Request headers
   - Request body (first 500 chars)
   - Response status codes
3. **SSE Transport Events** - Server-Sent Events transport activity
4. **Error Stack Traces** - Exception details for debugging

## How to Use These Logs

When OpenCode fails to connect or tools don't work:

1. **Check the latest log file** in `debug_logs/` folder
2. **Look for ERROR or EXCEPTION lines** - these indicate problems
3. **Check the SSE transport section** for connection attempts
4. **Share the log with the debug info** when reporting issues

## Log File Naming Convention

Format: `mahoraga_sse_YYYYMMDD_HHMMSS.log`

Example: `mahoraga_sse_20260331_004515.log` = March 31, 2026 at 00:45:15

## Current Server Status

✅ Server running on `http://localhost:8001/sse`
✅ Debug logging enabled and writing to file
✅ Ready to accept OpenCode connections

## Next Steps

1. Try connecting from OpenCode again
2. Make a tool call or attempt a connection
3. Check the latest log in `debug_logs/` for what was sent/received
4. Share any ERROR messages for analysis

---
**Debug Logs Created:** 2026-03-31
**Logging Added:** RequestLoggingMiddleware + File Handler in main.py
