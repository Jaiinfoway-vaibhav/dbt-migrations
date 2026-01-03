"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Provider as ReduxProvider } from "react-redux";
import { WebSocketProvider } from "./lib/websocket";
import { store } from "./lib/store/store";
import { UserSync } from "./components/UserSync";
import { useState } from "react";

export function Providers({ children }: { children: React.ReactNode }) {
    // Create QueryClient inside component to avoid sharing between requests
    const [queryClient] = useState(
        () =>
            new QueryClient({
                defaultOptions: {
                    queries: {
                        staleTime: 1000 * 60 * 5, // 5 minutes
                        refetchOnWindowFocus: false,
                    },
                },
            })
    );

    return (
        <ReduxProvider store={store}>
            <QueryClientProvider client={queryClient}>
                <UserSync />
                <WebSocketProvider>{children}</WebSocketProvider>
            </QueryClientProvider>
        </ReduxProvider>
    );
}

