import { NextRequest, NextResponse } from "next/server";

const INTELLIGENCE_SERVICE_URL = process.env.INTELLIGENCE_SERVICE_URL || "http://localhost:8009";

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  try {
    const resolvedParams = await params;
    const path = resolvedParams.path.join("/");
    const searchParams = request.nextUrl.searchParams.toString();
    const url = `${INTELLIGENCE_SERVICE_URL}/api/intelligence/${path}${searchParams ? `?${searchParams}` : ""}`;

    console.log("[Intelligence API Proxy] GET:", url);

    const response = await fetch(url, {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    });

    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch (error: any) {
    console.error("[Intelligence API Proxy] Error:", error);
    return NextResponse.json(
      { error: "Failed to fetch from intelligence service", details: error.message },
      { status: 500 }
    );
  }
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ path: string[] }> }
) {
  try {
    const resolvedParams = await params;
    const path = resolvedParams.path.join("/");
    const searchParams = request.nextUrl.searchParams.toString();
    const url = `${INTELLIGENCE_SERVICE_URL}/api/intelligence/${path}${searchParams ? `?${searchParams}` : ""}`;

    console.log("[Intelligence API Proxy] POST:", url);

    const body = await request.text();

    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: body || undefined,
    });

    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch (error: any) {
    console.error("[Intelligence API Proxy] Error:", error);
    return NextResponse.json(
      { error: "Failed to fetch from intelligence service", details: error.message },
      { status: 500 }
    );
  }
}
