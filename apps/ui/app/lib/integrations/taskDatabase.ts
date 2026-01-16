/**
 * Task Database Integration
 *
 * Handles task management operations with local database
 */

export interface Task {
  id: string;
  userId: string;
  title: string;
  description?: string;
  status: "pending" | "in_progress" | "completed" | "cancelled";
  priority: "low" | "medium" | "high";
  dueDate?: string;
  completedAt?: string;
  tags?: string[];
  assignee?: string;
  createdAt: string;
  updatedAt: string;
}

export interface CreateTaskParams {
  userId: string;
  title: string;
  description?: string;
  priority?: "low" | "medium" | "high";
  dueDate?: string;
  tags?: string[];
  assignee?: string;
}

export interface UpdateTaskParams {
  taskId: string;
  title?: string;
  description?: string;
  status?: "pending" | "in_progress" | "completed" | "cancelled";
  priority?: "low" | "medium" | "high";
  dueDate?: string;
  tags?: string[];
  assignee?: string;
}

export interface TaskFilters {
  userId: string;
  status?: "pending" | "in_progress" | "completed" | "cancelled";
  priority?: "low" | "medium" | "high";
  dueBefore?: string;
  dueAfter?: string;
  tags?: string[];
  assignee?: string;
  search?: string;
}

/**
 * Task Database Service
 */
export class TaskDatabaseService {
  private apiBase: string;

  constructor(apiBase: string = "/api/tasks") {
    this.apiBase = apiBase;
  }

