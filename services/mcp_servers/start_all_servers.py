#!/usr/bin/env python3
"""Start all MCP servers in a single container."""

import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# MCP server mapping: service-name -> module-path
# Only include servers that actually exist in src/
MCP_SERVERS: Dict[str, str] = {
    "github-mcp": "services.mcp-servers.src.github_server:app",
    "slack-mcp": "services.mcp-servers.src.slack_server:app",
    "teams-mcp": "services.mcp-servers.src.teams_server:app",
    "gmail-mcp": "services.mcp-servers.src.gmail_server:app",
    "clickup-mcp": "services.mcp-servers.src.clickup_server:app",
    "notion-mcp": "services.mcp-servers.src.notion_server:app",
    "jira-mcp": "services.mcp-servers.src.jira_server:app",
    "drive-mcp": "services.mcp-servers.src.drive_server:app",
    "azure-devops-mcp": "services.mcp-servers.src.azure_devops_server:app",
    "zoho-mail-mcp": "services.mcp-servers.src.zoho_mail_server:app",
    "zoom-mcp": "services.mcp-servers.src.zoom_server:app",
}


def load_ports() -> Dict[str, int]:
    """Load port configuration from ports.json."""
    # Try multiple possible locations
    possible_paths = [
        Path("/ports.json"),  # Docker container path (mounted separately)
        Path("/app/ports.json"),  # Docker container path (copied in Dockerfile)
        Path(__file__).parent.parent.parent / "packages" / "core" / "ports.json",  # Relative from workspace root
    ]
    
    ports_path = None
    for path in possible_paths:
        if path.exists():
            ports_path = path
            break
    
    if not ports_path:
        logger.error(f"ports.json not found. Tried: {[str(p) for p in possible_paths]}")
        return {}
    
    logger.info(f"Loading ports from: {ports_path}")
    with open(ports_path, "r") as f:
        config = json.load(f)
    
    return config.get("mcp", {})


def start_server(service_name: str, module_path: str, port: int) -> subprocess.Popen:
    """Start a single MCP server."""
    logger.info(f"🚀 Starting {service_name} on port {port}...")
    
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        module_path,
        "--host",
        "0.0.0.0",
        "--port",
        str(port),
    ]
    
    env = os.environ.copy()
    env["PYTHONPATH"] = "/app"
    
    process = subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    
    return process


def main():
    """Start all MCP servers."""
    logger.info("📦 Starting all MCP servers...")
    
    # Load port configuration
    ports = load_ports()
    if not ports:
        logger.error("❌ No MCP ports found in ports.json")
        sys.exit(1)
    
    # Start all servers
    processes: List[subprocess.Popen] = []
    started_servers: List[tuple[str, int]] = []
    
    # Only start servers that are in both MCP_SERVERS and ports.json
    for service_name, module_path in MCP_SERVERS.items():
        port = ports.get(service_name)
        if not port:
            logger.debug(f"⚠️  No port found for {service_name} in ports.json, skipping...")
            continue
        
        try:
            process = start_server(service_name, module_path, port)
            processes.append(process)
            started_servers.append((service_name, port))
            time.sleep(0.5)  # Small delay between starts
        except Exception as e:
            logger.error(f"❌ Failed to start {service_name}: {e}")
    
    if not started_servers:
        logger.error("❌ No MCP servers started!")
        sys.exit(1)
    
    logger.info(f"✅ Started {len(started_servers)} MCP server(s):")
    for service_name, port in started_servers:
        logger.info(f"   - {service_name}: http://0.0.0.0:{port}")
    
    # Wait for all processes (or until one exits)
    try:
        while True:
            # Check if any process has died
            for i, process in enumerate(processes):
                if process.poll() is not None:
                    service_name, port = started_servers[i]
                    logger.error(f"❌ {service_name} (port {port}) exited with code {process.returncode}")
                    # Read output for debugging
                    if process.stdout:
                        output = process.stdout.read()
                        if output:
                            logger.error(f"Output from {service_name}:\n{output}")
                    # Don't exit immediately, let others continue
                    # But log the failure
            
            # Sleep a bit before checking again
            time.sleep(5)
            
    except KeyboardInterrupt:
        logger.info("\n🛑 Shutting down all MCP servers...")
        for process in processes:
            process.terminate()
        
        # Wait for graceful shutdown
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        
        logger.info("✅ All servers stopped")
        sys.exit(0)


if __name__ == "__main__":
    main()

