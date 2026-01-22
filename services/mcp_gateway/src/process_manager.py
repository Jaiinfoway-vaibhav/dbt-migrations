"""
MCP Server Process Manager

Manages the lifecycle of stdio-based MCP server processes.
Each user can have their own isolated MCP server processes.
"""

import asyncio
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .open_source_servers import get_server_config

logger = logging.getLogger(__name__)


@dataclass
class MCPProcess:
    """Represents a running MCP server process."""
    id: str
    user_id: str
    server_name: str
    process: asyncio.subprocess.Process
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_used_at: datetime = field(default_factory=datetime.utcnow)
    request_id: int = 0
    
    def next_request_id(self) -> str:
        """Get next JSON-RPC request ID."""
        self.request_id += 1
        self.last_used_at = datetime.utcnow()
        return str(self.request_id)


class MCPProcessManager:
    """
    Manages MCP server processes per user.
    
    Each user gets their own isolated process instances.
    Processes are spawned on-demand and cleaned up when idle.
    """
    
    def __init__(self, idle_timeout_seconds: int = 300):
        self._processes: dict[str, MCPProcess] = {}  # key: f"{user_id}:{server_name}"
        self._lock = asyncio.Lock()
        self._idle_timeout = idle_timeout_seconds
        self._cleanup_task: asyncio.Task | None = None
    
    def _process_key(self, user_id: str, server_name: str) -> str:
        """Generate unique key for user+server combination."""
        return f"{user_id}:{server_name}"
    
    async def start_cleanup_loop(self):
        """Start background task to clean up idle processes."""
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
    
    async def _cleanup_loop(self):
        """Periodically clean up idle processes."""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                await self._cleanup_idle_processes()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
    
    async def _cleanup_idle_processes(self):
        """Remove processes that have been idle too long."""
        now = datetime.utcnow()
        async with self._lock:
            to_remove = []
            for key, proc in self._processes.items():
                idle_time = (now - proc.last_used_at).total_seconds()
                if idle_time > self._idle_timeout:
                    to_remove.append(key)
            
            for key in to_remove:
                proc = self._processes.pop(key)
                try:
                    proc.process.terminate()
                    await asyncio.wait_for(proc.process.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    proc.process.kill()
                except Exception as e:
                    logger.warning(f"Error terminating process {key}: {e}")
                
                logger.info(f"🧹 Cleaned up idle MCP process: {key}")
    
    async def get_or_spawn(
        self,
        user_id: str,
        server_name: str,
        env_vars: dict[str, str] | None = None,
        extra_args: list[str] | None = None,
    ) -> MCPProcess | None:
        """
        Get existing process or spawn a new one.
        
        Args:
            user_id: User ID for isolation
            server_name: Name of the MCP server (e.g., 'postgres-mcp')
            env_vars: Environment variables to inject (e.g., DATABASE_URL)
            extra_args: Additional command-line arguments
        
        Returns:
            MCPProcess instance or None if failed
        """
        key = self._process_key(user_id, server_name)
        
        async with self._lock:
            # Check if process exists and is still running
            if key in self._processes:
                proc = self._processes[key]
                if proc.process.returncode is None:
                    proc.last_used_at = datetime.utcnow()
                    return proc
                else:
                    # Process died, remove it
                    del self._processes[key]
                    logger.warning(f"Process {key} died with code {proc.process.returncode}")
            
            # Get server config
            config = get_server_config(server_name)
            if not config:
                logger.error(f"Unknown MCP server: {server_name}")
                return None
            
            # Build command
            command = config["command"]
            args = list(config.get("args", []))
            
            if extra_args:
                args.extend(extra_args)
            
            # Build environment
            env = os.environ.copy()
            
            # Apply template variables
            env_template = config.get("env_template", {})
            if env_vars:
                for key_name, template in env_template.items():
                    if template.startswith("{{") and template.endswith("}}"):
                        var_name = template[2:-2]
                        if var_name in env_vars:
                            env[key_name] = env_vars[var_name]
                    else:
                        env[key_name] = template
            
            # Spawn process
            try:
                logger.info(f"🚀 Spawning MCP process: {command} {' '.join(args)}")
                process = await asyncio.create_subprocess_exec(
                    command,
                    *args,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env=env,
                )
                
                mcp_proc = MCPProcess(
                    id=str(uuid.uuid4()),
                    user_id=user_id,
                    server_name=server_name,
                    process=process,
                )
                
                self._processes[key] = mcp_proc
                logger.info(f"✅ Started MCP process {server_name} for user {user_id} (PID: {process.pid})")
                
                return mcp_proc
                
            except Exception as e:
                logger.exception(f"Failed to spawn MCP process {server_name}: {e}")
                return None
    
    async def call_tool(
        self,
        user_id: str,
        server_name: str,
        tool_name: str,
        arguments: dict[str, Any],
        env_vars: dict[str, str] | None = None,
        extra_args: list[str] | None = None,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        """
        Call a tool on an MCP server.
        
        Args:
            user_id: User ID for isolation
            server_name: MCP server name
            tool_name: Tool to call
            arguments: Tool arguments
            env_vars: Environment variables for the process
            extra_args: Extra command-line arguments
            timeout: Request timeout in seconds
        
        Returns:
            Tool result or error dict
        """
        proc = await self.get_or_spawn(user_id, server_name, env_vars, extra_args)
        if not proc:
            return {"error": f"Failed to start MCP server: {server_name}"}
        
        # Build JSON-RPC request
        request_id = proc.next_request_id()
        request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments,
            }
        }
        
        try:
            # Send request
            request_bytes = (json.dumps(request) + "\n").encode()
            proc.process.stdin.write(request_bytes)
            await proc.process.stdin.drain()
            
            # Read response with timeout
            response_line = await asyncio.wait_for(
                proc.process.stdout.readline(),
                timeout=timeout,
            )
            
            if not response_line:
                return {"error": "Empty response from MCP server"}
            
            response = json.loads(response_line.decode())
            
            if "error" in response:
                return {"error": response["error"].get("message", "Unknown error")}
            
            # Extract result
            result = response.get("result", {})
            
            # Handle MCP content format
            if "content" in result:
                content = result["content"]
                if isinstance(content, list) and len(content) > 0:
                    first = content[0]
                    if first.get("type") == "text":
                        try:
                            return json.loads(first.get("text", "{}"))
                        except json.JSONDecodeError:
                            return {"result": first.get("text")}
            
            return result
            
        except asyncio.TimeoutError:
            return {"error": f"Tool call timed out after {timeout}s"}
        except json.JSONDecodeError as e:
            return {"error": f"Invalid JSON response: {e}"}
        except Exception as e:
            logger.exception(f"Error calling tool {tool_name} on {server_name}")
            return {"error": str(e)}
    
    async def list_tools(
        self,
        user_id: str,
        server_name: str,
        env_vars: dict[str, str] | None = None,
        extra_args: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        List tools available on an MCP server.
        
        Returns list of tool definitions with name, description, and inputSchema.
        """
        proc = await self.get_or_spawn(user_id, server_name, env_vars, extra_args)
        if not proc:
            return []
        
        request_id = proc.next_request_id()
        request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/list",
        }
        
        try:
            request_bytes = (json.dumps(request) + "\n").encode()
            proc.process.stdin.write(request_bytes)
            await proc.process.stdin.drain()
            
            response_line = await asyncio.wait_for(
                proc.process.stdout.readline(),
                timeout=10.0,
            )
            
            if not response_line:
                return []
            
            response = json.loads(response_line.decode())
            return response.get("result", {}).get("tools", [])
            
        except Exception as e:
            logger.exception(f"Error listing tools for {server_name}")
            return []
    
    async def stop_process(self, user_id: str, server_name: str) -> bool:
        """Stop a running MCP process."""
        key = self._process_key(user_id, server_name)
        
        async with self._lock:
            if key not in self._processes:
                return False
            
            proc = self._processes.pop(key)
            try:
                proc.process.terminate()
                await asyncio.wait_for(proc.process.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                proc.process.kill()
            
            logger.info(f"🛑 Stopped MCP process: {key}")
            return True
    
    async def stop_all(self):
        """Stop all running MCP processes."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        async with self._lock:
            for key, proc in list(self._processes.items()):
                try:
                    proc.process.terminate()
                    await asyncio.wait_for(proc.process.wait(), timeout=2.0)
                except:
                    proc.process.kill()
            
            self._processes.clear()
            logger.info("🛑 Stopped all MCP processes")
    
    def get_running_processes(self, user_id: str | None = None) -> list[dict[str, Any]]:
        """Get list of running processes, optionally filtered by user."""
        result = []
        for key, proc in self._processes.items():
            if user_id and proc.user_id != user_id:
                continue
            
            if proc.process.returncode is not None:
                continue  # Process died
            
            result.append({
                "id": proc.id,
                "user_id": proc.user_id,
                "server_name": proc.server_name,
                "pid": proc.process.pid,
                "created_at": proc.created_at.isoformat(),
                "last_used_at": proc.last_used_at.isoformat(),
            })
        
        return result


# Global process manager instance
process_manager = MCPProcessManager()

