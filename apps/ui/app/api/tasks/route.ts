/**
 * Tasks API Endpoints
 *
 * CRUD operations for task management
 */

import { NextRequest, NextResponse } from "next/server";

// In-memory storage (replace with database in production)
const tasks = new Map<string, any>();

export async function GET(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const userId = searchParams.get("userId");
    const status = searchParams.get("status");
    const priority = searchParams.get("priority");
    const dueBefore = searchParams.get("dueBefore");
    const dueAfter = searchParams.get("dueAfter");
    const assignee = searchParams.get("assignee");
    const search = searchParams.get("search");
    const tags = searchParams.getAll("tags");

    if (!userId) {
      return NextResponse.json(
        { error: "userId is required" },
        { status: 400 }
      );
    }

    // Filter tasks
    let filteredTasks = Array.from(tasks.values()).filter(
      (task) => task.userId === userId
    );

    if (status) {
      filteredTasks = filteredTasks.filter((task) => task.status === status);
    }

    if (priority) {
      filteredTasks = filteredTasks.filter((task) => task.priority === priority);
    }

    if (dueBefore) {
      filteredTasks = filteredTasks.filter(
        (task) => task.dueDate && task.dueDate < dueBefore
      );
    }

    if (dueAfter) {
      filteredTasks = filteredTasks.filter(
        (task) => task.dueDate && task.dueDate > dueAfter
      );
    }

    if (assignee) {
      filteredTasks = filteredTasks.filter((task) => task.assignee === assignee);
    }

    if (search) {
      const searchLower = search.toLowerCase();
      filteredTasks = filteredTasks.filter(
        (task) =>
          task.title.toLowerCase().includes(searchLower) ||
          task.description?.toLowerCase().includes(searchLower)
      );
    }

    if (tags.length > 0) {
      filteredTasks = filteredTasks.filter((task) =>
        tags.some((tag) => task.tags?.includes(tag))
      );
    }

    return NextResponse.json(filteredTasks);
  } catch (error) {
    console.error("[Tasks API] GET error:", error);
    return NextResponse.json(
      { error: "Failed to fetch tasks" },
      { status: 500 }
    );
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const {
      userId,
      title,
      description,
      priority = "medium",
      dueDate,
      tags = [],
      assignee,
    } = body;

    if (!userId || !title) {
      return NextResponse.json(
        { error: "userId and title are required" },
        { status: 400 }
      );
    }

    const taskId = `task-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
    const now = new Date().toISOString();

    const task = {
      id: taskId,
      userId,
      title,
      description: description || "",
      status: "pending",
      priority,
      dueDate,
      tags,
      assignee,
      createdAt: now,
      updatedAt: now,
    };

    tasks.set(taskId, task);

    console.log("[Tasks API] Task created:", taskId);
    return NextResponse.json(task, { status: 201 });
  } catch (error) {
    console.error("[Tasks API] POST error:", error);
    return NextResponse.json(
      { error: "Failed to create task" },
      { status: 500 }
    );
  }
}

export async function PATCH(request: NextRequest) {
  try {
    const body = await request.json();
    const { taskId, ...updates } = body;

    if (!taskId) {
      return NextResponse.json(
        { error: "taskId is required" },
        { status: 400 }
      );
    }

    const task = tasks.get(taskId);
    if (!task) {
      return NextResponse.json({ error: "Task not found" }, { status: 404 });
    }

    // Update task
    const updatedTask = {
      ...task,
      ...updates,
      updatedAt: new Date().toISOString(),
    };

    // If completing task, add completedAt
    if (updates.status === "completed" && !task.completedAt) {
      updatedTask.completedAt = new Date().toISOString();
    }

    tasks.set(taskId, updatedTask);

    console.log("[Tasks API] Task updated:", taskId);
    return NextResponse.json(updatedTask);
  } catch (error) {
    console.error("[Tasks API] PATCH error:", error);
    return NextResponse.json(
      { error: "Failed to update task" },
      { status: 500 }
    );
  }
}

export async function DELETE(request: NextRequest) {
  try {
    const { searchParams } = new URL(request.url);
    const taskId = searchParams.get("taskId");

    if (!taskId) {
      return NextResponse.json(
        { error: "taskId is required" },
        { status: 400 }
      );
    }

    if (!tasks.has(taskId)) {
      return NextResponse.json({ error: "Task not found" }, { status: 404 });
    }

    tasks.delete(taskId);

    console.log("[Tasks API] Task deleted:", taskId);
    return NextResponse.json({ success: true });
  } catch (error) {
    console.error("[Tasks API] DELETE error:", error);
    return NextResponse.json(
      { error: "Failed to delete task" },
      { status: 500 }
    );
  }
}
