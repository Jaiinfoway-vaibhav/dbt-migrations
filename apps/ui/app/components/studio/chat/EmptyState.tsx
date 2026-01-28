import { FC } from "react";
import { Search, Sparkles, FileText, Database, MessageCircle, Mic, Upload, Zap, Brain, BookOpen, Lightbulb, ArrowRight } from "lucide-react";

interface EmptyStateProps {
    hasSources: boolean;
    isUploading: boolean;
    onQueryClick: (query: string) => void;
}

export const EmptyState: FC<EmptyStateProps> = ({
    hasSources,
    isUploading,
    onQueryClick,
}) => {
    if (isUploading) {
        return (
            <div className="h-full flex flex-col items-center justify-center p-4 md:p-8 text-center space-y-4 md:space-y-6">
                <div className="relative">
                    <div className="w-20 h-20 md:w-24 md:h-24 bg-gradient-to-br from-amber-400 to-orange-500 rounded-2xl flex items-center justify-center shadow-lg shadow-amber-500/30 animate-pulse">
                        <FileText className="w-10 h-10 md:w-12 md:h-12 text-white" />
                    </div>
                    <div className="absolute -top-1 -right-1 w-6 h-6 bg-green-500 rounded-full border-4 border-white animate-ping"></div>
                </div>
                <div className="space-y-2 px-4">
                    <h3 className="text-xl md:text-2xl font-bold text-gray-900">Processing your documents...</h3>
                    <p className="text-sm md:text-base text-gray-600 font-medium">Extracting and indexing content for smart search</p>
                    <div className="flex items-center justify-center gap-2 mt-4">
                        <div className="w-2 h-2 bg-amber-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
                        <div className="w-2 h-2 bg-amber-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
                        <div className="w-2 h-2 bg-amber-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
                    </div>
                </div>
            </div>
        );
    }

    if (!hasSources) {
        return (
            <div className="h-full flex flex-col items-center justify-center p-4 md:p-8 text-center overflow-y-auto">
                {/* Hero Section */}
                <div className="mb-8 md:mb-12">
                    <div className="relative mb-6">
                        <div className="w-20 h-20 md:w-24 md:h-24 bg-gradient-to-br from-purple-500 via-indigo-500 to-blue-500 rounded-3xl flex items-center justify-center shadow-2xl shadow-purple-500/30 mb-4 mx-auto">
                            <Sparkles className="w-10 h-10 md:w-12 md:h-12 text-white" />
                        </div>
                    </div>
                    <h2 className="text-2xl md:text-2xl font-bold text-gray-900 mb-3 bg-gradient-to-r from-purple-600 to-indigo-600 bg-clip-text text-transparent">
                        Welcome to Smart Chat
                    </h2>
                    <p className="text-base md:text-sm text-gray-600 max-w-lg mx-auto leading-relaxed">
                        Your intelligent assistant that can chat, search documents, and help you find answers instantly.
                    </p>
                </div>

                {/* Features Grid */}
                <div className="w-full max-w-2xl">
                    <h3 className="text-sm md:text-base font-semibold text-gray-700 mb-4">What you can do</h3>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-4">
                        {[
                            { icon: Brain, label: "Smart AI", color: "text-purple-600" },
                            { icon: Search, label: "Quick Search", color: "text-blue-600" },
                            { icon: BookOpen, label: "Knowledge Base", color: "text-indigo-600" },
                            { icon: Lightbulb, label: "Insights", color: "text-amber-600" },
                        ].map((feature, index) => {
                            const Icon = feature.icon;
                            return (
                                <div
                                    key={index}
                                    className="flex flex-col items-center p-3 md:p-4 bg-gradient-to-br from-gray-50 to-white rounded-xl border border-gray-200 hover:border-gray-300 transition-all"
                                >
                                    <Icon className={`w-6 h-6 md:w-7 md:h-7 ${feature.color} mb-2`} />
                                    <span className="text-xs md:text-sm font-medium text-gray-700 text-center">{feature.label}</span>
                                </div>
                            );
                        })}
                    </div>
                </div>

                {/* Suggested Starter Messages */}
                <div className="w-full max-w-2xl mt-8 md:mt-10">
                    <p className="text-xs md:text-sm text-gray-500 mb-4">Try asking:</p>
                    <div className="flex flex-wrap items-center justify-center gap-2">
                        {[
                            "What can you help me with?",
                            "How does this work?",
                            "Tell me about your features",
                        ].map((query, index) => (
                            <button
                                key={index}
                                onClick={() => onQueryClick(query)}
                                className="px-4 py-2 bg-white border border-gray-200 rounded-full text-sm text-gray-700 hover:border-purple-300 hover:bg-purple-50 hover:text-purple-700 transition-all duration-200 font-medium"
                            >
                                {query}
                            </button>
                        ))}
                    </div>
                </div>
            </div>
        );
    }

    // Enhanced suggested queries for when sources are available
    const suggestedQueries = [
        { 
            icon: Search, 
            text: "What are the main topics in my documents?", 
            description: "Explore key themes",
            color: "from-blue-500 to-blue-600"
        },
        { 
            icon: Database, 
            text: "Find specific information about...", 
            description: "Search your knowledge base",
            color: "from-indigo-500 to-indigo-600"
        },
        { 
            icon: FileText, 
            text: "Summarize the key points", 
            description: "Get quick overviews",
            color: "from-purple-500 to-purple-600"
        },
        { 
            icon: Sparkles, 
            text: "What insights can you provide?", 
            description: "Discover patterns",
            color: "from-pink-500 to-pink-600"
        },
        {
            icon: Brain,
            text: "Explain this concept in detail",
            description: "Deep understanding",
            color: "from-amber-500 to-amber-600"
        },
        {
            icon: Lightbulb,
            text: "Generate ideas based on my data",
            description: "Creative suggestions",
            color: "from-green-500 to-green-600"
        },
    ];

    return (
        <div className="h-full flex flex-col items-center justify-center p-4 md:p-8 text-center overflow-y-auto">
            {/* Hero Section */}
            <div className="mb-6 md:mb-8">
                <div className="relative mb-4">
                    <div className="w-16 h-16 md:w-20 md:h-20 bg-gradient-to-br from-purple-500 via-indigo-500 to-blue-500 rounded-2xl md:rounded-3xl flex items-center justify-center shadow-xl shadow-purple-500/30 mx-auto">
                        <Sparkles className="w-8 h-8 md:w-10 md:h-10 text-white" />
                    </div>
                    <div className="absolute -top-1 -right-1 w-5 h-5 bg-green-400 rounded-full border-2 border-white flex items-center justify-center">
                        <div className="w-2 h-2 bg-green-600 rounded-full animate-pulse"></div>
                    </div>
                </div>
                <h2 className="text-xl md:text-2xl font-bold text-gray-900 mb-2">
                    Smart Chat Ready
                </h2>
                <p className="text-sm md:text-base text-gray-600 max-w-md mx-auto mb-4">
                    Your knowledge base is ready! Ask anything and I&apos;ll automatically search your documents or chat directly.
                </p>
                
                {/* Feature Pills */}
                <div className="flex flex-wrap items-center justify-center gap-2 md:gap-3 mb-6">
                    {[
                        { icon: MessageCircle, label: "General Chat", color: "bg-blue-50 text-blue-700 border-blue-200" },
                        { icon: Database, label: "Knowledge Search", color: "bg-indigo-50 text-indigo-700 border-indigo-200" },
                        { icon: Sparkles, label: "Smart Hybrid", color: "bg-purple-50 text-purple-700 border-purple-200" },
                    ].map((feature, index) => {
                        const Icon = feature.icon;
                        return (
                            <div
                                key={index}
                                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full border ${feature.color} text-xs md:text-sm font-medium`}
                            >
                                <Icon className="w-3.5 h-3.5" />
                                <span>{feature.label}</span>
                            </div>
                        );
                    })}
                </div>
            </div>

            {/* Enhanced Suggested Queries */}
            <div className="w-full max-w-4xl">
                <h3 className="text-sm md:text-base font-semibold text-gray-700 mb-4 flex items-center justify-center gap-2">
                    <span>Suggested Questions</span>
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 md:gap-4">
                    {suggestedQueries.map((query, index) => {
                        const Icon = query.icon;
                        return (
                            <button
                                key={index}
                                onClick={() => onQueryClick(query.text)}
                                className="group relative p-4 md:p-5 bg-white hover:bg-gradient-to-br hover:from-gray-50 hover:to-white rounded-xl border-2 border-gray-200 hover:border-purple-300 transition-all duration-300 hover:shadow-lg hover:shadow-purple-500/10 text-left"
                            >
                                <div className={`w-11 h-11 md:w-12 md:h-12 bg-gradient-to-br ${query.color} rounded-xl flex items-center justify-center mb-3 group-hover:scale-110 transition-transform duration-300 shadow-md`}>
                                    <Icon className="w-5 h-5 md:w-6 md:h-6 text-white" />
                                </div>
                                <h4 className="text-sm md:text-base font-semibold text-gray-900 mb-1 line-clamp-2">
                                    {query.text}
                                </h4>
                                <p className="text-xs md:text-sm text-gray-500">
                                    {query.description}
                                </p>
                                <div className="absolute bottom-3 right-3 opacity-0 group-hover:opacity-100 transition-opacity">
                                    <ArrowRight className="w-4 h-4 text-purple-600" />
                                </div>
                            </button>
                        );
                    })}
                </div>
            </div>

            {/* Quick Tips */}
            <div className="mt-8 md:mt-10 w-full max-w-2xl">
                <div className="bg-gradient-to-r from-purple-50 to-indigo-50 rounded-xl p-4 md:p-5 border border-purple-100">
                    <div className="flex items-start gap-3">
                        <Lightbulb className="w-5 h-5 md:w-6 md:h-6 text-amber-500 shrink-0 mt-0.5" />
                        <div className="text-left">
                            <p className="text-xs md:text-sm font-medium text-gray-700 mb-1">Pro Tip</p>
                            <p className="text-xs md:text-sm text-gray-600">
                                Use voice input for hands-free queries, or upload files directly to expand your knowledge base. The AI automatically detects when to search your documents.
                            </p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};
