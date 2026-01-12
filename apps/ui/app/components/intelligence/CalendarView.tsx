"use client";

import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { CALENDAR_SERVICE_URL } from "@/lib/config/api-urls";
import {
  Calendar,
  Clock,
  MapPin,
  Users,
  X,
  ChevronLeft,
  ChevronRight,
  Video,
  RefreshCw,
} from "lucide-react";

interface CalendarEvent {
  id: string;
  summary: string;
  description?: string;
  start: string;
  end: string;
  location?: string;
  attendees?: string[];
  created_at?: string;
}

interface CalendarViewProps {
  userId: string;
  onClose: () => void;
}

export function CalendarView({ userId, onClose }: CalendarViewProps) {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedDate, setSelectedDate] = useState(new Date());
  const [viewMode, setViewMode] = useState<"day" | "week" | "month">("day");

  useEffect(() => {
    fetchEvents();
  }, [userId]);

  const fetchEvents = async () => {
    setIsLoading(true);
    setError(null);

    try {
        const response = await fetch(
          `${CALENDAR_SERVICE_URL}/api/calendar/events?user_id=${userId}`
        );

      if (!response.ok) {
        throw new Error("Failed to fetch calendar events");
      }

      const data = await response.json();
      setEvents(data.events || []);
    } catch (err: any) {
      console.error("Failed to fetch calendar events:", err);
      setError(err.message || "Failed to load calendar events");
    } finally {
      setIsLoading(false);
    }
  };

  const formatTime = (isoString: string) => {
    const date = new Date(isoString);
    return date.toLocaleTimeString("en-US", {
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    });
  };

  const formatDate = (isoString: string) => {
    const date = new Date(isoString);
    return date.toLocaleDateString("en-US", {
      weekday: "short",
      month: "short",
      day: "numeric",
    });
  };

  const isToday = (isoString: string) => {
    const eventDate = new Date(isoString);
    const today = new Date();
    return eventDate.toDateString() === today.toDateString();
  };

  const isTomorrow = (isoString: string) => {
    const eventDate = new Date(isoString);
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    return eventDate.toDateString() === tomorrow.toDateString();
  };

  const getEventTimeLabel = (startTime: string) => {
    if (isToday(startTime)) return "Today";
    if (isTomorrow(startTime)) return "Tomorrow";
    return formatDate(startTime);
  };

  // Group events by date
  const groupedEvents = events.reduce((acc, event) => {
    const dateKey = new Date(event.start).toDateString();
    if (!acc[dateKey]) {
      acc[dateKey] = [];
    }
    acc[dateKey].push(event);
    return acc;
  }, {} as Record<string, CalendarEvent[]>);

  // Sort events by start time within each group
  Object.keys(groupedEvents).forEach((dateKey) => {
    groupedEvents[dateKey].sort(
      (a, b) => new Date(a.start).getTime() - new Date(b.start).getTime()
    );
  });

  // Get sorted date keys
  const sortedDates = Object.keys(groupedEvents).sort(
    (a, b) => new Date(a).getTime() - new Date(b).getTime()
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm">
      <motion.div
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0, scale: 0.95 }}
        className="w-full max-w-4xl bg-white rounded-2xl shadow-2xl max-h-[90vh] overflow-hidden flex flex-col"
      >
        {/* Header */}
        <div className="bg-gradient-to-r from-blue-500 to-purple-600 px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-white/20 backdrop-blur-sm rounded-xl flex items-center justify-center">
              <Calendar className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-white">My Calendar</h2>
              <p className="text-sm text-white/80">
                {events.length} event{events.length !== 1 ? "s" : ""} scheduled
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={fetchEvents}
              className="p-2 hover:bg-white/20 rounded-lg transition-colors"
              title="Refresh"
            >
              <RefreshCw
                className={`w-5 h-5 text-white ${isLoading ? "animate-spin" : ""}`}
              />
            </button>
            <button
              onClick={onClose}
              className="p-2 hover:bg-white/20 rounded-lg transition-colors"
            >
              <X className="w-5 h-5 text-white" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6">
          {isLoading ? (
            <div className="flex items-center justify-center py-12">
              <div className="text-center">
                <div className="w-12 h-12 border-4 border-blue-500/30 border-t-blue-500 rounded-full animate-spin mx-auto mb-4" />
                <p className="text-gray-500">Loading calendar events...</p>
              </div>
            </div>
          ) : error ? (
            <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
              <p className="text-red-800">{error}</p>
              <button
                onClick={fetchEvents}
                className="mt-4 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors"
              >
                Try Again
              </button>
            </div>
          ) : events.length === 0 ? (
            <div className="text-center py-12">
              <div className="w-16 h-16 bg-gray-100 rounded-full flex items-center justify-center mx-auto mb-4">
                <Calendar className="w-8 h-8 text-gray-400" />
              </div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">
                No events scheduled
              </h3>
              <p className="text-gray-500 mb-6">
                Your calendar is empty. Schedule a meeting or add time blocks to get
                started.
              </p>
            </div>
          ) : (
            <div className="space-y-6">
              {sortedDates.map((dateKey) => (
                <div key={dateKey}>
                  <h3 className="text-sm font-semibold text-gray-500 uppercase mb-3">
                    {getEventTimeLabel(groupedEvents[dateKey][0].start)}
                  </h3>
                  <div className="space-y-3">
                    {groupedEvents[dateKey].map((event) => (
                      <motion.div
                        key={event.id}
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="bg-white border border-gray-200 rounded-xl p-4 hover:shadow-md transition-shadow"
                      >
                        <div className="flex items-start gap-4">
                          {/* Time */}
                          <div className="flex-shrink-0 text-center">
                            <div className="w-16 h-16 bg-gradient-to-br from-blue-500 to-purple-600 rounded-lg flex flex-col items-center justify-center">
                              <span className="text-xs text-white/80">
                                {new Date(event.start).toLocaleDateString("en-US", {
                                  month: "short",
                                })}
                              </span>
                              <span className="text-2xl font-bold text-white">
                                {new Date(event.start).getDate()}
                              </span>
                            </div>
                          </div>

                          {/* Event Details */}
                          <div className="flex-1 min-w-0">
                            <h4 className="text-lg font-semibold text-gray-900 mb-1">
                              {event.summary}
                            </h4>

                            <div className="flex flex-wrap items-center gap-4 text-sm text-gray-500">
                              <div className="flex items-center gap-1">
                                <Clock className="w-4 h-4" />
                                <span>
                                  {formatTime(event.start)} - {formatTime(event.end)}
                                </span>
                              </div>

                              {event.location && (
                                <div className="flex items-center gap-1">
                                  <MapPin className="w-4 h-4" />
                                  <span>{event.location}</span>
                                </div>
                              )}

                              {event.attendees && event.attendees.length > 0 && (
                                <div className="flex items-center gap-1">
                                  <Users className="w-4 h-4" />
                                  <span>{event.attendees.length} attendees</span>
                                </div>
                              )}
                            </div>

                            {event.description && (
                              <p className="mt-2 text-sm text-gray-600">
                                {event.description}
                              </p>
                            )}

                            {/* Attendees List */}
                            {event.attendees && event.attendees.length > 0 && (
                              <div className="mt-3 flex flex-wrap gap-2">
                                {event.attendees.map((attendee, idx) => (
                                  <span
                                    key={idx}
                                    className="inline-flex items-center px-2 py-1 bg-gray-100 text-gray-700 rounded text-xs"
                                  >
                                    {attendee}
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                        </div>
                      </motion.div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Footer - Info about calendar mode */}
        <div className="bg-gray-50 border-t border-gray-200 px-6 py-3">
          <p className="text-xs text-gray-500 text-center">
            📅 Viewing in-memory calendar. Connect Google Calendar for full sync.
          </p>
        </div>
      </motion.div>
    </div>
  );
}
