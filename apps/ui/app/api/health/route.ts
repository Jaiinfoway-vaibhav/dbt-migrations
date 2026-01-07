import { NextResponse } from 'next/server';

/**
 * Health check endpoint for Cloud Run
 * Used by Cloud Run health checks and monitoring
 */
export async function GET() {
  return NextResponse.json(
    {
      status: 'healthy',
      service: 'ui',
      version: '1.0.0',
      timestamp: new Date().toISOString(),
    },
    { status: 200 }
  );
}

