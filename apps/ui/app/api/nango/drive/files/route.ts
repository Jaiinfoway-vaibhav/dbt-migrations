import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Google Drive files for a user using their Nango connection.
 * GET /api/nango/drive/files?userId=xxx&q=searchQuery&limit=20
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
    const query = searchParams.get("q") || "";
    const limit = searchParams.get("limit") || "20";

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

    // Find Google Drive connection for this user
    const driveConnection = allConnections.find((conn: any) =>
      conn.provider_config_key === "google-drive" &&
      (conn.end_user?.id === userId || !userId)
    );

    // Fallback to any drive connection
    const connection = driveConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "google-drive"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No Google Drive connection found. Please connect Google Drive first.", files: [] },
        { status: 404 }
      );
    }

    // Build Drive API URL
    let apiUrl = `https://api.nango.dev/proxy/drive/v3/files?pageSize=${limit}&fields=files(id,name,mimeType,modifiedTime,webViewLink,size)`;
    if (query) {
      apiUrl += `&q=${encodeURIComponent(query)}`;
    }

    // Fetch files using Nango proxy
    const filesResponse = await fetch(apiUrl, {
      headers: {
        Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        "Connection-Id": connection.connection_id,
        "Provider-Config-Key": connection.provider_config_key,
      },
    });

    if (!filesResponse.ok) {
      const errorText = await filesResponse.text();
      console.error("Google Drive API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch files from Google Drive", details: errorText },
        { status: filesResponse.status }
      );
    }

    const filesData = await filesResponse.json();
    const files = (filesData.files || []).map((file: any) => ({
      id: file.id,
      name: file.name,
      mimeType: file.mimeType,
      modifiedTime: file.modifiedTime,
      webViewLink: file.webViewLink,
      size: file.size,
    }));

    return NextResponse.json({
      files,
      total: files.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Google Drive files:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
