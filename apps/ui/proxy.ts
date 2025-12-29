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

