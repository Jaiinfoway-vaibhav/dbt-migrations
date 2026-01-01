import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch ClickUp tasks for a user using their Nango connection.
 * GET /api/nango/clickup/tasks?userId=xxx&listId=xxx&teamId=xxx
 */
export async function GET(request: NextRequest) {
  try {
    if (!NANGO_SECRET_KEY) {
      return NextResponse.json(
        { error: "Nango is not configured" },
        { status: 503 }
      );
    }

    const { searchParams } = new URL(request.url);
    const userId = searchParams.get("userId");
    const listId = searchParams.get("listId");
    const teamId = searchParams.get("teamId");

    // Get all connections from Nango
    const connectionsResponse = await fetch(
      `https://api.nango.dev/connections`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        },
      }
    );

    if (!connectionsResponse.ok) {
      return NextResponse.json(
        { error: "Failed to fetch connections" },
        { status: 500 }
      );
    }

    const connectionsData = await connectionsResponse.json();
    const allConnections = connectionsData.connections || [];

    // Find ClickUp connection for this user
    const clickupConnection = allConnections.find((conn: any) =>
      conn.provider_config_key === "clickup" &&
      (conn.end_user?.id === userId || !userId)
    );

    // Fallback to any ClickUp connection
    const connection = clickupConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "clickup"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No ClickUp connection found. Please connect ClickUp first.", tasks: [] },
        { status: 404 }
      );
    }

    let tasks: any[] = [];

    // If listId is provided, get tasks from that list
    if (listId) {
      const proxyResponse = await fetch(
        `https://api.nango.dev/proxy/list/${listId}/task`,
        {
          headers: {
            Authorization: `Bearer ${NANGO_SECRET_KEY}`,
            "Connection-Id": connection.connection_id,
            "Provider-Config-Key": connection.provider_config_key,
          },
        }
      );

      if (proxyResponse.ok) {
        const data = await proxyResponse.json();
        tasks = data.tasks || [];
      }
    } else if (teamId) {
      // If teamId is provided, get all tasks from workspace
      const proxyResponse = await fetch(
        `https://api.nango.dev/proxy/team/${teamId}/task?include_closed=false`,
        {
          headers: {
            Authorization: `Bearer ${NANGO_SECRET_KEY}`,
            "Connection-Id": connection.connection_id,
            "Provider-Config-Key": connection.provider_config_key,
          },
        }
      );

      if (proxyResponse.ok) {
        const data = await proxyResponse.json();
        tasks = data.tasks || [];
      }
    } else {
      // Get workspaces first, then fetch tasks from first workspace
      const teamsResponse = await fetch(
        `https://api.nango.dev/proxy/team`,
        {
          headers: {
            Authorization: `Bearer ${NANGO_SECRET_KEY}`,
            "Connection-Id": connection.connection_id,
            "Provider-Config-Key": connection.provider_config_key,
          },
        }
      );

      if (teamsResponse.ok) {
        const teamsData = await teamsResponse.json();
        const teams = teamsData.teams || [];

        if (teams.length > 0) {
          // Get tasks from first workspace
          const tasksResponse = await fetch(
            `https://api.nango.dev/proxy/team/${teams[0].id}/task?include_closed=false`,
            {
              headers: {
                Authorization: `Bearer ${NANGO_SECRET_KEY}`,
                "Connection-Id": connection.connection_id,
                "Provider-Config-Key": connection.provider_config_key,
              },
            }
          );

          if (tasksResponse.ok) {
            const tasksData = await tasksResponse.json();
            tasks = tasksData.tasks || [];
          }
        }
      }
    }

    // Map to a cleaner format
    const mappedTasks = tasks.map((task: any) => ({
      id: task.id,
      name: task.name,
      status: task.status?.status || null,
      priority: task.priority?.priority || null,
      assignees: (task.assignees || []).map((a: any) => a.username || a.email),
      due_date: task.due_date,
      url: task.url,
      list: task.list?.name || null,
      folder: task.folder?.name || null,
      space: task.space?.name || null,
    }));

    return NextResponse.json({
      tasks: mappedTasks,
      total: mappedTasks.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching ClickUp tasks:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
