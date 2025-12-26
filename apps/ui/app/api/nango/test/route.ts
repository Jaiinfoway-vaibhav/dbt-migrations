import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Test endpoint to check Nango configuration and list available integrations.
 * GET /api/nango/test
 */
export async function GET(request: NextRequest) {
  const results: Record<string, any> = {
    nango_configured: !!NANGO_SECRET_KEY,
    secret_key_preview: NANGO_SECRET_KEY ? `${NANGO_SECRET_KEY.substring(0, 8)}...` : null,
  };

  if (!NANGO_SECRET_KEY) {
    return NextResponse.json({
      ...results,
      error: "NANGO_SECRET_KEY not set in environment",
      instructions: [
        "1. Go to https://app.nango.dev",
        "2. Sign up or log in",
        "3. Go to Environment Settings",
        "4. Copy your Secret Key",
        "5. Add to .env: NANGO_SECRET_KEY=your-secret-key",
        "6. Restart the server",
      ],
    });
  }

  try {
    // Test 1: Try to create a session token (this validates the API key)
    const sessionResponse = await fetch("https://api.nango.dev/connect/sessions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        end_user: { id: "test-user" },
      }),
    });

    const sessionText = await sessionResponse.text();

    if (sessionResponse.ok) {
      try {
        const sessionData = JSON.parse(sessionText);
        results.api_reachable = true;
        results.session_token_works = true;
        results.test_token = sessionData.token ? `${sessionData.token.substring(0, 20)}...` : null;
      } catch {
        results.api_reachable = true;
        results.session_response = sessionText.substring(0, 100);
      }
    } else {
      results.api_reachable = false;
      results.api_status = sessionResponse.status;
      results.api_error = sessionText.substring(0, 200);
    }

    // Test 2: Check for any existing connections
    const connectionsResponse = await fetch("https://api.nango.dev/connections", {
      headers: {
        Authorization: `Bearer ${NANGO_SECRET_KEY}`,
      },
    });

    if (connectionsResponse.ok) {
      const connectionsText = await connectionsResponse.text();
      try {
        const connections = JSON.parse(connectionsText);
        // Handle both array and object response formats
        const connList = Array.isArray(connections) ? connections : (connections.connections || []);
        results.total_connections = connList.length;
        results.connections = connList.slice(0, 5).map((c: any) => ({
          provider: c.provider_config_key || c.provider,
          connection_id: c.connection_id,
          created: c.created_at,
        }));
      } catch {
        results.connections_response = connectionsText.substring(0, 100);
      }
    } else {
      results.connections_status = connectionsResponse.status;
    }

    // Provide next steps
    if (results.api_reachable && results.total_connections === 0) {
      results.next_steps = [
        "Nango API is working!",
        "Next steps:",
        "1. Go to https://app.nango.dev → Integrations",
        "2. Add 'Google' integration with your OAuth credentials",
        "3. Then go to http://localhost:3000/settings/integrations",
        "4. Click 'Connect' to link your Google account",
      ];
    } else if (results.total_connections > 0) {
      results.next_steps = [
        "You have connected accounts!",
        "Go to /studio and try asking about your emails.",
      ];
    } else {
      results.next_steps = [
        "Check the error above.",
        "Make sure your NANGO_SECRET_KEY is correct.",
      ];
    }

  } catch (error) {
    results.error = String(error);
  }

  return NextResponse.json(results);
}
