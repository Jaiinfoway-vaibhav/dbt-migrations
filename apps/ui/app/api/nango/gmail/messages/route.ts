import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Gmail messages for a user using their Nango connection.
 * GET /api/nango/gmail/messages?userId=xxx&maxResults=10&q=searchQuery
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
    const maxResults = searchParams.get("maxResults") || "20";
    const query = searchParams.get("q") || "";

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

    // Find Gmail connection for this user
    const gmailConnection = allConnections.find((conn: any) =>
      conn.provider_config_key === "google-mail" &&
      (conn.end_user?.id === userId || !userId)
    );

    // Fallback to any gmail connection
    const connection = gmailConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "google-mail"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No Gmail connection found. Please connect Gmail first.", messages: [] },
        { status: 404 }
      );
    }

    // Build Gmail API URL
    let apiUrl = `https://api.nango.dev/proxy/gmail/v1/users/me/messages?maxResults=${maxResults}`;
    if (query) {
      apiUrl += `&q=${encodeURIComponent(query)}`;
    }

    // Fetch message list using Nango proxy
    const listResponse = await fetch(apiUrl, {
      headers: {
        Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        "Connection-Id": connection.connection_id,
        "Provider-Config-Key": connection.provider_config_key,
      },
    });

    if (!listResponse.ok) {
      const errorText = await listResponse.text();
      console.error("Gmail API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch messages from Gmail", details: errorText },
        { status: listResponse.status }
      );
    }

    const listData = await listResponse.json();
    const messageIds = listData.messages || [];

    // Fetch details for each message (limit to first 10 for performance)
    const messages = await Promise.all(
      messageIds.slice(0, 10).map(async (msg: { id: string }) => {
        const detailResponse = await fetch(
          `https://api.nango.dev/proxy/gmail/v1/users/me/messages/${msg.id}?format=metadata&metadataHeaders=From&metadataHeaders=To&metadataHeaders=Subject&metadataHeaders=Date`,
          {
            headers: {
              Authorization: `Bearer ${NANGO_SECRET_KEY}`,
              "Connection-Id": connection.connection_id,
              "Provider-Config-Key": connection.provider_config_key,
            },
          }
        );

        if (!detailResponse.ok) {
          return null;
        }

        const detail = await detailResponse.json();
        const headers = detail.payload?.headers || [];

        const getHeader = (name: string) =>
          headers.find((h: any) => h.name.toLowerCase() === name.toLowerCase())?.value || "";

        return {
          id: detail.id,
          threadId: detail.threadId,
          snippet: detail.snippet,
          from: getHeader("From"),
          to: getHeader("To"),
          subject: getHeader("Subject"),
          date: getHeader("Date"),
          labelIds: detail.labelIds,
        };
      })
    );

    const validMessages = messages.filter(Boolean);

    return NextResponse.json({
      messages: validMessages,
      total: messageIds.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Gmail messages:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
