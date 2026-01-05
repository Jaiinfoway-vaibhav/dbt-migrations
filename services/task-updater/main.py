"""
Task Updater Service
Updates ClickUp tasks via MCP Gateway
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
import httpx
import os

app = FastAPI(title="Task Updater Service")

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

class CompleteTaskRequest(BaseModel):
    user_id: str
    task_id: str
    status: str = "complete"

class UpdateTaskRequest(BaseModel):
    user_id: str
    task_id: str
    name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[int] = None
    due_date: Optional[str] = None

# ============================================================================
# API Endpoints
# ============================================================================

@app.post("/api/tasks/complete")
async def complete_task(request: CompleteTaskRequest):
    """Mark ClickUp task as complete"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/clickup/update_task",
                json={
                    "user_id": request.user_id,
                    "task_id": request.task_id,
                    "status": request.status
                }
            )

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Task marked as complete",
                    "data": response.json()
                }
            else:
                error_detail = response.text
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to update task: {error_detail}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/api/tasks/update")
async def update_task(request: UpdateTaskRequest):
    """Update ClickUp task details"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            # Build update payload
            update_data = {
                "user_id": request.user_id,
                "task_id": request.task_id
            }

            if request.name is not None:
                update_data["name"] = request.name
            if request.description is not None:
                update_data["description"] = request.description
            if request.status is not None:
                update_data["status"] = request.status
            if request.priority is not None:
                update_data["priority"] = request.priority
            if request.due_date is not None:
                update_data["due_date"] = request.due_date

            response = await client.post(
                f"{MCP_GATEWAY_URL}/mcp/clickup/update_task",
                json=update_data
            )

            if response.status_code == 200:
                return {
                    "success": True,
                    "message": "Task updated successfully",
                    "data": response.json()
                }
            else:
                error_detail = response.text
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to update task: {error_detail}"
                )

    except httpx.HTTPError as e:
        raise HTTPException(status_code=500, detail=f"Network error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "task-updater", "port": 8012}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8012)
