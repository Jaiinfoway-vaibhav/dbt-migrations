import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

export async function GET(request: NextRequest) {
  try {
    // Check if Nango is configured
    if (!NANGO_SECRET_KEY) {
      return NextResponse.json(
        { error: "Nango is not configured", connections: [] },
        { status: 200 }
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

    // Get all connections from Nango and filter by user
    const response = await fetch(
      `https://api.nango.dev/connections`,
      {
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        },
      }
    );

    if (!response.ok) {
      console.error("Nango connections fetch failed:", response.status);
      return NextResponse.json({ connections: [] });
    }

    const data = await response.json();

    // Filter connections by user ID and map to our format
    const allConnections = data.connections || [];
    const userConnections = allConnections.filter((conn: any) =>
      conn.end_user?.id === userId || conn.connection_id?.includes(userId)
    );

    const connections = userConnections.map((conn: any) => ({
      provider: conn.provider_config_key || conn.provider,
      connectionId: conn.connection_id,
      email: conn.end_user?.email,
      created_at: conn.created,
    }));

    return NextResponse.json({ connections });
  } catch (error) {
    console.error("Error fetching Nango connections:", error);
    return NextResponse.json({ connections: [] });
  }
}
