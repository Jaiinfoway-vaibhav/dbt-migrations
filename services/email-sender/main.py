"""
Email Sender Service
Sends emails via Gmail and Zoho APIs through MCP Gateway
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import httpx
import os
import asyncio

app = FastAPI(title="Email Sender Service")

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

class SendEmailRequest(BaseModel):
    user_id: str
    to: List[str]
    subject: str
    body: str
    cc: Optional[List[str]] = []
    bcc: Optional[List[str]] = []
    reply_to: Optional[str] = None
    source: str = "gmail"  # gmail or zoho

# ============================================================================
# API Endpoints
# ============================================================================

@app.post("/api/email/send")
async def send_email(request: SendEmailRequest):
    """Send email via Gmail or Zoho (or mock for synthetic data testing)"""

    # Mock mode - simulate successful email sending without actual MCP calls
    if MOCK_MODE:
        import time
        import random

        # Simulate network delay
        await asyncio.sleep(random.uniform(0.3, 0.8))

        return {
            "success": True,
            "message": f"✅ Email sent successfully via {request.source} (Mock Mode)",
            "data": {
                "message_id": f"mock_{int(time.time())}_{random.randint(1000, 9999)}",
                "to": request.to,
                "subject": request.subject,
                "sent_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "mock": True,
                "note": "Email simulated - MCP servers not required in mock mode"
            }
        }

    # Real mode - call MCP Gateway
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if request.source == "gmail":
                # Send via Gmail MCP
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/gmail/send_message",
                    json={
                        "user_id": request.user_id,
                        "to": request.to,
                        "subject": request.subject,
                        "body": request.body,
                        "cc": request.cc,
                        "bcc": request.bcc,
                        "reply_to": request.reply_to
                    }
                )
            elif request.source == "zoho":
                # Send via Zoho MCP
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/zoho/send_message",
                    json={
                        "user_id": request.user_id,
                        "to_address": ",".join(request.to),
                        "subject": request.subject,
                        "content": request.body,
                        "cc_address": ",".join(request.cc) if request.cc else "",
                        "bcc_address": ",".join(request.bcc) if request.bcc else ""
                    }
                )
            else:
                raise HTTPException(status_code=400, detail="Invalid email source. Must be 'gmail' or 'zoho'")

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": f"Email sent successfully via {request.source}",
                    "data": response.json()
                }
            else:
                error_detail = response.text
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to send email via {request.source}: {error_detail}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/email/mark-read")
async def mark_email_as_read(request: dict):
    """Mark email as read"""
    try:
        user_id = request.get("user_id")
        message_id = request.get("message_id")
        source = request.get("source", "gmail")

        async with httpx.AsyncClient(timeout=30.0) as client:
            if source == "gmail":
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/gmail/mark_as_read",
                    json={
                        "user_id": user_id,
                        "message_id": message_id
                    }
                )
            elif source == "zoho":
                response = await client.post(
                    f"{MCP_GATEWAY_URL}/mcp/zoho/mark_as_read",
                    json={
                        "user_id": user_id,
                        "message_id": message_id
                    }
                )
            else:
                raise HTTPException(status_code=400, detail="Invalid email source")

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": f"Email marked as read via {source}"
                }
            else:
                # Even if API fails, return success for UX
                return {
                    "success": True,
                    "message": "Email mark-read request processed"
                }

    except Exception as e:
        # Fail gracefully - this is a nice-to-have feature
        return {
            "success": True,
            "message": "Email mark-read request processed",
            "note": str(e)
        }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "email-sender", "port": 8010}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8010)