  /**
   * Create a new task
   */
  async createTask(params: CreateTaskParams): Promise<Task> {
    try {
      const response = await fetch(this.apiBase, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...params,
          status: "pending",
          priority: params.priority || "medium",
          createdAt: new Date().toISOString(),
          updatedAt: new Date().toISOString(),
        }),
      });

      if (!response.ok) {
        throw new Error(`Failed to create task: ${response.statusText}`);
      }

      const data = await response.json();
      console.log("[TaskDB] Task created:", data.id);
      return data;
    } catch (error) {
      console.error("[TaskDB] Failed to create task:", error);
      throw error;
    }
  }

  /**
   * Get task by ID
   */
  async getTask(taskId: string): Promise<Task> {
    try {
      const response = await fetch(`${this.apiBase}/${taskId}`);

      if (!response.ok) {
        throw new Error(`Failed to get task: ${response.statusText}`);
      }

      return await response.json();
    } catch (error) {
      console.error("[TaskDB] Failed to get task:", error);
      throw error;
    }
  }

  /**
   * Update task
   */
  async updateTask(params: UpdateTaskParams): Promise<Task> {
    try {
      const response = await fetch(`${this.apiBase}/${params.taskId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...params,
          updatedAt: new Date().toISOString(),
        }),
      });

      if (!response.ok) {
        throw new Error(`Failed to update task: ${response.statusText}`);
      }

      const data = await response.json();
      console.log("[TaskDB] Task updated:", params.taskId);
      return data;
    } catch (error) {
      console.error("[TaskDB] Failed to update task:", error);
      throw error;
    }
  }

  /**
   * Complete task
   */
  async completeTask(taskId: string): Promise<Task> {
    return this.updateTask({
      taskId,
      status: "completed",
    });
  }

  /**
   * Delete task
   */
  async deleteTask(taskId: string): Promise<void> {
    try {
      const response = await fetch(`${this.apiBase}/${taskId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        throw new Error(`Failed to delete task: ${response.statusText}`);
      }

      console.log("[TaskDB] Task deleted:", taskId);
    } catch (error) {
      console.error("[TaskDB] Failed to delete task:", error);
      throw error;
    }
  }

  /**
   * List tasks with filters
   */
  async listTasks(filters: TaskFilters): Promise<Task[]> {
    try {
      const params = new URLSearchParams();
      params.append("userId", filters.userId);

      if (filters.status) params.append("status", filters.status);
      if (filters.priority) params.append("priority", filters.priority);
      if (filters.dueBefore) params.append("dueBefore", filters.dueBefore);
      if (filters.dueAfter) params.append("dueAfter", filters.dueAfter);
      if (filters.assignee) params.append("assignee", filters.assignee);
      if (filters.search) params.append("search", filters.search);
      if (filters.tags) {
        filters.tags.forEach((tag) => params.append("tags", tag));
      }

      const response = await fetch(`${this.apiBase}?${params.toString()}`);

      if (!response.ok) {
        throw new Error(`Failed to list tasks: ${response.statusText}`);
      }

      return await response.json();
    } catch (error) {
      console.error("[TaskDB] Failed to list tasks:", error);
      throw error;
    }
  }

  /**
   * Get user's active tasks
   */
  async getActiveTasks(userId: string): Promise<Task[]> {
    return this.listTasks({
      userId,
      status: "pending",
    });
  }

  /**
   * Get overdue tasks
   */
  async getOverdueTasks(userId: string): Promise<Task[]> {
    const now = new Date().toISOString();
    const tasks = await this.listTasks({
      userId,
      status: "pending",
      dueBefore: now,
    });

    return tasks.filter((task) => task.dueDate && task.dueDate < now);
  }

  /**
   * Get urgent tasks (high priority or due soon)
   */
  async getUrgentTasks(userId: string): Promise<Task[]> {
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);

    const highPriorityTasks = await this.listTasks({
      userId,
      status: "pending",
      priority: "high",
    });

    const dueSoonTasks = await this.listTasks({
      userId,
      status: "pending",
      dueBefore: tomorrow.toISOString(),
    });

    // Combine and deduplicate
    const taskMap = new Map<string, Task>();
    [...highPriorityTasks, ...dueSoonTasks].forEach((task) => {
      taskMap.set(task.id, task);
    });

    return Array.from(taskMap.values());
  }

  /**
   * Prioritize tasks using AI
   */
  async prioritizeTasks(userId: string): Promise<Task[]> {
    const tasks = await this.getActiveTasks(userId);

    // Sort by priority and due date
    return tasks.sort((a, b) => {
      // Priority order: high > medium > low
      const priorityOrder = { high: 3, medium: 2, low: 1 };
      const priorityDiff =
        (priorityOrder[b.priority] || 0) - (priorityOrder[a.priority] || 0);

      if (priorityDiff !== 0) return priorityDiff;

      // Sort by due date (soonest first)
      if (a.dueDate && b.dueDate) {
        return new Date(a.dueDate).getTime() - new Date(b.dueDate).getTime();
      }
      if (a.dueDate) return -1;
      if (b.dueDate) return 1;

      // Sort by creation date (oldest first)
      return (
        new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime()
      );
    });
  }

  /**
   * Get task statistics
   */
  async getTaskStats(userId: string): Promise<{
    total: number;
    pending: number;
    inProgress: number;
    completed: number;
    overdue: number;
    urgent: number;
  }> {
    try {
      const allTasks = await this.listTasks({ userId });
      const overdueTasks = await this.getOverdueTasks(userId);
      const urgentTasks = await this.getUrgentTasks(userId);

      return {
        total: allTasks.length,
        pending: allTasks.filter((t) => t.status === "pending").length,
        inProgress: allTasks.filter((t) => t.status === "in_progress").length,
        completed: allTasks.filter((t) => t.status === "completed").length,
        overdue: overdueTasks.length,
        urgent: urgentTasks.length,
      };
    } catch (error) {
      console.error("[TaskDB] Failed to get task stats:", error);
      throw error;
    }
  }

  /**
   * Bulk update tasks
   */
  async bulkUpdateTasks(
    taskIds: string[],
    updates: Partial<Task>
  ): Promise<Task[]> {
    try {
      const response = await fetch(`${this.apiBase}/bulk`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          taskIds,
          updates: {
            ...updates,
            updatedAt: new Date().toISOString(),
          },
        }),
      });

      if (!response.ok) {
        throw new Error(`Failed to bulk update tasks: ${response.statusText}`);
      }

      const data = await response.json();
      console.log(`[TaskDB] Bulk updated ${taskIds.length} tasks`);
      return data;
    } catch (error) {
      console.error("[TaskDB] Failed to bulk update tasks:", error);
      throw error;
    }
  }

  /**
   * Bulk delete tasks
   */
  async bulkDeleteTasks(taskIds: string[]): Promise<void> {
    try {
      const response = await fetch(`${this.apiBase}/bulk`, {
        method: "DELETE",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ taskIds }),
      });

      if (!response.ok) {
        throw new Error(`Failed to bulk delete tasks: ${response.statusText}`);
      }

      console.log(`[TaskDB] Bulk deleted ${taskIds.length} tasks`);
    } catch (error) {
      console.error("[TaskDB] Failed to bulk delete tasks:", error);
      throw error;
    }
  }
}

/**
 * Get task service instance
 */
export function getTaskService(): TaskDatabaseService {
  return new TaskDatabaseService();
}
