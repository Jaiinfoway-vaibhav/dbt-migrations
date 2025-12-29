import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Slack messages for a user using their Nango connection.
 * GET /api/nango/slack/messages?userId=xxx&limit=20&channel=xxx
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
    const limit = searchParams.get("limit") || "20";
    const channel = searchParams.get("channel");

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
        { error: "No Slack connection found. Please connect Slack first.", messages: [] },
        { status: 404 }
      );
    }

    // If channel is specified, get messages from that channel
    // Otherwise, get conversations list first
    let messages: any[] = [];

    if (channel) {
      // Fetch messages from specific channel
      const historyResponse = await fetch(
        `https://api.nango.dev/proxy/conversations.history?channel=${encodeURIComponent(channel)}&limit=${limit}`,
        {
          headers: {
            Authorization: `Bearer ${NANGO_SECRET_KEY}`,
            "Connection-Id": connection.connection_id,
            "Provider-Config-Key": connection.provider_config_key,
          },
        }
      );

      if (historyResponse.ok) {
        const historyData = await historyResponse.json();
        messages = (historyData.messages || []).map((msg: any) => ({
          channel,
          user: msg.user,
          text: msg.text,
          timestamp: msg.ts,
          type: msg.type,
        }));
      }
    } else {
      // Get list of conversations first
      const convResponse = await fetch(
        `https://api.nango.dev/proxy/conversations.list?limit=10&types=public_channel,private_channel,im`,
        {
          headers: {
            Authorization: `Bearer ${NANGO_SECRET_KEY}`,
            "Connection-Id": connection.connection_id,
            "Provider-Config-Key": connection.provider_config_key,
          },
        }
      );

      if (!convResponse.ok) {
        const errorText = await convResponse.text();
        console.error("Slack conversations.list error:", errorText);
        return NextResponse.json(
          { error: "Failed to fetch Slack conversations", details: errorText },
          { status: convResponse.status }
        );
      }

      const convData = await convResponse.json();
      const channels = convData.channels || [];

      console.log(`Found ${channels.length} Slack channels`);

      // Filter to only channels the bot is a member of
      const memberChannels = channels.filter((ch: any) => ch.is_member);
      console.log(`Bot is member of ${memberChannels.length} channels`);

      // If not member of any channels, try to get messages anyway (might work for some channel types)
      const channelsToFetch = memberChannels.length > 0 ? memberChannels : channels;

      // Get recent messages from first few channels
      for (const ch of channelsToFetch.slice(0, 5)) {
        try {
          const historyResponse = await fetch(
            `https://api.nango.dev/proxy/conversations.history?channel=${ch.id}&limit=5`,
            {
              headers: {
                Authorization: `Bearer ${NANGO_SECRET_KEY}`,
                "Connection-Id": connection.connection_id,
                "Provider-Config-Key": connection.provider_config_key,
              },
            }
          );

          const historyData = await historyResponse.json();
          console.log(`Channel ${ch.name} (${ch.id}): ${historyResponse.ok ? 'OK' : 'FAILED'}, messages: ${historyData.messages?.length || 0}, error: ${historyData.error || 'none'}`);

          if (historyResponse.ok && historyData.ok !== false) {
            const channelMessages = (historyData.messages || []).map((msg: any) => ({
              channel: ch.name || ch.id,
              channelId: ch.id,
              user: msg.user,
              text: msg.text,
              timestamp: msg.ts,
              type: msg.type,
            }));
            messages.push(...channelMessages);
          }
        } catch (err) {
          console.error(`Error fetching messages from channel ${ch.id}:`, err);
        }
      }

      // Sort by timestamp and limit
      messages.sort((a, b) => parseFloat(b.timestamp) - parseFloat(a.timestamp));
      messages = messages.slice(0, parseInt(limit));
    }

    return NextResponse.json({
      messages,
      total: messages.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Slack messages:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
