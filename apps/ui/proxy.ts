import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";

// Define public routes that don't require authentication
const isPublicRoute = createRouteMatcher([
  "/", // Root route - handled by client-side redirect logic
  "/sign-in(.*)",
  "/sign-up(.*)",
  "/share/(.*)", // Public shared chat links
  "/api/health(.*)",
  "/api/webhooks(.*)",
  // Allow internal service-to-service calls for MCP integrations
  // These endpoints authenticate via Nango, not Clerk
  "/api/nango/gmail(.*)",
  "/api/nango/github(.*)",
  "/api/nango/zoho(.*)",
  "/api/nango/slack(.*)",
  "/api/nango/drive(.*)",
  "/api/nango/zoom(.*)",
  "/api/nango/teams(.*)",
  "/api/nango/connections(.*)",
]);

export default clerkMiddleware(async (auth, request) => {
  // Check if this is a studio route with shareToken (allow anonymous access)
  // Parse URL to check for shareToken query parameter
  let shareToken: string | null = null;
  try {
    const url = new URL(request.url);
    shareToken = url.searchParams.get('shareToken');
  } catch (e) {
    // If URL parsing fails, continue with normal auth check
    console.warn('Failed to parse URL in middleware:', e);
  }
  
  // Allow /studio route if shareToken is present (for anonymous public access)
  if (request.nextUrl.pathname === '/studio' && shareToken) {
    // Public route - allow through without authentication
    console.log(`[Middleware] Allowing anonymous access to /studio with shareToken: ${shareToken}`);
    return;
  }
  
  // Only protect routes that are not public
  // auth.protect() automatically handles redirects to sign-in for unauthenticated users
  if (!isPublicRoute(request)) {
    await auth.protect();
  }
  // Public routes are allowed through without authentication check
});

export const config = {
  matcher: [
    // Skip Next.js internals and all static files, unless found in search params
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    // Always run for API routes
    "/(api|trpc)(.*)",
  ],
};

