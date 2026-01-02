"""Test script for Daily Briefing service.

This script validates that the service is running correctly and all endpoints work.
"""

import asyncio
import httpx
from datetime import datetime
import sys

# Service configuration
SERVICE_URL = "http://localhost:8008"
TEST_USER_ID = "test_user_001"

# ANSI color codes
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
RESET = "\033[0m"


async def test_health():
    """Test health endpoint."""
    print(f"\n{BLUE}Testing health endpoint...{RESET}")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{SERVICE_URL}/health", timeout=5.0)
            if response.status_code == 200:
                data = response.json()
                print(f"{GREEN}✓ Health check passed{RESET}")
                print(f"  Service: {data.get('service')}")
                print(f"  Version: {data.get('version')}")
                print(f"  Status: {data.get('status')}")
                return True
            else:
                print(f"{RED}✗ Health check failed: {response.status_code}{RESET}")
                return False
        except Exception as e:
            print(f"{RED}✗ Cannot connect to service: {e}{RESET}")
            return False


async def test_generate_briefing():
    """Test briefing generation."""
    print(f"\n{BLUE}Testing briefing generation...{RESET}")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{SERVICE_URL}/api/daily-briefing/generate",
                params={"user_id": TEST_USER_ID, "hours": 24},
                timeout=30.0,
            )
            if response.status_code == 200:
                data = response.json()
                print(f"{GREEN}✓ Briefing generated successfully{RESET}")
                print(f"  Briefing ID: {data.get('briefing_id')}")
                print(f"  Activities collected: {data.get('activities_collected')}")
                summary = data.get('summary', {}).get('counts', {})
                print(f"  Total activities: {summary.get('total_activities', 0)}")
                print(f"  Emails: {summary.get('emails', 0)}")
                print(f"  Messages: {summary.get('messages', 0)}")
                print(f"  Tasks: {summary.get('tasks', 0)}")
                print(f"  Meetings: {summary.get('meetings', 0)}")
                print(f"  Documents: {summary.get('documents', 0)}")
                return True
            else:
                print(f"{RED}✗ Failed to generate briefing: {response.status_code}{RESET}")
                print(f"  {response.text}")
                return False
        except Exception as e:
            print(f"{RED}✗ Error generating briefing: {e}{RESET}")
            return False


async def test_get_activities():
    """Test activities endpoint."""
    print(f"\n{BLUE}Testing activities endpoint...{RESET}")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                f"{SERVICE_URL}/api/activities",
                params={"user_id": TEST_USER_ID, "hours": 24, "limit": 10},
                timeout=10.0,
            )
            if response.status_code == 200:
                data = response.json()
                print(f"{GREEN}✓ Activities retrieved successfully{RESET}")
                print(f"  Count: {data.get('count')}")
                summary = data.get('summary', {})
                print(f"  Total: {summary.get('total', 0)}")
                by_type = summary.get('by_type', {})
                if by_type:
                    print(f"  By type: {', '.join([f'{k}: {v}' for k, v in by_type.items()])}")
                return True
            else:
                print(f"{RED}✗ Failed to get activities: {response.status_code}{RESET}")
                return False
        except Exception as e:
            print(f"{RED}✗ Error getting activities: {e}{RESET}")
            return False


async def test_get_insights():
    """Test insights endpoint."""
    print(f"\n{BLUE}Testing insights endpoint...{RESET}")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                f"{SERVICE_URL}/api/insights",
                params={"user_id": TEST_USER_ID, "status": "new"},
                timeout=10.0,
            )
            if response.status_code == 200:
                data = response.json()
                print(f"{GREEN}✓ Insights retrieved successfully{RESET}")
                print(f"  Count: {data.get('count')}")
                summary = data.get('summary', {})
                by_type = summary.get('by_type', {})
                if by_type:
                    print(f"  By type: {', '.join([f'{k}: {v}' for k, v in by_type.items()])}")
                return True
            else:
                print(f"{RED}✗ Failed to get insights: {response.status_code}{RESET}")
                return False
        except Exception as e:
            print(f"{RED}✗ Error getting insights: {e}{RESET}")
            return False


async def test_get_stats():
    """Test stats endpoint."""
    print(f"\n{BLUE}Testing stats endpoint...{RESET}")
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                f"{SERVICE_URL}/api/stats",
                params={"user_id": TEST_USER_ID, "days": 7},
                timeout=10.0,
            )
            if response.status_code == 200:
                data = response.json()
                print(f"{GREEN}✓ Stats retrieved successfully{RESET}")
                stats = data.get('stats', {})
                print(f"  Total activities: {stats.get('total_activities', 0)}")
                print(f"  Daily average: {stats.get('daily_average', 0)}")
                by_type = stats.get('by_type', {})
                if by_type:
                    print(f"  By type: {', '.join([f'{k}: {v}' for k, v in by_type.items()])}")
                return True
            else:
                print(f"{RED}✗ Failed to get stats: {response.status_code}{RESET}")
                return False
        except Exception as e:
            print(f"{RED}✗ Error getting stats: {e}{RESET}")
            return False


async def main():
    """Run all tests."""
    print(f"\n{YELLOW}{'='*60}{RESET}")
    print(f"{YELLOW}Daily Briefing Service - Test Suite{RESET}")
    print(f"{YELLOW}{'='*60}{RESET}")
    print(f"\nService URL: {SERVICE_URL}")
    print(f"Test User ID: {TEST_USER_ID}")
    print(f"Timestamp: {datetime.now().isoformat()}")

    results = []

    # Run tests
    results.append(("Health Check", await test_health()))

    # Only proceed with other tests if health check passes
    if results[-1][1]:
        results.append(("Generate Briefing", await test_generate_briefing()))
        results.append(("Get Activities", await test_get_activities()))
        results.append(("Get Insights", await test_get_insights()))
        results.append(("Get Stats", await test_get_stats()))

    # Print summary
    print(f"\n{YELLOW}{'='*60}{RESET}")
    print(f"{YELLOW}Test Summary{RESET}")
    print(f"{YELLOW}{'='*60}{RESET}\n")

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for test_name, result in results:
        status = f"{GREEN}PASSED{RESET}" if result else f"{RED}FAILED{RESET}"
        print(f"  {test_name:.<40} {status}")

    print(f"\n{YELLOW}{'='*60}{RESET}")

    if passed == total:
        print(f"{GREEN}All tests passed! ({passed}/{total}){RESET}")
        print(f"\n{GREEN}✓ Daily Briefing service is running correctly!{RESET}")
        return 0
    else:
        print(f"{RED}Some tests failed ({passed}/{total}){RESET}")
        print(f"\n{RED}✗ Please check the service logs for errors{RESET}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
