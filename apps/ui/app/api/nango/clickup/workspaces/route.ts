import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch ClickUp workspaces for a user using their Nango connection.
 * GET /api/nango/clickup/workspaces?userId=xxx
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
        { error: "No ClickUp connection found. Please connect ClickUp first.", workspaces: [] },
        { status: 404 }
      );
    }

    // Fetch workspaces (teams) from ClickUp via Nango proxy
    const proxyResponse = await fetch(
      `https://api.nango.dev/proxy/team`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!proxyResponse.ok) {
      const errorText = await proxyResponse.text();
      console.error("ClickUp API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch workspaces from ClickUp", details: errorText },
        { status: proxyResponse.status }
      );
    }

    const data = await proxyResponse.json();
    const teams = data.teams || [];

    // Map to a cleaner format
    const workspaces = teams.map((team: any) => ({
      id: team.id,
      name: team.name,
      color: team.color,
      members: team.members?.length || 0,
    }));

    return NextResponse.json({
      workspaces,
      total: workspaces.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching ClickUp workspaces:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
