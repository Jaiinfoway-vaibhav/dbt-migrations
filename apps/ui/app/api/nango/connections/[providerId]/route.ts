import { NextRequest, NextResponse } from "next/server";

const NANGO_SECRET_KEY = process.env.NANGO_SECRET_KEY;

export async function DELETE(
  request: NextRequest,
  { params }: { params: Promise<{ providerId: string }> }
) {
  try {
    const { providerId } = await params;

    // Check if Nango is configured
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

    // Delete the connection from Nango
    // Connection ID in Nango is typically the userId for this integration
    const response = await fetch(
      `https://api.nango.dev/connection/${encodeURIComponent(userId)}?provider_config_key=${encodeURIComponent(providerId)}`,
      {
        method: "DELETE",
        headers: {
          Authorization: `Bearer ${NANGO_SECRET_KEY}`,
        },
      }
    );

    if (!response.ok && response.status !== 404) {
      const errorData = await response.json().catch(() => ({}));
      console.error("Nango connection deletion failed:", errorData);
      return NextResponse.json(
        { error: "Failed to delete connection" },
        { status: response.status }
      );
    }

    return NextResponse.json({ success: true });
  } catch (error) {
    console.error("Error deleting Nango connection:", error);
    return NextResponse.json(
      { error: "Internal server error" },
      { status: 500 }
    );
  }
}
