"""
Message Sender Service
Sends Slack messages via MCP Gateway
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import httpx
import os
import asyncio

app = FastAPI(title="Message Sender Service")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# MCP Gateway URL
MCP_GATEWAY_URL = os.getenv("MCP_GATEWAY_URL", "http://localhost:8003")

# Mock mode for synthetic data testing (no actual MCP calls)
MOCK_MODE = os.getenv("MOCK_MODE", "true").lower() == "true"

# ============================================================================
# Models
# ============================================================================

class SendMessageRequest(BaseModel):
    user_id: str
    channel: str
    text: str
    thread_ts: Optional[str] = None  # For replying in threads

# ============================================================================
# API Endpoints
# ============================================================================

@app.post("/api/message/send")
async def send_slack_message(request: SendMessageRequest):
    """Send Slack message (or mock for synthetic data testing)"""

    # Mock mode - simulate successful message sending without actual MCP calls
    if MOCK_MODE:
        import time
        import random

        # Simulate network delay
        await asyncio.sleep(random.uniform(0.2, 0.6))

        return {
            "success": True,
            "message": f"✅ Message sent successfully to #{request.channel} (Mock Mode)",
            "data": {
                "message_id": f"mock_{int(time.time())}_{random.randint(1000, 9999)}",
                "channel": request.channel,
                "text": request.text[:100] + "..." if len(request.text) > 100 else request.text,
                "thread_ts": request.thread_ts,
                "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "mock": True,
                "note": "Message simulated - MCP servers not required in mock mode"
            }
        }

    # Real mode - call MCP Gateway
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/slack/post_message",
                json={
                    "user_id": request.user_id,
                    "channel": request.channel,
                    "text": request.text,
                    "thread_ts": request.thread_ts
                }
            )

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Message sent successfully to Slack",
                    "data": response.json()
                }
            else:
                error_detail = response.text
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to send Slack message: {error_detail}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "message-sender", "port": 8011}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8011)
