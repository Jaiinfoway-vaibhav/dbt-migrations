"""Pre-flight check for Daily Briefing service.

Run this before starting the service to validate the environment.
"""

import os
import sys
import asyncio
import asyncpg
from pathlib import Path

# ANSI color codes
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"


def check_env_file():
    """Check if .env file exists."""
    print(f"\n{BLUE}Checking .env file...{RESET}")
    env_path = Path(__file__).parent / ".env"

    if env_path.exists():
        print(f"{GREEN}✓ .env file found{RESET}")
        return True
    else:
        print(f"{YELLOW}⚠ .env file not found (using defaults){RESET}")
        return True  # Not critical


def check_python_deps():
    """Check if required Python packages are installed."""
    print(f"\n{BLUE}Checking Python dependencies...{RESET}")

    required_packages = [
        "fastapi",
        "uvicorn",
        "pydantic",
        "pydantic_settings",
        "httpx",
        "asyncpg",
        "apscheduler",
    ]

    missing = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"{GREEN}✓ {package}{RESET}")
        except ImportError:
            print(f"{RED}✗ {package} not installed{RESET}")
            missing.append(package)

    if missing:
        print(f"\n{RED}Missing packages: {', '.join(missing)}{RESET}")
        print(f"{YELLOW}Install with: pip install -r requirements.txt{RESET}")
        return False

    return True


async def check_postgres():
    """Check PostgreSQL connection and schema."""
    print(f"\n{BLUE}Checking PostgreSQL connection...{RESET}")

    # Get connection params from environment
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = int(os.getenv("POSTGRES_PORT", "5432"))
    db = os.getenv("POSTGRES_DB", "intellibooks")
    user = os.getenv("POSTGRES_USER", "admin")
    password = os.getenv("POSTGRES_PASSWORD", "devpassword123")

    try:
        # Connect to database
        conn = await asyncpg.connect(
            host=host,
            port=port,
            database=db,
            user=user,
            password=password,
            timeout=5
        )

        print(f"{GREEN}✓ Connected to PostgreSQL{RESET}")
        print(f"  Host: {host}:{port}")
        print(f"  Database: {db}")

        # Check required tables
        required_tables = ["activity_stream", "daily_briefings", "entities", "insights"]

        print(f"\n{BLUE}Checking database schema...{RESET}")
        for table in required_tables:
            result = await conn.fetchval(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = $1)",
                table
            )
            if result:
                print(f"{GREEN}✓ Table '{table}' exists{RESET}")
            else:
                print(f"{RED}✗ Table '{table}' missing{RESET}")
                await conn.close()
                return False

        await conn.close()
        return True

    except asyncpg.PostgresConnectionError as e:
        print(f"{RED}✗ Cannot connect to PostgreSQL{RESET}")
        print(f"  {str(e)}")
        print(f"\n{YELLOW}Make sure Docker is running:{RESET}")
        print(f"  docker-compose -f infrastructure/docker/docker-compose.yml up -d")
        return False
    except Exception as e:
        print(f"{RED}✗ Database error: {str(e)}{RESET}")
        return False


async def check_services():
    """Check if required services are accessible."""
    print(f"\n{BLUE}Checking dependent services...{RESET}")

    import httpx

    services = [
        ("Context Aggregator", os.getenv("CONTEXT_AGGREGATOR_URL", "http://localhost:8006")),
        ("RAG Service", os.getenv("RAG_SERVICE_URL", "http://localhost:8002")),
    ]

    all_ok = True

    async with httpx.AsyncClient() as client:
        for name, url in services:
            try:
                response = await client.get(f"{url}/health", timeout=3.0)
                if response.status_code == 200:
                    print(f"{GREEN}✓ {name} is running{RESET}")
                else:
                    print(f"{YELLOW}⚠ {name} returned status {response.status_code}{RESET}")
                    all_ok = False
            except Exception as e:
                print(f"{YELLOW}⚠ {name} not accessible ({url}){RESET}")
                # Don't fail - these services might not be running yet

    return all_ok  # Always return True since these are optional


def check_port_availability():
    """Check if port 8008 is available."""
    print(f"\n{BLUE}Checking port availability...{RESET}")

    import socket

    port = int(os.getenv("DAILY_BRIEFING_PORT", "8008"))

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("0.0.0.0", port))
            print(f"{GREEN}✓ Port {port} is available{RESET}")
            return True
    except OSError:
        print(f"{RED}✗ Port {port} is already in use{RESET}")
        print(f"\n{YELLOW}Kill the process using the port or use a different port{RESET}")
        return False


async def main():
    """Run all checks."""
    print(f"\n{YELLOW}{'='*60}{RESET}")
    print(f"{YELLOW}Daily Briefing Service - Pre-Flight Check{RESET}")
    print(f"{YELLOW}{'='*60}{RESET}")

    checks = []

    # Run all checks
    checks.append(("Environment File", check_env_file()))
    checks.append(("Python Dependencies", check_python_deps()))
    checks.append(("Port Availability", check_port_availability()))
    checks.append(("PostgreSQL", await check_postgres()))
    checks.append(("Dependent Services", await check_services()))

    # Print summary
    print(f"\n{YELLOW}{'='*60}{RESET}")
    print(f"{YELLOW}Summary{RESET}")
    print(f"{YELLOW}{'='*60}{RESET}\n")

    critical_checks = ["Python Dependencies", "Port Availability", "PostgreSQL"]
    critical_passed = all(result for name, result in checks if name in critical_checks)

    for check_name, result in checks:
        is_critical = check_name in critical_checks

        if result:
            print(f"  {check_name:.<40} {GREEN}PASSED{RESET}")
        else:
            if is_critical:
                print(f"  {check_name:.<40} {RED}FAILED (Critical){RESET}")
            else:
                print(f"  {check_name:.<40} {YELLOW}WARNING{RESET}")

    print(f"\n{YELLOW}{'='*60}{RESET}")

    if critical_passed:
        print(f"{GREEN}✓ All critical checks passed!{RESET}")
        print(f"\n{GREEN}Ready to start the service:{RESET}")
        print(f"  pnpm dev:daily-briefing")
        print(f"  OR")
        print(f"  uvicorn src.main:app --reload --port 8008")
        return 0
    else:
        print(f"{RED}✗ Some critical checks failed{RESET}")
        print(f"\n{RED}Please fix the issues above before starting the service{RESET}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
