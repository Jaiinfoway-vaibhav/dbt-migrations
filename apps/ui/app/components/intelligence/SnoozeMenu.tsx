"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Clock, Sun, Moon, Calendar, X } from "lucide-react";

interface SnoozeMenuProps {
  activity: any;
  onSnooze: (durationMinutes: number) => Promise<void>;
  onClose: () => void;
}

export function SnoozeMenu({ activity, onSnooze, onClose }: SnoozeMenuProps) {
  const [snoozing, setSnoozing] = useState(false);
  const [showCustom, setShowCustom] = useState(false);
  const [customHours, setCustomHours] = useState(1);
  const [customMinutes, setCustomMinutes] = useState(0);

  const handleSnooze = async (minutes: number) => {
    try {
      setSnoozing(true);
      await onSnooze(minutes);
      onClose();
    } catch (error) {
      console.error("Failed to snooze activity:", error);
      alert("Failed to snooze activity. Please try again.");
    } finally {
      setSnoozing(false);
    }
  };

  const handleCustomSnooze = async () => {
    const totalMinutes = customHours * 60 + customMinutes;
    if (totalMinutes > 0) {
      await handleSnooze(totalMinutes);
    }
  };

  const snoozeOptions = [
    { label: "30 minutes", minutes: 30, icon: Clock, color: "from-blue-500 to-cyan-500" },
    { label: "1 hour", minutes: 60, icon: Clock, color: "from-indigo-500 to-blue-500" },
    { label: "2 hours", minutes: 120, icon: Clock, color: "from-purple-500 to-indigo-500" },
    { label: "Later today (5 PM)", minutes: calculateMinutesUntil(17, 0), icon: Sun, color: "from-orange-500 to-amber-500" },
    { label: "Tomorrow (9 AM)", minutes: calculateMinutesUntil(9, 0, true), icon: Moon, color: "from-slate-600 to-slate-700" },
  ];

  function calculateMinutesUntil(targetHour: number, targetMinute: number, tomorrow: boolean = false): number {
    const now = new Date();
    const target = new Date();

    target.setHours(targetHour, targetMinute, 0, 0);

    if (tomorrow || target <= now) {
      target.setDate(target.getDate() + 1);
    }

    return Math.round((target.getTime() - now.getTime()) / (1000 * 60));
  }

  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="fixed inset-0 bg-black/30 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        onClick={onClose}
      >
        <motion.div
          initial={{ scale: 0.9, y: 20, opacity: 0 }}
          animate={{ scale: 1, y: 0, opacity: 1 }}
          exit={{ scale: 0.9, y: 20, opacity: 0 }}
          onClick={(e) => e.stopPropagation()}
          className="bg-white rounded-2xl shadow-2xl w-full max-w-md overflow-hidden"
        >
          {/* Header */}
          <div className="flex items-center justify-between p-6 border-b border-gray-200 bg-gradient-to-r from-indigo-50 to-purple-50">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 bg-gradient-to-r from-indigo-600 to-purple-600 rounded-xl flex items-center justify-center">
                <Clock className="w-5 h-5 text-white" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-gray-900">Snooze Activity</h3>
                <p className="text-xs text-gray-600">Remind me later</p>
              </div>
            </div>
            <button
              onClick={onClose}
              className="p-2 hover:bg-white/50 rounded-lg transition-colors"
            >
              <X className="w-5 h-5 text-gray-600" />
            </button>
          </div>

          {/* Quick Options */}
          <div className="p-6 space-y-3">
            {snoozeOptions.map((option, index) => {
              const IconComponent = option.icon;
              return (
                <motion.button
                  key={index}
                  whileHover={{ scale: 1.02 }}
                  whileTap={{ scale: 0.98 }}
                  onClick={() => handleSnooze(option.minutes)}
                  disabled={snoozing}
                  className={`w-full flex items-center gap-4 p-4 bg-gradient-to-r ${option.color} text-white rounded-xl hover:shadow-lg transition-all disabled:opacity-50 disabled:cursor-not-allowed`}
                >
                  <div className="w-10 h-10 bg-white/20 rounded-lg flex items-center justify-center">
                    <IconComponent className="w-5 h-5" />
                  </div>
                  <div className="flex-1 text-left">
                    <p className="font-medium">{option.label}</p>
                    <p className="text-xs opacity-90">
                      {option.minutes < 120
                        ? `Snooze for ${option.minutes} min`
                        : `About ${Math.round(option.minutes / 60)} hours from now`}
                    </p>
                  </div>
                </motion.button>
              );
            })}

            {/* Custom Time Option */}
            <motion.button
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              onClick={() => setShowCustom(!showCustom)}
              className="w-full flex items-center gap-4 p-4 bg-gradient-to-r from-gray-600 to-gray-700 text-white rounded-xl hover:shadow-lg transition-all"
            >
              <div className="w-10 h-10 bg-white/20 rounded-lg flex items-center justify-center">
                <Calendar className="w-5 h-5" />
              </div>
              <div className="flex-1 text-left">
                <p className="font-medium">Custom Time</p>
                <p className="text-xs opacity-90">Set your own duration</p>
              </div>
            </motion.button>

            {/* Custom Time Picker */}
            <AnimatePresence>
              {showCustom && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }}
                  className="overflow-hidden"
                >
                  <div className="bg-gray-50 border-2 border-gray-200 rounded-xl p-4 space-y-4">
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-gray-700 mb-2">
                          Hours
                        </label>
                        <input
                          type="number"
                          min="0"
                          max="24"
                          value={customHours}
                          onChange={(e) => setCustomHours(parseInt(e.target.value) || 0)}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-600"
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-gray-700 mb-2">
                          Minutes
                        </label>
                        <input
                          type="number"
                          min="0"
                          max="59"
                          value={customMinutes}
                          onChange={(e) => setCustomMinutes(parseInt(e.target.value) || 0)}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-600"
                        />
                      </div>
                    </div>
                    <button
                      onClick={handleCustomSnooze}
                      disabled={snoozing || (customHours === 0 && customMinutes === 0)}
                      className="w-full px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-medium rounded-xl hover:from-indigo-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                    >
                      {snoozing ? "Snoozing..." : `Snooze for ${customHours}h ${customMinutes}m`}
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {/* Info */}
          <div className="px-6 pb-6">
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
              <p className="text-xs text-blue-900">
                💡 This activity will reappear after the selected time has passed
              </p>
            </div>
          </div>
        </motion.div>
      </motion.div>
    </AnimatePresence>
  );
}
