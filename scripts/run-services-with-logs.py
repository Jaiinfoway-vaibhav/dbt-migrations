#!/usr/bin/env python3
"""
Python-based service supervisor with automatic log capture.

This script:
- Runs all services defined in package.json's dev:all
- Captures stdout/stderr from each service
- Writes logs to individual files per service
- Clears previous logs when starting services
- Handles graceful shutdown on Ctrl+C
- Checks and kills processes on ports if needed

Usage: python scripts/run-services-with-logs.py
"""

import json
import os
import sys
import subprocess
import signal
import time
import platform
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from threading import Thread
import queue


# Get workspace root (parent of scripts directory)
WORKSPACE_ROOT = Path(__file__).parent.parent
PORTS_JSON = WORKSPACE_ROOT / "packages" / "core" / "ports.json"
LOGS_DIR = WORKSPACE_ROOT / "logs"
LOGS_DIR.mkdir(exist_ok=True)


# Service definitions matching package.json dev:all
SERVICES = {
    "ws": {
        "command": ["node", "scripts/run-python-service.js", "websocket"],
        "type": "python",
        "service_name": "websocket",
    },
    "agents": {
        "command": ["node", "scripts/run-python-service.js", "agents"],
        "type": "python",
        "service_name": "agents",
    },
    "rag": {
        "command": ["node", "scripts/run-python-service.js", "rag"],
        "type": "python",
        "service_name": "rag",
    },
    "agent_factory": {
        "command": ["node", "scripts/run-python-service.js", "agent_factory"],
        "type": "python",
        "service_name": "agent_factory",
    },
    "docs": {
        "command": ["pnpm", "--filter", "@intellibooks/docs", "start"],
        "type": "node",
    },
    "ctx": {
        "command": ["node", "scripts/run-python-service.js", "context-aggregator"],
        "type": "python",
        "service_name": "context-aggregator",
    },
    "mcp-gw": {
        "command": ["node", "scripts/run-python-service.js", "mcp-gateway"],
        "type": "python",
        "service_name": "mcp-gateway",
    },
    "briefing": {
        "command": ["node", "scripts/run-python-service.js", "daily-briefing"],
        "type": "python",
        "service_name": "daily-briefing",
    },
    "intel": {
        "command": ["node", "scripts/run-python-service.js", "intelligence-engine"],
        "type": "python",
        "service_name": "intelligence-engine",
    },
    "comm": {
        "command": ["node", "scripts/run-python-service.js", "communication-service"],
        "type": "python",
        "service_name": "communication-service",
    },
    "kg": {
        "command": ["node", "scripts/run-python-service.js", "knowledge-graph"],
        "type": "python",
        "service_name": "knowledge-graph",
    },
    "migration": {
        "command": ["node", "scripts/run-python-service.js", "migration"],
        "type": "python",
        "service_name": "migration",
    },
}


def load_ports() -> Dict:
    """Load port configuration from ports.json"""
    try:
        with open(PORTS_JSON, 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"❌ Failed to load ports.json: {e}")
        sys.exit(1)


def check_port_in_use(port: int) -> Optional[int]:
    """Check if a port is in use and return PID if so"""
    try:
        if platform.system() == "Windows":
            result = subprocess.run(
                f'netstat -ano | findstr :{port}',
                shell=True,
                capture_output=True,
                text=True
            )
            if result.stdout:
                for line in result.stdout.strip().split('\n'):
                    parts = line.strip().split()
                    if len(parts) > 1 and parts[1] == "LISTENING":
                        pid = parts[-1]
                        if pid.isdigit() and pid != '0':
                            return int(pid)
        else:
            # Linux/macOS
            try:
                result = subprocess.run(
                    f'ss -tlnp 2>/dev/null | grep :{port} | grep LISTEN',
                    shell=True,
                    capture_output=True,
                    text=True
                )
                if result.stdout:
                    import re
                    match = re.search(r'pid=(\d+)', result.stdout)
                    if match:
                        return int(match.group(1))
            except:
                try:
                    result = subprocess.run(
                        f'lsof -ti:{port} -sTCP:LISTEN 2>/dev/null',
                        shell=True,
                        capture_output=True,
                        text=True
                    )
                    if result.stdout.strip():
                        return int(result.stdout.strip().split('\n')[0])
                except:
                    pass
    except Exception:
        pass
    return None


def kill_process(pid: int) -> bool:
    """Kill a process by PID"""
    try:
        if platform.system() == "Windows":
            subprocess.run(f'taskkill /F /PID {pid}', shell=True, capture_output=True)
        else:
            subprocess.run(f'kill -9 {pid}', shell=True, capture_output=True)
        return True
    except Exception:
        return False


