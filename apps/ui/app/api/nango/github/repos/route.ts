import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

/**
 * Fetch GitHub repos for a user using their Nango connection.
 * GET /api/nango/github/repos?userId=xxx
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

    if (!userId) {
      return NextResponse.json(
        { error: "userId is required" },
        { status: 400 }
      );
    }

    // First, get the user's GitHub connection from Nango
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

    // Find GitHub connection for this user
    const githubConnection = allConnections.find((conn: any) =>
      (conn.provider_config_key === "github" || conn.provider === "github") &&
      (conn.end_user?.id === userId || conn.connection_id?.includes(userId))
    );

    // If no user-specific connection, try the first GitHub connection (for demo)
    const connection = githubConnection || allConnections.find((conn: any) =>
      conn.provider_config_key === "github" || conn.provider === "github"
    );

    if (!connection) {
      return NextResponse.json(
        { error: "No GitHub connection found. Please connect GitHub first.", repos: [] },
        { status: 404 }
      );
    }

    // Get the access token for this connection using Nango proxy
    // Nango provides a proxy that automatically injects the access token
    const proxyResponse = await fetch(
      `https://api.nango.dev/proxy/user/repos?per_page=100&sort=updated`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
          "Connection-Id": connection.connection_id,
          "Provider-Config-Key": connection.provider_config_key,
        },
      }
    );

    if (!proxyResponse.ok) {
      const errorText = await proxyResponse.text();
      console.error("GitHub API error:", errorText);
      return NextResponse.json(
        { error: "Failed to fetch repos from GitHub", details: errorText },
        { status: proxyResponse.status }
      );
    }

    const repos = await proxyResponse.json();

    // Map to a cleaner format
    const mappedRepos = repos.map((repo: any) => ({
      id: repo.id,
      name: repo.name,
      full_name: repo.full_name,
      description: repo.description,
      html_url: repo.html_url,
      language: repo.language,
      stargazers_count: repo.stargazers_count,
      forks_count: repo.forks_count,
      private: repo.private,
      updated_at: repo.updated_at,
      created_at: repo.created_at,
    }));

    return NextResponse.json({
      repos: mappedRepos,
      total: mappedRepos.length,
      connection: {
        id: connection.connection_id,
        provider: connection.provider_config_key,
        user_email: connection.end_user?.email,
      },
    });
  } catch (error) {
    console.error("Error fetching GitHub repos:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
