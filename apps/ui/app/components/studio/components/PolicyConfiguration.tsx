import { FC } from "react";
import { Shield, AlertTriangle, FileText, Lock, CheckCircle2, XCircle } from "lucide-react";

export interface PolicyConfig {
    enableCompliance: boolean;
    strictMode: boolean;
    logViolations: boolean;
    enableAuditLogging: boolean;
    prohibitedTerms: string[];
    customPolicies: Array<{
        name: string;
        description: string;
        enabled: boolean;
    }>;
    complianceLevel: "basic" | "standard" | "strict" | "custom";
}

interface PolicyConfigurationProps {
    policyConfig: PolicyConfig;
    onPolicyConfigChange: (config: PolicyConfig) => void;
}

const POLICY_TEMPLATES = {
    basic: {
        enableCompliance: true,
        strictMode: false,
        logViolations: true,
        enableAuditLogging: false,
        complianceLevel: "basic" as const,
    },
    standard: {
        enableCompliance: true,
        strictMode: true,
        logViolations: true,
        enableAuditLogging: true,
        complianceLevel: "standard" as const,
    },
    strict: {
        enableCompliance: true,
        strictMode: true,
        logViolations: true,
        enableAuditLogging: true,
        complianceLevel: "strict" as const,
    },
    custom: {
        enableCompliance: true,  // Keep compliance enabled for custom mode
        strictMode: false,
        logViolations: true,
        enableAuditLogging: false,
        complianceLevel: "custom" as const,
    },
};

