import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch Microsoft Teams and their channels for a user using their Nango connection.
 * GET /api/nango/teams/channels?userId=xxx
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
        { error: "No Microsoft Teams connection found. Please connect Teams first.", teams: [] },
        { status: 404 }
      );
    }

    // Fetch teams the user is a member of
    const teamsResponse = await fetch(
      `https://api.nango.dev/proxy/me/joinedTeams`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!teamsResponse.ok) {
      const errorText = await teamsResponse.text();
      console.error("Teams API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch teams from Microsoft Teams", details: errorText },
        { status: teamsResponse.status }
      );
    }

    const teamsData = await teamsResponse.json();
    const teams = teamsData.value || [];

    // Fetch channels for each team
    const teamsWithChannels = await Promise.all(
      teams.slice(0, 10).map(async (team: any) => {
        try {
          const channelsResponse = await fetch(
            `https://api.nango.dev/proxy/teams/${team.id}/channels`,
            {
              headers: {
                Authorization: `Bearer ${NANGO_SECRET_KEY}`,
                "Connection-Id": connection.connection_id,
                "Provider-Config-Key": connection.provider_config_key,
              },
            }
          );

          if (channelsResponse.ok) {
            const channelsData = await channelsResponse.json();
            return {
              id: team.id,
              displayName: team.displayName,
              description: team.description,
              channels: (channelsData.value || []).map((ch: any) => ({
                id: ch.id,
                displayName: ch.displayName,
                description: ch.description,
                membershipType: ch.membershipType,
              })),
            };
          }

          return {
            id: team.id,
            displayName: team.displayName,
            description: team.description,
            channels: [],
          };
        } catch (err) {
          console.error(`Error fetching channels for team ${team.id}:`, err);
          return {
            id: team.id,
            displayName: team.displayName,
            description: team.description,
            channels: [],
          };
        }
      })
    );

    return NextResponse.json({
      teams: teamsWithChannels,
      total: teamsWithChannels.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching Teams channels:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
