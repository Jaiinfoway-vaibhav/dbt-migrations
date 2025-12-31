import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

export async function POST(request: NextRequest) {
  try {
    // Check if Nango is configured
    if (!NANGO_SECRET_KEY) {
      return NextResponse.json(
        { error: "Nango is not configured" },
        { status: 503 }
      );
    }

    const body = await request.json();
    const { userId, provider } = body;

    if (!userId) {
      return NextResponse.json(
        { error: "userId is required" },
        { status: 400 }
      );
    }

    // Create a connect session token via Nango API
    const response = await fetch("https://api.nango.dev/connect/sessions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        end_user: {
          id: userId,
        },
      }),
    });

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      console.error("Nango session creation failed:", errorData);

      // Handle resource_capped error - check if connection already exists
      if (errorData.error?.code === "resource_capped" || errorData.code === "resource_capped") {
        console.log("Resource capped error detected, checking for existing connections...");

        // Fetch existing connections for this user
        try {
          const connectionsResponse = await fetch(
            `https://api.nango.dev/connections`,
            {
              headers: {
                Authorization: `Bearer ${NANGO_SECRET_KEY}`,
              },
            }
          );

          if (connectionsResponse.ok) {
            const connectionsData = await connectionsResponse.json();
            const allConnections = connectionsData.connections || [];
            const userConnections = allConnections.filter(
              (conn: any) => conn.end_user?.id === userId || conn.connection_id?.includes(userId)
            );

            // If provider is specified, check if connection exists for that provider
            if (provider) {
              const existingConnection = userConnections.find(
                (conn: any) =>
                  (conn.provider_config_key === provider || conn.provider === provider)
              );

              if (existingConnection) {
                console.log(`Connection already exists for provider ${provider}, reusing...`);
                // Return a success response indicating connection exists
                // The frontend can proceed with OAuth flow or use existing connection
                return NextResponse.json({
                  token: null, // No new session token needed
                  existing_connection: true,
                  connection_id: existingConnection.connection_id,
                  provider: existingConnection.provider_config_key || existingConnection.provider,
                  message: "Connection already exists for this provider",
                });
              }
            }

            // If we have connections but not for the requested provider, or no provider specified
            if (userConnections.length > 0) {
              console.log(`User has ${userConnections.length} existing connections`);
              // Still return an error but with more context
              return NextResponse.json(
                {
                  error: "Reached maximum number of allowed connections",
                  code: "resource_capped",
                  existing_connections: userConnections.length,
                  message: provider
                    ? "Connection limit reached. Please disconnect an existing connection first."
                    : "Connection limit reached. You have existing connections.",
                },
                { status: 429 }
              );
            }
          }
        } catch (connError) {
          console.error("Error fetching existing connections:", connError);
        }

        // If we can't check connections or none exist, return the original error
        return NextResponse.json(
          {
            error: errorData.error?.message || errorData.message || "Reached maximum number of allowed connections",
            code: "resource_capped",
          },
          { status: 429 }
        );
      }

      // For other errors, return as before
      return NextResponse.json(
        { error: errorData.error?.message || errorData.message || "Failed to create session token" },
        { status: response.status }
      );
    }

    const responseData = await response.json();

    // Nango API returns data nested: { data: { token, expires_at, connect_link } }
    const sessionData = responseData.data || responseData;

    return NextResponse.json({
      token: sessionData.token,
      expires_at: sessionData.expires_at,
      connect_link: sessionData.connect_link,
    });
  } catch (error) {
    console.error("Error creating Nango session:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
