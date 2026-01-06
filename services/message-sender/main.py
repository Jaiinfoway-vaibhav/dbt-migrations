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
    """Send Slack message"""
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
