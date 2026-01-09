import { FC, useState } from "react";
import { Plus, Trash2, Edit2, X, Check } from "lucide-react";

export interface HILCustomRule {
    id: string;
    tool_name: string;
    field: string;
    condition: "<" | ">" | "==" | "!=" | "contains" | "regex";
    value: string | number;
    action: "auto_approve" | "require_approval";
}

interface HILRuleBuilderProps {
    rules: HILCustomRule[];
    criticalTools: string[];
    onRulesChange: (rules: HILCustomRule[]) => void;
}

const CONDITION_OPTIONS: Array<{ value: HILCustomRule["condition"]; label: string; description: string }> = [
    { value: "<", label: "Less Than (<)", description: "Numeric comparison" },
    { value: ">", label: "Greater Than (>)", description: "Numeric comparison" },
    { value: "==", label: "Equals (==)", description: "Exact match" },
    { value: "!=", label: "Not Equals (!=)", description: "Not equal" },
    { value: "contains", label: "Contains", description: "String contains value" },
    { value: "regex", label: "Regex Match", description: "Regular expression pattern" },
];

const TOOL_OPTIONS = [
    { value: "execute_sql_query", label: "Execute SQL Query", category: "Database" },
    { value: "process_claim", label: "Process Claim", category: "Insurance" },
    { value: "record_claim_decision", label: "Record Claim Decision", category: "Insurance" },
    { value: "query_pending_claims", label: "Query Pending Claims", category: "Insurance" },
    { value: "search_snowflake_policy", label: "Search Snowflake Policy", category: "Insurance" },
    { value: "extract_text_from_document", label: "Extract Text from Document", category: "Insurance" },
    { value: "send_email", label: "Send Email", category: "Communication" },
    { value: "send_gmail_message", label: "Send Gmail Message", category: "Communication" },
    { value: "delete_file", label: "Delete File", category: "Filesystem" },
    { value: "write_file", label: "Write File", category: "Filesystem" },
    { value: "create_task", label: "Create Task", category: "Productivity" },
    { value: "update_task", label: "Update Task", category: "Productivity" },
    { value: "delete_task", label: "Delete Task", category: "Productivity" },
];

