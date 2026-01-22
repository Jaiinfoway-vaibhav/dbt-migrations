import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Send an email via Gmail using the user's Nango connection.
 * POST /api/nango/gmail/send
 * Body: { userId, to, subject, body, cc?, bcc? }
 */
export async function POST(request: NextRequest) {
  try {
    if (!NANGO_SECRET_KEY) {
      return NextResponse.json(
        { error: "Nango is not configured", success: false },
        { status: 503 }
      );
    }

    const requestBody = await request.json();
    const { userId, to, subject, body, cc, bcc } = requestBody;

    if (!to) {
      return NextResponse.json(
        { error: "Recipient email (to) is required", success: false },
        { status: 400 }
      );
    }

    if (!subject) {
      return NextResponse.json(
        { error: "Email subject is required", success: false },
        { status: 400 }
      );
    }

    if (!body) {
      return NextResponse.json(
        { error: "Email body is required", success: false },
        { status: 400 }
      );
    }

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
        { error: "Failed to fetch connections", success: false },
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
        { 
          error: "No Gmail connection found. Please connect Gmail first via the Integrations panel.", 
          success: false,
          help: "Go to Studio → Integrations → Connect Gmail"
        },
        { status: 404 }
      );
    }

    // Build the email message in RFC 2822 format
    const emailLines = [
      `To: ${to}`,
      `Subject: ${subject}`,
      `Content-Type: text/plain; charset="UTF-8"`,
    ];

    if (cc) {
      emailLines.push(`Cc: ${cc}`);
    }
    if (bcc) {
      emailLines.push(`Bcc: ${bcc}`);
    }

    emailLines.push(""); // Empty line before body
    emailLines.push(body);

    const rawMessage = emailLines.join("\r\n");
    
    // Base64 URL-safe encode the message
    const encodedMessage = Buffer.from(rawMessage)
      .toString("base64")
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");

    // Send email using Nango proxy
    const sendResponse = await fetch(
      `https://api.nango.dev/proxy/gmail/v1/users/me/messages/send`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          raw: encodedMessage,
        }),
      }
    );

    if (!sendResponse.ok) {
      const errorText = await sendResponse.text();
      console.error("Gmail Send API error:", sendResponse.status, errorText);
      
      // Parse error for more helpful message
      let errorMessage = "Failed to send email via Gmail";
      try {
        const errorJson = JSON.parse(errorText);
        if (errorJson.error?.message) {
          errorMessage = errorJson.error.message;
        }
        // Check for permission errors
        if (sendResponse.status === 403) {
          errorMessage = "Gmail send permission denied. Your Gmail connection may not have the 'gmail.send' scope. Please disconnect and reconnect your Gmail account with full permissions.";
        }
      } catch {
        // Use default error message
      }
      
      return NextResponse.json(
        { 
          error: errorMessage, 
          success: false, 
          status_code: sendResponse.status,
          details: errorText 
        },
        { status: sendResponse.status }
      );
    }

    const sendData = await sendResponse.json();

    return NextResponse.json({
      success: true,
      message: `Email sent successfully to ${to}`,
      messageId: sendData.id,
      threadId: sendData.threadId,
      labelIds: sendData.labelIds,
    });
  } catch (error) {
    console.error("Error sending Gmail message:", error);
    return NextResponse.json(
      { error: `Internal server error: ${error}`, success: false },
      { status: 500 }
    );
  }
}

