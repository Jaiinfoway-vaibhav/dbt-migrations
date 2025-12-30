import { FC, useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { Bell, Loader2, MessageSquare, ExternalLink } from "lucide-react";

interface Notification {
    id: string;
    type: string;
    title: string;
    content: string;
    link: string;
    is_read: boolean;
    created_at: string;
}

interface NotificationCenterProps {
    currentUserId: string;
    onConversationSelect?: (conversationId: string) => void;
}

const NotificationCenter: FC<NotificationCenterProps> = ({ currentUserId, onConversationSelect: _onConversationSelect }) => {
    const router = useRouter();
    const [notifications, setNotifications] = useState<Notification[]>([]);
    const [isOpen, setIsOpen] = useState(false);
    const [loading, setLoading] = useState(false);
    
    // Debug: Log when component receives user ID
    useEffect(() => {
        console.log(`[NotificationCenter] Component mounted with currentUserId: "${currentUserId}"`);
    }, [currentUserId]);

    const wsRef = useRef<WebSocket | null>(null);
    const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);

    const fetchNotifications = async () => {
        if (!currentUserId || currentUserId === "anonymous" || currentUserId === "") {
            console.warn(`[NotificationCenter] ⚠️ Skipping fetch - invalid user ID: "${currentUserId}"`);
            setNotifications([]);
            return;
        }
        console.log(`[NotificationCenter] 🔍 Fetching notifications for user: ${currentUserId}`);
        setLoading(true);
        try {
            const url = "http://localhost:8004/api/notifications/";
            console.log(`[NotificationCenter] Making request to: ${url}`);
            console.log(`[NotificationCenter] Headers: X-User-Id=${currentUserId}`);
            
            const res = await fetch(url, {
                headers: { 
                    "X-User-Id": currentUserId,
                    "Content-Type": "application/json"
                }
            });
            console.log(`[NotificationCenter] Response status: ${res.status}`);
            
            if (res.ok) {
                const data = await res.json();
                console.log(`[NotificationCenter] ✅ Received ${data.length} notifications:`, data);
                setNotifications(data || []);
            } else {
                const errorText = await res.text();
                console.error(`[NotificationCenter] ❌ Failed to fetch: ${res.status} - ${errorText}`);
                setNotifications([]);
            }
        } catch (err) {
            console.error("[NotificationCenter] ❌ Exception fetching notifications:", err);
            setNotifications([]);
        } finally {
            setLoading(false);
        }
    };

    // Setup WebSocket for real-time notifications
    useEffect(() => {
        if (!currentUserId || currentUserId === "anonymous") {
            console.warn(`[NotificationCenter] ⚠️ Skipping setup - invalid user ID: "${currentUserId}"`);
            return;
        }

        console.log(`[NotificationCenter] ✅ Setting up for user: ${currentUserId}`);

        // Connect to a notification WebSocket (using a dummy session ID for user-level tracking)
        const connectNotificationWebSocket = () => {
            if (wsRef.current?.readyState === WebSocket.OPEN) {
                return;
            }

            const wsUrl = process.env.NEXT_PUBLIC_WEBSOCKET_URL || "ws://localhost:8004";
            // Use a special session ID for notifications - backend will track by user_id
            const notificationSessionId = `notifications-${currentUserId}`;
            const url = `${wsUrl}/ws/chat/${notificationSessionId}?user_id=${currentUserId}`;

            try {
                const ws = new WebSocket(url);
                wsRef.current = ws;

                ws.onopen = () => {
                    console.log("[NotificationCenter] WebSocket connected for notifications");
                };

                ws.onmessage = (event) => {
                    try {
                        const message = JSON.parse(event.data);
                        
                        // Handle notification messages ONLY
                        // DO NOT auto-open conversations - user must click notification
                        if (message.type === "notification" && message.notification) {
                            const newNotification = message.notification;
                            console.log("[NotificationCenter] Received notification:", newNotification);
                            setNotifications((prev) => {
                                // Check if notification already exists
                                const exists = prev.some((n) => n.id === newNotification.id);
                                if (exists) return prev;
                                
                                // Add new notification at the beginning
                                // This will show in the dropdown - user must click to open
                                return [newNotification, ...prev];
                            });
                        }
                        // Ignore all other message types - we only handle notifications here
                    } catch (err) {
                        console.error("[NotificationCenter] Error parsing WebSocket message:", err);
                    }
                };

                ws.onerror = (_error) => {
                    // WebSocket errors don't provide much detail in the error object
                    // The actual error is usually in onclose with a code
                    console.warn("[NotificationCenter] WebSocket error occurred (check onclose for details)");
                };

                ws.onclose = (event) => {
                    if (event.code === 1008) {
                        console.error(`[NotificationCenter] WebSocket connection rejected (403 Forbidden). Code: ${event.code}, Reason: ${event.reason || 'Policy Violation'}`);
                        // Don't reconnect if we got a 403 - there's a configuration issue
                        return;
                    }
                    console.log(`[NotificationCenter] WebSocket disconnected (code: ${event.code}), reconnecting...`);
                    // Reconnect after 3 seconds
                    reconnectTimeoutRef.current = setTimeout(() => {
                        connectNotificationWebSocket();
                    }, 3000);
                };
            } catch (err) {
                console.error("[NotificationCenter] Failed to create WebSocket:", err);
            }
        };

        // Initial fetch and WebSocket connection
        console.log(`[NotificationCenter] Starting initial fetch for user: ${currentUserId}`);
        fetchNotifications().then(() => {
            console.log(`[NotificationCenter] Initial fetch completed`);
        }).catch((err) => {
            console.error(`[NotificationCenter] Initial fetch failed:`, err);
        });
        connectNotificationWebSocket();

        // Poll every 30 seconds as fallback
        const interval = setInterval(fetchNotifications, 30000);

        return () => {
            clearInterval(interval);
            if (reconnectTimeoutRef.current) {
                clearTimeout(reconnectTimeoutRef.current);
            }
            if (wsRef.current) {
                wsRef.current.close();
                wsRef.current = null;
            }
        };
    }, [currentUserId]);

    const markAsRead = async (id: string) => {
        try {
            await fetch(`http://localhost:8004/api/notifications/${id}/read`, {
                method: "POST",
                headers: { "X-User-Id": currentUserId }
            });
            setNotifications(prev => prev.map(n => n.id === id ? { ...n, is_read: true } : n));
        } catch (err) {
            console.error("Failed to mark as read:", err);
        }
    };

    const unreadCount = notifications.filter(n => !n.is_read).length;

    return (
        <div className="relative">
            <button
                onClick={() => setIsOpen(!isOpen)}
                className="p-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors relative"
            >
                <Bell size={18} />
                {unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] bg-red-500 text-white text-[10px] font-bold rounded-full flex items-center justify-center px-1 shadow-lg border-2 border-white">
                        {unreadCount > 99 ? '99+' : unreadCount}
                    </span>
                )}
            </button>

            {isOpen && (
                <>
                    <div
                        className="fixed inset-0 z-[450] bg-black/20"
                        onClick={() => setIsOpen(false)}
                    />
                    <div className="fixed right-4 top-20 w-80 bg-white rounded-2xl shadow-2xl border border-gray-200 z-[500] overflow-hidden">
                        <div className="p-4 border-b border-gray-100 flex items-center justify-between bg-gray-50/50">
                            <h3 className="font-semibold text-gray-900 flex items-center gap-2">
                                <Bell size={16} />
                                Notifications
                            </h3>
                            <span className="text-xs text-gray-500 font-medium bg-white px-2 py-0.5 rounded-full border border-gray-100 shadow-sm">
                                {unreadCount} New
                            </span>
                        </div>

                        <div className="max-h-[400px] overflow-y-auto scrollbar-thin">
                            {loading ? (
                                <div className="p-8 text-center bg-white">
                                    <Loader2 className="w-6 h-6 text-gray-400 animate-spin mx-auto mb-2" />
                                    <p className="text-xs text-gray-500">Loading notifications...</p>
                                </div>
                            ) : notifications.length === 0 ? (
                                <div className="p-8 text-center bg-white">
                                    <div className="w-12 h-12 bg-gray-50 rounded-full flex items-center justify-center mx-auto mb-3 text-gray-300">
                                        <Bell size={24} />
                                    </div>
                                    <p className="text-sm text-gray-500 font-medium">No notifications yet</p>
                                    <p className="text-xs text-gray-400 mt-1">We&apos;ll alert you here for new activity</p>
                                </div>
                            ) : (
                                <div className="divide-y divide-gray-50">
                                    {notifications.map((notif) => (
                                        <div
                                            key={notif.id}
                                            className={`p-4 hover:bg-gray-50 transition-colors cursor-pointer group relative ${!notif.is_read ? 'bg-purple-50/30' : ''}`}
                                            onClick={async () => {
                                                console.log(`[NotificationCenter] Clicked notification:`, notif);
                                                
                                                if (!notif.is_read) {
                                                    console.log(`[NotificationCenter] Marking notification as read: ${notif.id}`);
                                                    await markAsRead(notif.id);
                                                }
                                                
                                                // Extract conversation ID from link
                                                // Link format: /dashboard/v2?chatId={conversation_id} or /studio?conversationId={id}
                                                try {
                                                    const url = new URL(notif.link, window.location.origin);
                                                    console.log(`[NotificationCenter] Parsed URL:`, url.href);
                                                    const conversationId = url.searchParams.get('chatId') || url.searchParams.get('conversationId');
                                                    console.log(`[NotificationCenter] Extracted conversationId:`, conversationId);
                                                    
                                                    if (conversationId) {
                                                        // Open chat in a new tab
                                                        const targetUrl = `${window.location.origin}/studio?conversationId=${conversationId}`;
                                                        console.log(`[NotificationCenter] 🚀 Clicked notification, opening in new tab: ${targetUrl}`);
                                                        setIsOpen(false);
                                                        
                                                        // Open in new tab
                                                        window.open(targetUrl, '_blank');
                                                    } else {
                                                        // Fallback to original link
                                                        console.log(`[NotificationCenter] No conversationId found, using original link: ${notif.link}`);
                                                        setIsOpen(false);
                                                        // Open in new tab
                                                        const fullLink = notif.link.startsWith('http') 
                                                            ? notif.link 
                                                            : `${window.location.origin}${notif.link}`;
                                                        window.open(fullLink, '_blank');
                                                    }
                                                } catch (err) {
                                                    console.error(`[NotificationCenter] Error parsing notification link:`, err);
                                                    // Fallback: try direct navigation
                                                    setIsOpen(false);
                                                    router.push(notif.link);
                                                }
                                            }}
                                        >
                                            <div className="flex gap-3">
                                                <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${notif.type === 'invite' ? 'bg-purple-100 text-purple-600' : 'bg-blue-100 text-blue-600'}`}>
                                                    <MessageSquare size={16} />
                                                </div>
                                                <div className="flex-1 min-w-0">
                                                    <p className={`text-sm ${!notif.is_read ? 'font-semibold text-gray-900' : 'font-medium text-gray-700'} truncate`}>
                                                        {notif.title}
                                                    </p>
                                                    <p className="text-xs text-gray-500 mt-0.5 line-clamp-2 leading-relaxed">
                                                        {notif.content}
                                                    </p>
                                                    <div className="flex items-center gap-2 mt-2">
                                                        <span className="text-[10px] text-gray-400 font-medium">
                                                            {new Date(notif.created_at).toLocaleDateString()}
                                                        </span>
                                                        <span className="text-[10px] text-purple-600 font-semibold flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
                                                            View Chat <ExternalLink size={10} />
                                                        </span>
                                                    </div>
                                                </div>
                                                {!notif.is_read && (
                                                    <div className="w-2 h-2 bg-purple-500 rounded-full shrink-0 mt-1.5" />
                                                )}
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            )}
                        </div>

                        {notifications.length > 0 && (
                            <div className="p-3 bg-gray-50/50 border-t border-gray-100 text-center">
                                <button
                                    className="text-xs text-gray-500 hover:text-purple-600 font-medium transition-colors"
                                    onClick={() => { /* Handle clear all? */ }}
                                >
                                    Dismiss all notifications
                                </button>
                            </div>
                        )}
                    </div>
                </>
            )}
        </div>
    );
};

export default NotificationCenter;
