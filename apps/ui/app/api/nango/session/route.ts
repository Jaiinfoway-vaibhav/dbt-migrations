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
    const { userId } = body;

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
      return NextResponse.json(
        { error: "Failed to create session token" },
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