const PolicyConfiguration: FC<PolicyConfigurationProps> = ({
    policyConfig,
    onPolicyConfigChange,
}) => {
    // Ensure all required fields have default values
    const safePolicyConfig: PolicyConfig = {
        enableCompliance: policyConfig?.enableCompliance ?? false,
        strictMode: policyConfig?.strictMode ?? false,
        logViolations: policyConfig?.logViolations ?? true,
        enableAuditLogging: policyConfig?.enableAuditLogging ?? false,
        prohibitedTerms: policyConfig?.prohibitedTerms ?? [],
        customPolicies: policyConfig?.customPolicies ?? [],
        complianceLevel: policyConfig?.complianceLevel ?? "basic",
    };

    const updateConfig = (updates: Partial<PolicyConfig>) => {
        onPolicyConfigChange({ ...safePolicyConfig, ...updates });
    };

    const applyTemplate = (template: keyof typeof POLICY_TEMPLATES) => {
        const templateConfig = POLICY_TEMPLATES[template];
        updateConfig({
            ...templateConfig,
            prohibitedTerms: safePolicyConfig.prohibitedTerms,
            customPolicies: safePolicyConfig.customPolicies,
        });
    };

    return (
        <div className="space-y-6">
            {/* Header */}
            <div>
                <div className="flex items-center gap-2 mb-2">
                    <Shield size={18} className="text-indigo-600" />
                    <h3 className="text-base font-semibold text-gray-900">Policy & Compliance</h3>
                </div>
                <p className="text-xs text-gray-600">
                    Configure regulatory compliance, safety policies, and audit logging for this agent
                </p>
            </div>

            {/* Compliance Level Template Selector */}
            <div className={`transition-all duration-300 ${!safePolicyConfig.enableCompliance ? "opacity-50 pointer-events-none" : ""}`}>
                <label className={`block text-sm font-medium mb-3 transition-colors ${
                    !safePolicyConfig.enableCompliance ? "text-gray-400" : "text-gray-700"
                }`}>
                    Compliance Level
                </label>
                <div className="grid grid-cols-2 gap-2">
                    {(["basic", "standard", "strict", "custom"] as const).map((level) => (
                        <button
                            key={level}
                            type="button"
                            onClick={() => applyTemplate(level)}
                            disabled={!safePolicyConfig.enableCompliance}
                            className={`px-3 py-2.5 text-sm font-medium rounded-lg border-2 transition-all ${
                                !safePolicyConfig.enableCompliance
                                    ? "border-gray-200 bg-gray-100 text-gray-400 cursor-not-allowed"
                                    : safePolicyConfig.complianceLevel === level
                                    ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                                    : "border-gray-200 bg-white text-gray-700 hover:border-gray-300 hover:bg-gray-50"
                            }`}
                        >
                            <div className="flex items-center justify-between">
                                <span className="capitalize">{level}</span>
                                {safePolicyConfig.complianceLevel === level && safePolicyConfig.enableCompliance && (
                                    <CheckCircle2 size={14} className="text-indigo-600" />
                                )}
                            </div>
                        </button>
                    ))}
                </div>
                <div className={`mt-2 text-xs space-y-1 transition-colors ${
                    !safePolicyConfig.enableCompliance ? "text-gray-400" : "text-gray-500"
                }`}>
                    <div><strong>Basic:</strong> Compliance enabled, warnings only</div>
                    <div><strong>Standard:</strong> Strict mode, full audit logging</div>
                    <div><strong>Strict:</strong> Maximum compliance enforcement</div>
                    <div><strong>Custom:</strong> Compliance enabled, configure individual settings</div>
                </div>
            </div>

            {/* Enable Compliance Toggle */}
            <div className="flex items-center justify-between p-4 bg-gradient-to-r from-indigo-50 to-purple-50 rounded-xl border border-indigo-100">
                <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                        <Shield size={16} className="text-indigo-600" />
                        <label className="text-sm font-medium text-gray-900 cursor-pointer">
                            Enable Compliance Checking
                        </label>
                    </div>
                    <p className="text-xs text-gray-600">
                        Validate agent responses for regulatory compliance violations
                    </p>
                </div>
                <button
                    type="button"
                    onClick={() => updateConfig({ enableCompliance: !safePolicyConfig.enableCompliance })}
                    className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 ${
                        safePolicyConfig.enableCompliance ? "bg-indigo-600" : "bg-gray-300"
                    }`}
                    role="switch"
                    aria-checked={safePolicyConfig.enableCompliance}
                >
                    <span
                        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                            safePolicyConfig.enableCompliance ? "translate-x-6" : "translate-x-1"
                        }`}
                    />
                </button>
            </div>

            {/* Compliance Options (always shown, but disabled when compliance is off) */}
            <div className={`space-y-4 p-4 rounded-xl border transition-all duration-300 ${
                !safePolicyConfig.enableCompliance
                    ? "bg-gray-50 border-gray-200 opacity-50 pointer-events-none"
                    : "bg-gray-50 border-gray-200"
            }`}>
                    {/* Strict Mode */}
                    <div className="flex items-center justify-between">
                        <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                                <AlertTriangle size={14} className="text-amber-600" />
                                <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                    Strict Mode
                                </label>
                            </div>
                            <p className="text-xs text-gray-600">
                                Automatically modify responses that violate compliance
                            </p>
                        </div>
                        <button
                            type="button"
                            onClick={() => updateConfig({ strictMode: !policyConfig.strictMode })}
                            className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 ${
                                policyConfig.strictMode ? "bg-indigo-600" : "bg-gray-300"
                            }`}
                            role="switch"
                            aria-checked={policyConfig.strictMode}
                        >
                            <span
                                className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${
                                    policyConfig.strictMode ? "translate-x-5" : "translate-x-0.5"
                                }`}
                            />
                        </button>
                    </div>

                    {/* Log Violations */}
                    <div className="flex items-center justify-between">
                        <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                                <FileText size={14} className="text-blue-600" />
                                <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                    Log Violations
                                </label>
                            </div>
                            <p className="text-xs text-gray-600">
                                Record all compliance violations for review
                            </p>
                        </div>
                        <button
                            type="button"
                            onClick={() => updateConfig({ logViolations: !safePolicyConfig.logViolations })}
                            className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 ${
                                safePolicyConfig.logViolations ? "bg-indigo-600" : "bg-gray-300"
                            }`}
                            role="switch"
                            aria-checked={safePolicyConfig.logViolations}
                        >
                            <span
                                className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${
                                    safePolicyConfig.logViolations ? "translate-x-5" : "translate-x-0.5"
                                }`}
                            />
                        </button>
                    </div>

                    {/* Audit Logging */}
                    <div className="flex items-center justify-between">
                        <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                                <Lock size={14} className="text-purple-600" />
                                <label className="text-sm font-medium text-gray-900 cursor-pointer">
                                    Audit Logging
                                </label>
                            </div>
                            <p className="text-xs text-gray-600">
                                Maintain detailed audit trail of all compliance decisions
                            </p>
                        </div>
                        <button
                            type="button"
                            onClick={() => updateConfig({ enableAuditLogging: !policyConfig.enableAuditLogging })}
                            className={`relative inline-flex h-5 w-9 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:ring-offset-1 ${
                                policyConfig.enableAuditLogging ? "bg-indigo-600" : "bg-gray-300"
                            }`}
                            role="switch"
                            aria-checked={policyConfig.enableAuditLogging}
                        >
                            <span
                                className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white transition-transform ${
                                    policyConfig.enableAuditLogging ? "translate-x-5" : "translate-x-0.5"
                                }`}
                            />
                        </button>
                    </div>
                </div>

            {/* Prohibited Terms Info */}
            <div className={`p-3 rounded-lg border transition-all duration-300 ${
                !safePolicyConfig.enableCompliance
                    ? "bg-gray-100 border-gray-200 opacity-50"
                    : "bg-amber-50 border-amber-200"
            }`}>
                <div className="flex items-start gap-2">
                    <AlertTriangle size={16} className={`shrink-0 mt-0.5 transition-colors ${
                        !safePolicyConfig.enableCompliance ? "text-gray-400" : "text-amber-600"
                    }`} />
                    <div className="flex-1">
                        <p className={`text-xs font-medium mb-1 transition-colors ${
                            !safePolicyConfig.enableCompliance ? "text-gray-500" : "text-amber-900"
                        }`}>
                            Prohibited Terms Detection
                        </p>
                        <p className={`text-xs transition-colors ${
                            !safePolicyConfig.enableCompliance ? "text-gray-400" : "text-amber-700"
                        }`}>
                            The agent will automatically detect and flag prohibited terms such as:
                            guarantees, risk-free claims, and fair lending violations.
                        </p>
                    </div>
                </div>
            </div>

            {/* Custom Policies Section */}
            <div className={`transition-all duration-300 ${!safePolicyConfig.enableCompliance ? "opacity-50 pointer-events-none" : ""}`}>
                <div className="flex items-center justify-between mb-3">
                    <label className={`text-sm font-medium transition-colors ${
                        !safePolicyConfig.enableCompliance ? "text-gray-400" : "text-gray-700"
                    }`}>
                        Custom Policies
                    </label>
                    <button
                        type="button"
                        onClick={() => {
                            const currentPolicies = safePolicyConfig.customPolicies || [];
                            const newPolicy = {
                                name: `Policy ${currentPolicies.length + 1}`,
                                description: "",
                                enabled: true,
                            };
                            updateConfig({
                                customPolicies: [...currentPolicies, newPolicy],
                            });
                        }}
                        disabled={!safePolicyConfig.enableCompliance}
                        className={`text-xs font-medium transition-colors ${
                            !safePolicyConfig.enableCompliance
                                ? "text-gray-400 cursor-not-allowed"
                                : "text-indigo-600 hover:text-indigo-700"
                        }`}
                    >
                        + Add Policy
                    </button>
                </div>
                {(!safePolicyConfig.customPolicies || safePolicyConfig.customPolicies.length === 0) ? (
                    <div className={`p-4 border rounded-lg text-center transition-colors ${
                        !safePolicyConfig.enableCompliance
                            ? "bg-gray-100 border-gray-200"
                            : "bg-gray-50 border-gray-200"
                    }`}>
                        <p className={`text-xs transition-colors ${
                            !safePolicyConfig.enableCompliance ? "text-gray-400" : "text-gray-500"
                        }`}>
                            No custom policies defined. Add policies to enforce specific rules.
                        </p>
                    </div>
                ) : (
                    <div className="space-y-2">
                        {(safePolicyConfig.customPolicies || []).map((policy, index) => (
                            <div key={index} className={`p-3 border rounded-lg transition-colors ${
                                !safePolicyConfig.enableCompliance
                                    ? "bg-gray-100 border-gray-200"
                                    : "bg-gray-50 border-gray-200"
                            }`}>
                                <div className="flex items-start justify-between gap-2 mb-2">
                                    <div className="flex-1">
                                        <input
                                            type="text"
                                            value={policy.name}
                                            onChange={(e) => {
                                                const currentPolicies = safePolicyConfig.customPolicies || [];
                                                const updated = [...currentPolicies];
                                                updated[index].name = e.target.value;
                                                updateConfig({ customPolicies: updated });
                                            }}
                                            disabled={!safePolicyConfig.enableCompliance}
                                            placeholder="Policy name"
                                            className={`w-full px-2 py-1 text-sm border rounded focus:outline-none focus:ring-1 focus:ring-indigo-500 focus:border-transparent mb-1 transition-colors ${
                                                !safePolicyConfig.enableCompliance
                                                    ? "bg-gray-100 border-gray-200 text-gray-400 cursor-not-allowed"
                                                    : "border-gray-200"
                                            }`}
                                        />
                                        <textarea
                                            value={policy.description}
                                            onChange={(e) => {
                                                const currentPolicies = safePolicyConfig.customPolicies || [];
                                                const updated = [...currentPolicies];
                                                updated[index].description = e.target.value;
                                                updateConfig({ customPolicies: updated });
                                            }}
                                            disabled={!safePolicyConfig.enableCompliance}
                                            placeholder="Policy description..."
                                            rows={2}
                                            className={`w-full px-2 py-1 text-xs border rounded focus:outline-none focus:ring-1 focus:ring-indigo-500 focus:border-transparent resize-none transition-colors ${
                                                !safePolicyConfig.enableCompliance
                                                    ? "bg-gray-100 border-gray-200 text-gray-400 cursor-not-allowed"
                                                    : "border-gray-200"
                                            }`}
                                        />
                                    </div>
                                    <div className="flex items-center gap-2 shrink-0">
                                        <button
                                            type="button"
                                            onClick={() => {
                                                const updated = [...safePolicyConfig.customPolicies];
                                                updated[index].enabled = !updated[index].enabled;
                                                updateConfig({ customPolicies: updated });
                                            }}
                                            disabled={!safePolicyConfig.enableCompliance}
                                            className={`p-1.5 rounded transition-colors ${
                                                !safePolicyConfig.enableCompliance
                                                    ? "bg-gray-200 text-gray-400 cursor-not-allowed"
                                                    : policy.enabled
                                                    ? "bg-green-100 text-green-600 hover:bg-green-200"
                                                    : "bg-gray-200 text-gray-400 hover:bg-gray-300"
                                            }`}
                                            title={policy.enabled ? "Disable policy" : "Enable policy"}
                                        >
                                            {policy.enabled ? (
                                                <CheckCircle2 size={14} />
                                            ) : (
                                                <XCircle size={14} />
                                            )}
                                        </button>
                                        <button
                                            type="button"
                                            onClick={() => {
                                                const currentPolicies = safePolicyConfig.customPolicies || [];
                                                const updated = currentPolicies.filter((_, i) => i !== index);
                                                updateConfig({ customPolicies: updated });
                                            }}
                                            disabled={!safePolicyConfig.enableCompliance}
                                            className={`p-1.5 rounded transition-colors ${
                                                !safePolicyConfig.enableCompliance
                                                    ? "bg-gray-200 text-gray-400 cursor-not-allowed"
                                                    : "bg-red-100 text-red-600 hover:bg-red-200"
                                            }`}
                                            title="Remove policy"
                                        >
                                            <XCircle size={14} />
                                        </button>
                                    </div>
                                </div>
                            </div>
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
};

export default PolicyConfiguration;

