"""
Agents module - Unified Agent Architecture

This module exports all agents. The architecture has been consolidated from
14 specialized agents to 4 unified agents for simplicity and performance.

UNIFIED AGENTS (New - Use These):
- UnifiedProcessingAgent: All text processing (summarize, keywords, mood, etc.)
- UnifiedChatAgent: All conversational needs (chat, tools, RAG)
- UnifiedTranscriptionAgent: All transcription (whisper, deepgram)
- UnifiedResearchAgent: Research and analytics

LEGACY AGENTS (Backward Compatible - Deprecated):
The old agent names still work but are now thin wrappers around unified agents.
"""

# ==================== NEW UNIFIED AGENTS ====================

from .unified_processing_agent import UnifiedProcessingAgent
from .unified_chat_agent import UnifiedChatAgent, ChatConfig
from .unified_transcription_agent import UnifiedTranscriptionAgent
from .unified_research_agent import UnifiedResearchAgent, ResearchConfig

# ==================== LEGACY AGENTS (Backward Compatible) ====================
# These are now thin wrappers that delegate to unified agents.
# Import from unified modules for consistency.

# Text Processing (→ UnifiedProcessingAgent)
from .unified_processing_agent import (
    SummarizationAgent,
    KeywordExtractionAgent,
    MoodAnalysisAgent,
    IntentDetectionAgent,
    AgendaExtractionAgent,
    ComplianceAgent,
    TranslationAgent,
)

# Chat (→ UnifiedChatAgent)
from .unified_chat_agent import (
    ChatAgent,
    MCPChatAgent,
)

# IntelligenceQueryAgent is a specialized agent with different architecture
# Keep it separate for now (uses direct Anthropic client + asyncpg)
from .intelligence_query_agent import IntelligenceQueryAgent

# Transcription (→ UnifiedTranscriptionAgent)
from .unified_transcription_agent import (
    TranscriptionAgent,
    GeminiTranscriptionAgent,  # Deprecated: was actually Deepgram
)

# Research (→ UnifiedResearchAgent)
from .unified_research_agent import (
    ResearchAgent,
    AnalyticsAgent,
)

# ==================== EXPORTS ====================

__all__ = [
    # New unified agents (recommended)
    "UnifiedProcessingAgent",
    "UnifiedChatAgent",
    "ChatConfig",
    "UnifiedTranscriptionAgent",
    "UnifiedResearchAgent",
    "ResearchConfig",
    
    # Legacy agents (backward compatible)
    "TranscriptionAgent",
    "GeminiTranscriptionAgent",
    "TranslationAgent",
    "SummarizationAgent",
    "IntentDetectionAgent",
    "KeywordExtractionAgent",
    "ChatAgent",
    "MCPChatAgent",
    "IntelligenceQueryAgent",
    "MoodAnalysisAgent",
    "AgendaExtractionAgent",
    "ResearchAgent",
    "ComplianceAgent",
    "AnalyticsAgent",
]