def find_python() -> str:
    """Find Python executable (.venv or system)"""
    venv_python = WORKSPACE_ROOT / ".venv" / ("Scripts" if platform.system() == "Windows" else "bin") / ("python.exe" if platform.system() == "Windows" else "python3")
    
    if venv_python.exists():
        return str(venv_python)
    
    return "python3" if platform.system() != "Windows" else "python"


class ServiceSupervisor:
    """Supervises multiple services with log capture"""
    
    def __init__(self):
        self.processes: Dict[str, subprocess.Popen] = {}
        self.log_files: Dict[str, Path] = {}
        self.running = True
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle Ctrl+C gracefully"""
        print("\n\n🛑 Shutting down all services...")
        self.running = False
        self.stop_all()
        sys.exit(0)
    
    def _log_writer(self, service_name: str, stream, log_file: Path):
        """Write stream output to log file"""
        with open(log_file, 'a', encoding='utf-8') as f:
            while self.running:
                try:
                    line = stream.readline()
                    if not line:
                        break
                    f.write(line)
                    f.flush()
                except Exception:
                    break
    
    def start_service(self, name: str, config: Dict, ports: Dict) -> bool:
        """Start a single service with log capture"""
        service_name = config.get("service_name", name)
        command = config["command"]
        
        # Get log file path
        log_file = LOGS_DIR / f"{service_name}.log"
        self.log_files[name] = log_file
        
        # Clear previous logs by truncating the file
        if log_file.exists():
            log_file.unlink()  # Delete the old log file
        log_file.touch()  # Create a new empty log file
        
        # Check port if it's a Python service
        if config["type"] == "python" and service_name in ports.get("services", {}):
            port = ports["services"][service_name]
            existing_pid = check_port_in_use(port)
            if existing_pid:
                print(f"⚠️  Port {port} in use by PID {existing_pid}, killing...")
                if kill_process(existing_pid):
                    time.sleep(1)  # Wait for port to be released
                else:
                    print(f"❌ Failed to kill process on port {port}")
                    return False
        
        print(f"🚀 Starting {name} ({service_name})...")
        print(f"📝 Logs: {log_file}")
        
        try:
            # Set up environment
            env = os.environ.copy()
            workspace_root = str(WORKSPACE_ROOT)
            if "PYTHONPATH" in env:
                separator = ";" if platform.system() == "Windows" else ":"
                env["PYTHONPATH"] = f"{workspace_root}{separator}{env['PYTHONPATH']}"
            else:
                env["PYTHONPATH"] = workspace_root
            
            # Start process with log capture
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                env=env,
                cwd=WORKSPACE_ROOT,
                shell=True,
                start_new_session=True,
            )
            
            self.processes[name] = process
            
            # Start log writer thread
            thread = Thread(
                target=self._log_writer,
                args=(name, process.stdout, log_file),
                daemon=True
            )
            thread.start()
            
            print(f"✅ {name} started (PID: {process.pid})")
            return True
            
        except Exception as e:
            print(f"❌ Failed to start {name}: {e}")
            return False
    
    def stop_all(self):
        """Stop all running services"""
        for name, process in self.processes.items():
            if process.poll() is None:  # Still running
                print(f"🛑 Stopping {name}...")
                try:
                    process.terminate()
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                except Exception as e:
                    print(f"⚠️  Error stopping {name}: {e}")
    
    def run(self):
        """Run all services"""
        ports = load_ports()
        
        print("=" * 60)
        print("🚀 Starting all services with log capture")
        print(f"📁 Logs directory: {LOGS_DIR}")
        print("=" * 60)
        print()
        
        # Start all services
        for name, config in SERVICES.items():
            self.start_service(name, config, ports)
            time.sleep(0.5)  # Small delay between starts
        
        print()
        print("=" * 60)
        print("✅ All services started!")
        print(f"📝 View logs: tail -f {LOGS_DIR}/*.log")
        print("🛑 Press Ctrl+C to stop all services")
        print("=" * 60)
        print()
        
        # Monitor processes
        try:
            while self.running:
                for name, process in list(self.processes.items()):
                    if process.poll() is not None:  # Process exited
                        exit_code = process.returncode
                        if exit_code != 0:
                            print(f"⚠️  {name} exited with code {exit_code}")
                        self.processes.pop(name, None)
                
                if not self.processes:
                    print("ℹ️  All services stopped")
                    break
                
                time.sleep(1)
                
        except KeyboardInterrupt:
            pass
        finally:
            self.stop_all()


def main():
    """Main entry point"""
    supervisor = ServiceSupervisor()
    supervisor.run()


if __name__ == "__main__":
    main()