const HILRuleBuilder: FC<HILRuleBuilderProps> = ({ rules, criticalTools, onRulesChange }) => {
    const [editingRuleId, setEditingRuleId] = useState<string | null>(null);
    const [showAddForm, setShowAddForm] = useState(false);
    const [formData, setFormData] = useState<Partial<HILCustomRule>>({
        tool_name: "",
        field: "",
        condition: "<",
        value: "",
        action: "auto_approve",
    });

    const handleAddRule = () => {
        if (!formData.tool_name || !formData.field || formData.value === undefined || formData.value === "") {
            alert("Please fill in all required fields");
            return;
        }

        const newRule: HILCustomRule = {
            id: `rule_${Date.now()}`,
            tool_name: formData.tool_name,
            field: formData.field,
            condition: formData.condition || "<",
            value: formData.value,
            action: formData.action || "auto_approve",
        };

        onRulesChange([...rules, newRule]);
        setFormData({
            tool_name: "",
            field: "",
            condition: "<",
            value: "",
            action: "auto_approve",
        });
        setShowAddForm(false);
    };

    const handleEditRule = (ruleId: string) => {
        const rule = rules.find(r => r.id === ruleId);
        if (rule) {
            setFormData(rule);
            setEditingRuleId(ruleId);
            setShowAddForm(true);
        }
    };

    const handleUpdateRule = () => {
        if (!formData.tool_name || !formData.field || formData.value === undefined || formData.value === "") {
            alert("Please fill in all required fields");
            return;
        }

        const updatedRules = rules.map(rule =>
            rule.id === editingRuleId
                ? {
                      ...rule,
                      tool_name: formData.tool_name!,
                      field: formData.field!,
                      condition: formData.condition!,
                      value: formData.value!,
                      action: formData.action!,
                  }
                : rule
        );

        onRulesChange(updatedRules);
        setFormData({
            tool_name: "",
            field: "",
            condition: "<",
            value: "",
            action: "auto_approve",
        });
        setEditingRuleId(null);
        setShowAddForm(false);
    };

    const handleDeleteRule = (ruleId: string) => {
        if (confirm("Are you sure you want to delete this rule?")) {
            onRulesChange(rules.filter(r => r.id !== ruleId));
        }
    };

    const handleCancel = () => {
        setFormData({
            tool_name: "",
            field: "",
            condition: "<",
            value: "",
            action: "auto_approve",
        });
        setEditingRuleId(null);
        setShowAddForm(false);
    };

    const isNumericCondition = (condition: string) => {
        return condition === "<" || condition === ">" || condition === "==" || condition === "!=";
    };

    const getValueType = () => {
        if (formData.condition && isNumericCondition(formData.condition)) {
            return "number";
        }
        return "text";
    };

    return (
        <div className="space-y-4">
            <div className="flex items-center justify-between">
                <div>
                    <h3 className="text-sm font-medium text-gray-900">Custom Approval Rules</h3>
                    <p className="text-xs text-gray-600 mt-1">
                        Define fine-grained rules for automatic approval or requiring human approval
                    </p>
                </div>
                {!showAddForm && (
                    <button
                        type="button"
                        onClick={() => setShowAddForm(true)}
                        className="flex items-center gap-2 px-3 py-1.5 text-sm font-medium text-white bg-amber-600 rounded-lg hover:bg-amber-700 transition-colors"
                    >
                        <Plus size={16} />
                        Add Rule
                    </button>
                )}
            </div>

            {/* Add/Edit Form */}
            {showAddForm && (
                <div className="p-4 bg-blue-50 rounded-xl border border-blue-200">
                    <div className="flex items-center justify-between mb-4">
                        <h4 className="text-sm font-medium text-gray-900">
                            {editingRuleId ? "Edit Rule" : "Add New Rule"}
                        </h4>
                        <button
                            type="button"
                            onClick={handleCancel}
                            className="text-gray-400 hover:text-gray-600"
                        >
                            <X size={18} />
                        </button>
                    </div>

                    <div className="space-y-3">
                        {/* Tool Selection */}
                        <div>
                            <label className="block text-xs font-medium text-gray-700 mb-1">
                                Tool <span className="text-red-500">*</span>
                            </label>
                            <select
                                value={formData.tool_name || ""}
                                onChange={(e) => setFormData({ ...formData, tool_name: e.target.value })}
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                            >
                                <option value="">Select a tool</option>
                                {TOOL_OPTIONS.filter(tool => criticalTools.includes(tool.value)).map((tool) => (
                                    <option key={tool.value} value={tool.value}>
                                        {tool.label} ({tool.category})
                                    </option>
                                ))}
                            </select>
                            {criticalTools.length === 0 && (
                                <p className="text-xs text-amber-600 mt-1">
                                    Select critical tools first to configure rules
                                </p>
                            )}
                        </div>

                        {/* Field Path */}
                        <div>
                            <label className="block text-xs font-medium text-gray-700 mb-1">
                                Field Path <span className="text-red-500">*</span>
                            </label>
                            <input
                                type="text"
                                value={formData.field || ""}
                                onChange={(e) => setFormData({ ...formData, field: e.target.value })}
                                placeholder="e.g., amount, query, transaction.amount"
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                            />
                            <p className="text-xs text-gray-500 mt-1">
                                Use dot notation for nested fields (e.g., transaction.amount)
                            </p>
                        </div>

                        {/* Condition */}
                        <div>
                            <label className="block text-xs font-medium text-gray-700 mb-1">
                                Condition <span className="text-red-500">*</span>
                            </label>
                            <select
                                value={formData.condition || "<"}
                                onChange={(e) =>
                                    setFormData({
                                        ...formData,
                                        condition: e.target.value as HILCustomRule["condition"],
                                    })
                                }
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                            >
                                {CONDITION_OPTIONS.map((cond) => (
                                    <option key={cond.value} value={cond.value}>
                                        {cond.label} - {cond.description}
                                    </option>
                                ))}
                            </select>
                        </div>

                        {/* Value */}
                        <div>
                            <label className="block text-xs font-medium text-gray-700 mb-1">
                                Value <span className="text-red-500">*</span>
                            </label>
                            <input
                                type={getValueType()}
                                value={formData.value || ""}
                                onChange={(e) => {
                                    const val = isNumericCondition(formData.condition || "<")
                                        ? parseFloat(e.target.value) || 0
                                        : e.target.value;
                                    setFormData({ ...formData, value: val });
                                }}
                                placeholder={
                                    formData.condition === "regex"
                                        ? "e.g., ^DELETE|DROP|TRUNCATE"
                                        : isNumericCondition(formData.condition || "<")
                                        ? "e.g., 10000"
                                        : "e.g., admin@example.com"
                                }
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                            />
                        </div>

                        {/* Action */}
                        <div>
                            <label className="block text-xs font-medium text-gray-700 mb-1">
                                Action <span className="text-red-500">*</span>
                            </label>
                            <select
                                value={formData.action || "auto_approve"}
                                onChange={(e) =>
                                    setFormData({
                                        ...formData,
                                        action: e.target.value as "auto_approve" | "require_approval",
                                    })
                                }
                                className="w-full px-3 py-2 text-sm border border-gray-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                            >
                                <option value="auto_approve">Auto-Approve (Execute without approval)</option>
                                <option value="require_approval">Require Approval (Always ask user)</option>
                            </select>
                        </div>

                        {/* Action Buttons */}
                        <div className="flex items-center gap-2 pt-2">
                            <button
                                type="button"
                                onClick={editingRuleId ? handleUpdateRule : handleAddRule}
                                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-amber-600 rounded-lg hover:bg-amber-700 transition-colors"
                            >
                                <Check size={16} />
                                {editingRuleId ? "Update Rule" : "Add Rule"}
                            </button>
                            <button
                                type="button"
                                onClick={handleCancel}
                                className="px-4 py-2 text-sm font-medium text-gray-700 bg-gray-100 rounded-lg hover:bg-gray-200 transition-colors"
                            >
                                Cancel
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Rules List */}
            {rules.length > 0 && (
                <div className="space-y-2">
                    {rules.map((rule) => {
                        const toolLabel = TOOL_OPTIONS.find(t => t.value === rule.tool_name)?.label || rule.tool_name;
                        return (
                            <div
                                key={rule.id}
                                className="p-3 bg-white rounded-lg border border-gray-200 flex items-start justify-between"
                            >
                                <div className="flex-1">
                                    <div className="flex items-center gap-2 mb-1">
                                        <span className="text-sm font-medium text-gray-900">{toolLabel}</span>
                                        <span
                                            className={`px-2 py-0.5 text-xs font-medium rounded ${
                                                rule.action === "auto_approve"
                                                    ? "bg-green-100 text-green-800"
                                                    : "bg-amber-100 text-amber-800"
                                            }`}
                                        >
                                            {rule.action === "auto_approve" ? "Auto-Approve" : "Require Approval"}
                                        </span>
                                    </div>
                                    <p className="text-xs text-gray-600">
                                        If <code className="px-1 py-0.5 bg-gray-100 rounded">{rule.field}</code>{" "}
                                        {rule.condition} <code className="px-1 py-0.5 bg-gray-100 rounded">{rule.value}</code>
                                    </p>
                                </div>
                                <div className="flex items-center gap-2 ml-4">
                                    <button
                                        type="button"
                                        onClick={() => handleEditRule(rule.id)}
                                        className="p-1.5 text-gray-400 hover:text-blue-600 transition-colors"
                                        title="Edit rule"
                                    >
                                        <Edit2 size={16} />
                                    </button>
                                    <button
                                        type="button"
                                        onClick={() => handleDeleteRule(rule.id)}
                                        className="p-1.5 text-gray-400 hover:text-red-600 transition-colors"
                                        title="Delete rule"
                                    >
                                        <Trash2 size={16} />
                                    </button>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}

            {rules.length === 0 && !showAddForm && (
                <div className="p-4 bg-gray-50 rounded-lg border border-gray-200 text-center">
                    <p className="text-sm text-gray-600">No custom rules configured</p>
                    <p className="text-xs text-gray-500 mt-1">
                        Add rules to automatically approve or require approval based on tool arguments
                    </p>
                </div>
            )}
        </div>
    );
};

export default HILRuleBuilder;

