import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Microsoft Teams messages for a user using their Nango connection.
 * GET /api/nango/teams/messages?userId=xxx&limit=20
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
    const limit = parseInt(searchParams.get("limit") || "20");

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

    // Find Microsoft Teams connection for this user
    const teamsConnection = allConnections.find((conn: any) =>
      conn.provider_config_key === "microsoft-teams" &&
      (conn.end_user?.id === userId || !userId)
    );

    // Fallback to any teams connection
    const connection = teamsConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "microsoft-teams"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No Microsoft Teams connection found. Please connect Teams first.", messages: [] },
        { status: 404 }
      );
    }

    // Fetch chats first
    const chatsResponse = await fetch(
      `https://api.nango.dev/proxy/me/chats?$top=10`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!chatsResponse.ok) {
      const errorText = await chatsResponse.text();
      console.error("Teams API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch chats from Teams", details: errorText },
        { status: chatsResponse.status }
      );
    }

    const chatsData = await chatsResponse.json();
    const chats = chatsData.value || [];

    // Fetch messages from each chat
    const allMessages: any[] = [];

    for (const chat of chats.slice(0, 5)) {
      try {
        const messagesResponse = await fetch(
          `https://api.nango.dev/proxy/me/chats/${chat.id}/messages?$top=5`,
          {
            headers: {
              Authorization: `Bearer ${NANGO_SECRET_KEY}`,
              "Connection-Id": connection.connection_id,
              "Provider-Config-Key": connection.provider_config_key,
            },
          }
        );

        if (messagesResponse.ok) {
          const messagesData = await messagesResponse.json();
          const messages = (messagesData.value || []).map((msg: any) => ({
            id: msg.id,
            chat: chat.topic || `Chat ${chat.id.slice(0, 8)}`,
            chatId: chat.id,
            from: msg.from?.user || msg.from,
            body: msg.body,
            createdDateTime: msg.createdDateTime,
            messageType: msg.messageType,
          }));
          allMessages.push(...messages);
        }
      } catch (err) {
        console.error(`Error fetching messages from chat ${chat.id}:`, err);
      }
    }

    // Sort by date and limit
    allMessages.sort((a, b) =>
      new Date(b.createdDateTime).getTime() - new Date(a.createdDateTime).getTime()
    );
    const limitedMessages = allMessages.slice(0, limit);

    return NextResponse.json({
      messages: limitedMessages,
      total: limitedMessages.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Teams messages:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
