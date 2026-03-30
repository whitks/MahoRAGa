#!/usr/bin/env python3
"""Debug wrapper to capture all MCP server logs and requests."""
import sys
import subprocess
import logging
from datetime import datetime

# Setup logging to both file and console
log_file = f"mahoraga_debug_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("MahoRAGa Debug")
logger.info("Starting MahoRAGa SSE server with debug logging...")
logger.info(f"Logging to: {log_file}")

# Start the server
cmd = [
    sys.executable, "-m", "src.main",
    "--transport", "sse",
    "--port", "8001"
]

logger.info(f"Running command: {' '.join(cmd)}")
try:
    subprocess.run(cmd, check=False)
except Exception as e:
    logger.error(f"Error starting server: {e}", exc_info=True)
    sys.exit(1)
