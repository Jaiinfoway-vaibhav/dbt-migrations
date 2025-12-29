import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Zoom cloud recordings for a user using their Nango connection.
 * GET /api/nango/zoom/recordings?userId=xxx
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
        { error: "No Zoom connection found. Please connect Zoom first.", recordings: [] },
        { status: 404 }
      );
    }

    // Calculate date range (last 30 days)
    const toDate = new Date();
    const fromDate = new Date();
    fromDate.setDate(fromDate.getDate() - 30);

    const from = fromDate.toISOString().split('T')[0];
    const to = toDate.toISOString().split('T')[0];

    // Fetch recordings using Nango proxy
    const recordingsResponse = await fetch(
      `https://api.nango.dev/proxy/users/me/recordings?from=${from}&to=${to}`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!recordingsResponse.ok) {
      const errorText = await recordingsResponse.text();
      console.error("Zoom API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch recordings from Zoom", details: errorText },
        { status: recordingsResponse.status }
      );
    }

    const recordingsData = await recordingsResponse.json();
    const recordings = (recordingsData.meetings || []).map((recording: any) => ({
      id: recording.id,
      uuid: recording.uuid,
      topic: recording.topic,
      start_time: recording.start_time,
      duration: recording.duration,
      share_url: recording.share_url,
      recording_count: recording.recording_count,
      recording_files: recording.recording_files?.map((file: any) => ({
        id: file.id,
        file_type: file.file_type,
        file_size: file.file_size,
        play_url: file.play_url,
        download_url: file.download_url,
      })),
    }));

    return NextResponse.json({
      recordings,
      total: recordings.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Zoom recordings:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
