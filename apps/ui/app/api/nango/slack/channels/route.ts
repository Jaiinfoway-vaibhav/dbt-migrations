import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Slack channels for a user using their Nango connection.
 * GET /api/nango/slack/channels?userId=xxx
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

    // Find Slack connection for this user
    const slackConnection = allConnections.find((conn: any) =>
      conn.provider_config_key === "slack" &&
      (conn.end_user?.id === userId || !userId)
    );

    // Fallback to any slack connection
    const connection = slackConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "slack"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No Slack connection found. Please connect Slack first.", channels: [] },
        { status: 404 }
      );
    }

    // Fetch channels list using Nango proxy
    const channelsResponse = await fetch(
      `https://api.nango.dev/proxy/conversations.list?limit=100&types=public_channel,private_channel`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!channelsResponse.ok) {
      const errorText = await channelsResponse.text();
      console.error("Slack conversations.list error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch Slack channels", details: errorText },
        { status: channelsResponse.status }
      );
    }

    const channelsData = await channelsResponse.json();
    const channels = (channelsData.channels || []).map((ch: any) => ({
      id: ch.id,
      name: ch.name,
      is_private: ch.is_private,
      is_member: ch.is_member,
      num_members: ch.num_members,
      purpose: ch.purpose,
      topic: ch.topic,
    }));

    return NextResponse.json({
      channels,
      total: channels.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Slack channels:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
