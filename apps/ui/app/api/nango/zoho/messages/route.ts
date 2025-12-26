import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Zoho Mail messages for a user using their Nango connection.
 * GET /api/nango/zoho/messages?userId=xxx&limit=20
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

    // Find Zoho Mail connection for this user
    const zohoConnection = allConnections.find((conn: any) =>
      conn.provider_config_key === "zoho-mail" &&
      (conn.end_user?.id === userId || !userId)
    );

    // Fallback to any zoho-mail connection
    const connection = zohoConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "zoho-mail"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No Zoho Mail connection found. Please connect Zoho Mail first.", messages: [] },
        { status: 404 }
      );
    }

    // First, get the account ID
    const accountsResponse = await fetch(
      `https://api.nango.dev/proxy/api/accounts`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!accountsResponse.ok) {
      const errorText = await accountsResponse.text();
      console.error("Zoho accounts API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch Zoho accounts", details: errorText },
        { status: accountsResponse.status }
      );
    }

    const accountsData = await accountsResponse.json();
    const accounts = accountsData.data || [];

    if (accounts.length === 0) {
      return NextResponse.json(
        { error: "No Zoho Mail accounts found", messages: [] },
        { status: 404 }
      );
    }

    const accountId = accounts[0].accountId;

    // First, get the folders to find the inbox folder ID
    const foldersResponse = await fetch(
      `https://api.nango.dev/proxy/api/accounts/${accountId}/folders`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    let inboxFolderId: string | null = null;

    if (foldersResponse.ok) {
      const foldersData = await foldersResponse.json();
      const folders = foldersData.data || [];
      // Find the inbox folder (usually has folderName "Inbox" or folderType "inbox")
      const inboxFolder = folders.find((f: any) =>
        f.folderName?.toLowerCase() === "inbox" ||
        f.folderType?.toLowerCase() === "inbox" ||
        f.mode === "1" // Zoho uses mode=1 for inbox
      );
      if (inboxFolder) {
        inboxFolderId = inboxFolder.folderId;
      }
    }

    // Build the messages URL with the correct folder ID
    let messagesUrl = `https://api.nango.dev/proxy/api/accounts/${accountId}/messages/view?limit=${limit}`;
    if (inboxFolderId) {
      messagesUrl += `&folderId=${inboxFolderId}`;
    }

    // Fetch messages from inbox
    const messagesResponse = await fetch(messagesUrl, {
      headers: {
        Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        "Connection-Id": connection.connection_id,
        "Provider-Config-Key": connection.provider_config_key,
      },
    });

    if (!messagesResponse.ok) {
      const errorText = await messagesResponse.text();
      console.error("Zoho messages API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch messages from Zoho Mail", details: errorText },
        { status: messagesResponse.status }
      );
    }

    const messagesData = await messagesResponse.json();
    const rawMessages = messagesData.data || [];

    // Map to a cleaner format
    const messages = rawMessages.map((msg: any) => ({
      id: msg.messageId,
      folderId: msg.folderId,
      subject: msg.subject,
      from: msg.fromAddress,
      to: msg.toAddress,
      snippet: msg.summary || msg.subject,
      date: msg.receivedTime ? new Date(parseInt(msg.receivedTime)).toISOString() : null,
      isRead: msg.flagid !== "1",
      hasAttachment: msg.hasAttachment,
    }));

    return NextResponse.json({
      messages,
      total: messages.length,
      accountId,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Zoho Mail messages:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
