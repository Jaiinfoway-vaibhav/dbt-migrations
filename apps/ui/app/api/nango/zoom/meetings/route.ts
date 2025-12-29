import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Zoom meetings for a user using their Nango connection.
 * GET /api/nango/zoom/meetings?userId=xxx&type=scheduled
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
    const meetingType = searchParams.get("type") || "scheduled";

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

    // Find Zoom connection for this user
    const zoomConnection = allConnections.find((conn: any) =>
      conn.provider_config_key === "zoom" &&
      (conn.end_user?.id === userId || !userId)
    );

    // Fallback to any zoom connection
    const connection = zoomConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "zoom"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No Zoom connection found. Please connect Zoom first.", meetings: [] },
        { status: 404 }
      );
    }

    // Fetch meetings using Nango proxy
    const meetingsResponse = await fetch(
      `https://api.nango.dev/proxy/users/me/meetings?type=${meetingType}`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!meetingsResponse.ok) {
      const errorText = await meetingsResponse.text();
      console.error("Zoom API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch meetings from Zoom", details: errorText },
        { status: meetingsResponse.status }
      );
    }

    const meetingsData = await meetingsResponse.json();
    const meetings = (meetingsData.meetings || []).map((meeting: any) => ({
      id: meeting.id,
      topic: meeting.topic,
      start_time: meeting.start_time,
      duration: meeting.duration,
      timezone: meeting.timezone,
      join_url: meeting.join_url,
      type: meeting.type,
    }));

    return NextResponse.json({
      meetings,
      total: meetings.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Zoom meetings:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
