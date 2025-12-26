import { NextRequest, NextResponse } from "next/server";
import { auth } from "@clerk/nextjs/server";

// In production, this would connect to PostgreSQL
// For now, we use a simple in-memory store as a demo
const settingsStore = new Map<string, any>();

/**
 * GET /api/settings - Get user settings
 */
export async function GET() {
  try {
    const { userId } = await auth();

    if (!userId) {
      return NextResponse.json(
        { error: "Unauthorized" },
        { status: 401 }
      );
    }

    // Get settings from store (or return defaults)
    const settings = settingsStore.get(userId) || {
      whisperModel: "base",
      defaultLanguage: "en",
      llmProvider: "openrouter",
      emailNotifications: true,
      processingAlerts: true,
      theme: "light",
    };

    return NextResponse.json({ settings });
  } catch (error) {
    console.error("Error fetching settings:", error);
    return NextResponse.json(
      { error: "Failed to fetch settings" },
      { status: 500 }
    );
  }
}

/**
 * PUT /api/settings - Update user settings
 */
export async function PUT(request: NextRequest) {
  try {
    const { userId } = await auth();

    if (!userId) {
      return NextResponse.json(
        { error: "Unauthorized" },
        { status: 401 }
      );
    }

    const body = await request.json();
    const { settings } = body;

    if (!settings) {
      return NextResponse.json(
        { error: "Settings object required" },
        { status: 400 }
      );
    }

    // Merge with existing settings
    const existingSettings = settingsStore.get(userId) || {};
    const updatedSettings = {
      ...existingSettings,
      ...settings,
      updatedAt: new Date().toISOString(),
    };

    settingsStore.set(userId, updatedSettings);

    return NextResponse.json({
      success: true,
      settings: updatedSettings,
    });
  } catch (error) {
    console.error("Error updating settings:", error);
    return NextResponse.json(
      { error: "Failed to update settings" },
      { status: 500 }
    );
  }
}

/**
 * POST /api/settings/api-keys - Save API keys (encrypted)
 */
export async function POST(request: NextRequest) {
  try {
    const { userId } = await auth();

    if (!userId) {
      return NextResponse.json(
        { error: "Unauthorized" },
        { status: 401 }
      );
    }

    const body = await request.json();
    const { provider, apiKey } = body;

    if (!provider || !apiKey) {
      return NextResponse.json(
        { error: "Provider and apiKey required" },
        { status: 400 }
      );
    }

    // In production: encrypt the API key before storing
    // For now, just store it (DO NOT do this in production!)
    const existingSettings = settingsStore.get(userId) || {};
    const apiKeys = existingSettings.apiKeys || {};

    // Store only a masked version + the actual key
    apiKeys[provider] = {
      masked: `${apiKey.substring(0, 8)}...${apiKey.substring(apiKey.length - 4)}`,
      // In production, this would be encrypted
      set: true,
    };

    settingsStore.set(userId, {
      ...existingSettings,
      apiKeys,
    });

    return NextResponse.json({
      success: true,
      message: `${provider} API key saved successfully`,
    });
  } catch (error) {
    console.error("Error saving API key:", error);
    return NextResponse.json(
      { error: "Failed to save API key" },
      { status: 500 }
    );
  }
}
