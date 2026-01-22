"use client";

import { FC, useState, useEffect } from "react";
import { X, Save, AlertCircle } from "lucide-react";
import { SelectedSubagent, SelectedTool } from "../AgentBuilderExplorer";
import SubagentToolSelector from "./SubagentToolSelector";

interface SubagentConfigurationModalProps {
  isOpen: boolean;
  onClose: () => void;
  subagent?: SelectedSubagent | null;
  onSave: (subagent: SelectedSubagent) => void;
  existingSubagents?: SelectedSubagent[];
}

const SubagentConfigurationModal: FC<SubagentConfigurationModalProps> = ({
  isOpen,
  onClose,
  subagent,
  onSave,
  existingSubagents = [],
}) => {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [systemPrompt, setSystemPrompt] = useState("");
  const [selectedTools, setSelectedTools] = useState<SelectedTool[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const isEditing = !!subagent;

  useEffect(() => {
    if (isOpen) {
      if (subagent) {
        setName(subagent.name);
        setDescription(subagent.description || "");
        setSystemPrompt(subagent.system_prompt || "");
        setSelectedTools(subagent.tools || []);
      } else {
        setName("");
        setDescription("");
        setSystemPrompt("");
        setSelectedTools([]);
      }
      setErrors({});
    }
  }, [isOpen, subagent]);

  const validate = (): boolean => {
    const newErrors: Record<string, string> = {};

    // Name validation
    if (!name.trim()) {
      newErrors.name = "Name is required";
    } else if (name.trim().length < 3) {
      newErrors.name = "Name must be at least 3 characters";
    } else if (name.trim().length > 50) {
      newErrors.name = "Name must be at most 50 characters";
    } else if (!/^[a-zA-Z0-9_\s-]+$/.test(name.trim())) {
      newErrors.name = "Name can only contain letters, numbers, spaces, hyphens, and underscores";
    } else {
      // Check uniqueness (exclude current subagent if editing)
      const otherSubagents = isEditing
        ? existingSubagents.filter(sa => sa.id !== subagent.id)
        : existingSubagents;
      if (otherSubagents.some(sa => sa.name.trim().toLowerCase() === name.trim().toLowerCase())) {
        newErrors.name = "A subagent with this name already exists";
      }
    }

    // System prompt validation
    if (!systemPrompt.trim()) {
      newErrors.systemPrompt = "System prompt is required";
    } else if (systemPrompt.trim().length < 10) {
      newErrors.systemPrompt = "System prompt must be at least 10 characters";
    } else if (systemPrompt.trim().length > 2000) {
      newErrors.systemPrompt = "System prompt must be at most 2000 characters";
    }

    // Tools validation - only check if tools array is empty
    // Don't check for duplicates - tools can exist in both regular tools and subagents
    if (selectedTools.length === 0) {
      newErrors.tools = "At least one tool is required";
    }

    // Description validation
    if (description.trim().length > 500) {
      newErrors.description = "Description must be at most 500 characters";
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSave = () => {
    console.log("[SubagentModal] Attempting to save:", {
      name,
      systemPrompt: systemPrompt.length,
      selectedToolsCount: selectedTools.length,
      selectedTools: selectedTools.map(t => `${t.server}:${t.toolName}`),
    });

    if (!validate()) {
      console.log("[SubagentModal] Validation failed:", errors);
      return;
    }

    const subagentData: SelectedSubagent = {
      id: subagent?.id || `subagent-${Date.now()}`,
      name: name.trim(),
      description: description.trim(),
      system_prompt: systemPrompt.trim(),
      tools: selectedTools,
    };
    console.log("[SubagentModal] Saving subagent:", subagentData);
    onSave(subagentData);
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl w-full max-w-2xl max-h-[90vh] flex flex-col shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-gray-200 shrink-0">
          <h2 className="text-xl font-semibold text-gray-900">
            {isEditing ? "Edit Subagent" : "Create Subagent"}
          </h2>
          <button
            onClick={onClose}
            className="p-2 text-gray-400 hover:text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Name */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Name <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                if (errors.name) setErrors({ ...errors, name: "" });
              }}
              placeholder="e.g., email-management-agent"
              className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ${
                errors.name ? "border-red-500" : "border-gray-300"
              }`}
            />
            {errors.name && (
              <div className="flex items-center gap-1 mt-1 text-sm text-red-600">
                <AlertCircle size={14} />
                <span>{errors.name}</span>
              </div>
            )}
          </div>

          {/* Description */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Description
            </label>
            <textarea
              value={description}
              onChange={(e) => {
                setDescription(e.target.value);
                if (errors.description) setErrors({ ...errors, description: "" });
              }}
              placeholder="Optional description of what this subagent does"
              rows={2}
              className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 resize-none ${
                errors.description ? "border-red-500" : "border-gray-300"
              }`}
            />
            <div className="flex items-center justify-between mt-1">
              {errors.description && (
                <div className="flex items-center gap-1 text-sm text-red-600">
                  <AlertCircle size={14} />
                  <span>{errors.description}</span>
                </div>
              )}
              <span className={`text-xs ml-auto ${description.length > 500 ? "text-red-500" : "text-gray-500"}`}>
                {description.length}/500
              </span>
            </div>
          </div>

          {/* System Prompt */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              System Prompt <span className="text-red-500">*</span>
            </label>
            <textarea
              value={systemPrompt}
              onChange={(e) => {
                setSystemPrompt(e.target.value);
                if (errors.systemPrompt) setErrors({ ...errors, systemPrompt: "" });
              }}
              placeholder="Define the subagent's role and behavior..."
              rows={6}
              className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 resize-none ${
                errors.systemPrompt ? "border-red-500" : "border-gray-300"
              }`}
            />
            <div className="flex items-center justify-between mt-1">
              {errors.systemPrompt && (
                <div className="flex items-center gap-1 text-sm text-red-600">
                  <AlertCircle size={14} />
                  <span>{errors.systemPrompt}</span>
                </div>
              )}
              <span className={`text-xs ml-auto ${systemPrompt.length > 2000 ? "text-red-500" : "text-gray-500"}`}>
                {systemPrompt.length}/2000
              </span>
            </div>
          </div>

          {/* Tools */}
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Tools <span className="text-red-500">*</span>
            </label>
            {errors.tools && (
              <div className="flex items-center gap-1 mb-2 text-sm text-red-600">
                <AlertCircle size={14} />
                <span>{errors.tools}</span>
              </div>
            )}
            <SubagentToolSelector
              selectedTools={selectedTools}
              onToolsChange={(tools) => {
                console.log("[SubagentModal] Tools changed:", {
                  previousCount: selectedTools.length,
                  newCount: tools.length,
                  tools: tools.map(t => `${t.server}:${t.toolName}`),
                });
                setSelectedTools(tools);
                if (errors.tools) setErrors({ ...errors, tools: "" });
              }}
            />
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 p-6 border-t border-gray-200 shrink-0">
          <button
            onClick={onClose}
            className="px-4 py-2 text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
          >
            Cancel
          </button>
          <button
            onClick={handleSave}
            className="px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors flex items-center gap-2"
          >
            <Save size={16} />
            {isEditing ? "Save Changes" : "Create Subagent"}
          </button>
        </div>
      </div>
    </div>
  );
};

export default SubagentConfigurationModal;

