/**
 * Task API - Individual Task Operations
 */

import { NextRequest, NextResponse } from "next/server";

// Shared task storage (in production, use database)
const tasks = new Map<string, any>();

export async function GET(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const taskId = params.id;
    const task = tasks.get(taskId);

    if (!task) {
      return NextResponse.json({ error: "Task not found" }, { status: 404 });
    }

    return NextResponse.json(task);
  } catch (error) {
    console.error("[Task API] GET error:", error);
    return NextResponse.json(
      { error: "Failed to fetch task" },
      { status: 500 }
    );
  }
}

export async function PATCH(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const taskId = params.id;
    const updates = await request.json();

    const task = tasks.get(taskId);
    if (!task) {
      return NextResponse.json({ error: "Task not found" }, { status: 404 });
    }

    const updatedTask = {
      ...task,
      ...updates,
      id: taskId, // Preserve ID
      updatedAt: new Date().toISOString(),
    };

    // If completing task, add completedAt
    if (updates.status === "completed" && !task.completedAt) {
      updatedTask.completedAt = new Date().toISOString();
    }

    tasks.set(taskId, updatedTask);

    console.log("[Task API] Task updated:", taskId);
    return NextResponse.json(updatedTask);
  } catch (error) {
    console.error("[Task API] PATCH error:", error);
    return NextResponse.json(
      { error: "Failed to update task" },
      { status: 500 }
    );
  }
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const taskId = params.id;

    if (!tasks.has(taskId)) {
      return NextResponse.json({ error: "Task not found" }, { status: 404 });
    }

    tasks.delete(taskId);

    console.log("[Task API] Task deleted:", taskId);
    return NextResponse.json({ success: true });
  } catch (error) {
    console.error("[Task API] DELETE error:", error);
    return NextResponse.json(
      { error: "Failed to delete task" },
      { status: 500 }
    );
  }
}

// Export the shared tasks storage for other endpoints
export { tasks };
