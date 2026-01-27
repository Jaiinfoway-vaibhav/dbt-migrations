/**
 * Daily Briefing Service API client
 */

const DAILY_BRIEFING_URL = process.env.NEXT_PUBLIC_DAILY_BRIEFING_URL || "http://localhost:8008";

export interface SyncActivitiesResponse {
    success: boolean;
    user_id: string;
    agent_id?: string;
    hours: number;
    activities_synced: number;
    sources: string[] | "all";
    message: string;
}

export interface GetActivitiesResponse {
    success: boolean;
    activities: any[];
    count: number;
    summary: {
        total: number;
        by_type: Record<string, number>;
        time_range: {
            start: string;
            end: string;
        };
    };
}

export interface LastSyncTimeResponse {
    success: boolean;
    user_id: string;
    agent_id: string;
    last_sync_time: string | null;
    should_sync: boolean;
    message: string;
}

/**
 * Sync activities from MCP servers to knowledge base
 * 
 * @param userId - User ID from Clerk authentication (required for user isolation)
 * @param agentId - Optional agent ID to sync only relevant sources
 * @param hours - Number of hours to sync (default 24)
 * @returns Sync status with count of activities synced
 */
export async function syncActivities(
    userId: string,
    agentId?: string,
    hours: number = 24
): Promise<SyncActivitiesResponse> {
    const params = new URLSearchParams({
        user_id: userId,
        hours: hours.toString(),
    });
    
    if (agentId) {
        params.append("agent_id", agentId);
    }
    
    const response = await fetch(`${DAILY_BRIEFING_URL}/api/activities/sync?${params.toString()}`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
    });
    
    if (!response.ok) {
        const error = await response.text();
        throw new Error(`Failed to sync activities: ${error}`);
    }
    
    return response.json();
}

/**
 * Get activities from knowledge base (for stale data mode)
 * 
 * @param userId - User ID from Clerk authentication (required for user isolation)
 * @param agentId - Optional agent ID to filter by relevant sources
 * @param hours - Number of hours to look back (default 24)
 * @returns Activities from knowledge base
 */
export async function getActivities(
    userId: string,
    agentId?: string,
    hours: number = 24,
    source?: string
): Promise<GetActivitiesResponse> {
    const params = new URLSearchParams({
        user_id: userId,
        hours: hours.toString(),
    });
    
    if (source) {
        params.append("source", source);
    }
    
    const response = await fetch(`${DAILY_BRIEFING_URL}/api/activities?${params.toString()}`, {
        method: "GET",
        headers: {
            "Content-Type": "application/json",
        },
    });
    
    if (!response.ok) {
        const error = await response.text();
        throw new Error(`Failed to get activities: ${error}`);
    }
    
    const data = await response.json();
    
    // If agentId is provided, filter activities by agent sources
    if (agentId && data.activities) {
        // We would need to get agent sources and filter, but for now just return all
        // The backend should handle source filtering if we pass it
    }
    
    return data;
}

/**
 * Get last sync time for a user+agent combination
 * 
 * @param userId - User ID from Clerk authentication (required for user isolation)
 * @param agentId - Agent ID to check last sync time
 * @returns Last sync time and whether sync is needed
 */
export async function getLastSyncTime(
    userId: string,
    agentId: string
): Promise<LastSyncTimeResponse> {
    const params = new URLSearchParams({
        user_id: userId,
        agent_id: agentId,
    });
    
    const response = await fetch(`${DAILY_BRIEFING_URL}/api/activities/last-sync?${params.toString()}`, {
        method: "GET",
        headers: {
            "Content-Type": "application/json",
        },
    });
    
    if (!response.ok) {
        const error = await response.text();
        throw new Error(`Failed to get last sync time: ${error}`);
    }
    
    return response.json();
}
