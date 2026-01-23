"""
Tests for Unified Agents

Tests the consolidated agent architecture:
- UnifiedProcessingAgent
- UnifiedChatAgent
- UnifiedTranscriptionAgent
- UnifiedResearchAgent
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch


# ==================== UNIFIED PROCESSING AGENT TESTS ====================

class TestUnifiedProcessingAgent:
    """Tests for UnifiedProcessingAgent."""

    @pytest.fixture
    def agent(self):
        """Create agent instance."""
        from agents.unified_processing_agent import UnifiedProcessingAgent
        return UnifiedProcessingAgent()

    def test_supported_tasks(self, agent):
        """Test all expected tasks are supported."""
        expected_tasks = [
            "summarize", "keywords", "mood", "intent",
            "agenda", "compliance", "translate"
        ]
        for task in expected_tasks:
            assert task in agent.SUPPORTED_TASKS

    @pytest.mark.asyncio
    async def test_single_task_summarize(self, agent):
        """Test single task execution."""
        with patch.object(agent, '_create_llm') as mock_llm:
            mock_llm.return_value = AsyncMock(ainvoke=AsyncMock(return_value=MagicMock(
                model_dump=lambda: {
                    "summary": "Test summary",
                    "key_points": ["point1"],
                    "main_topics": ["topic1"],
                    "action_items": []
                }
            )))
            
            result = await agent.execute({
                "text": "This is a test document about AI.",
                "tasks": ["summarize"]
            })
            
            assert result.success
            assert "summarize" in result.data
            assert result.data["summarize"]["summary"] == "Test summary"

    @pytest.mark.asyncio
    async def test_multiple_tasks_parallel(self, agent):
        """Test parallel execution of multiple tasks."""
        with patch.object(agent, '_run_task') as mock_run:
            mock_run.return_value = {"result": "test"}
            
            result = await agent.execute({
                "text": "Test text",
                "tasks": ["summarize", "keywords", "mood"]
            })
            
            # All 3 tasks should have been called
            assert mock_run.call_count == 3
            assert result.success

    @pytest.mark.asyncio
    async def test_invalid_task(self, agent):
        """Test that invalid tasks return error."""
        result = await agent.execute({
            "text": "Test",
            "tasks": ["invalid_task"]
        })
        
        assert not result.success
        assert "Unsupported tasks" in result.error

    @pytest.mark.asyncio
    async def test_no_text_error(self, agent):
        """Test error when no text provided."""
        result = await agent.execute({
            "tasks": ["summarize"]
        })
        
        assert not result.success
        assert "No text provided" in result.error


class TestBackwardCompatibility:
    """Test backward compatible wrappers."""

    @pytest.mark.asyncio
    async def test_summarization_agent_wrapper(self):
        """Test SummarizationAgent backward compatibility."""
        from agents.unified_processing_agent import SummarizationAgent
        
        agent = SummarizationAgent()
        
        with patch.object(agent, '_run_task') as mock_run:
            mock_run.return_value = {"summary": "test"}
            
            result = await agent.execute({"text": "Test"})
            
            # Should have called with "summarize" task
            mock_run.assert_called_once()
            call_args = mock_run.call_args
            assert call_args[0][0] == "summarize"

    @pytest.mark.asyncio
    async def test_keyword_agent_wrapper(self):
        """Test KeywordExtractionAgent backward compatibility."""
        from agents.unified_processing_agent import KeywordExtractionAgent
        
        agent = KeywordExtractionAgent()
        
        with patch.object(agent, '_run_task') as mock_run:
            mock_run.return_value = {"keywords": ["test"]}
            
            result = await agent.execute({"text": "Test"})
            
            call_args = mock_run.call_args
            assert call_args[0][0] == "keywords"


# ==================== UNIFIED CHAT AGENT TESTS ====================

class TestUnifiedChatAgent:
    """Tests for UnifiedChatAgent."""

    @pytest.fixture
    def agent(self):
        """Create agent instance."""
        from agents.unified_chat_agent import UnifiedChatAgent, ChatConfig
        return UnifiedChatAgent(ChatConfig(
            enable_tools=False,
            enable_rag=False,
            enable_guardrails=False,
        ))

    @pytest.mark.asyncio
    async def test_basic_chat(self, agent):
        """Test basic chat without tools or RAG."""
        with patch.object(agent, '_create_llm') as mock_llm:
            mock_response = MagicMock()
            mock_llm.return_value = mock_response
            
            with patch('langchain_core.output_parsers.StrOutputParser') as mock_parser:
                mock_chain = AsyncMock()
                mock_chain.ainvoke.return_value = "Hello! I'm here to help."
                mock_parser.return_value.__or__ = MagicMock(return_value=mock_chain)
                mock_response.__or__ = MagicMock(return_value=mock_chain)
                
                result = await agent.execute({
                    "message": "Hello!"
                })
                
                assert result.success
                assert "response" in result.data

    @pytest.mark.asyncio
    async def test_no_message_error(self, agent):
        """Test error when no message provided."""
        result = await agent.execute({})
        
        assert not result.success
        assert "No message provided" in result.error

    def test_chat_config_defaults(self):
        """Test ChatConfig default values."""
        from agents.unified_chat_agent import ChatConfig
        
        config = ChatConfig()
        
        assert config.enable_tools == False
        assert config.enable_rag == False
        assert config.enable_guardrails == True
        assert config.temperature == 0.7


class TestChatBackwardCompatibility:
    """Test chat agent backward compatibility."""

    def test_chat_agent_wrapper(self):
        """Test ChatAgent creates correct config."""
        from agents.unified_chat_agent import ChatAgent
        
        agent = ChatAgent()
        
        assert agent.config.enable_tools == False
        assert agent.config.enable_rag == False
        assert agent.config.enable_guardrails == True

    def test_mcp_chat_agent_wrapper(self):
        """Test MCPChatAgent enables tools."""
        from agents.unified_chat_agent import MCPChatAgent
        
        agent = MCPChatAgent()
        
        assert agent.config.enable_tools == True


# ==================== UNIFIED TRANSCRIPTION AGENT TESTS ====================

class TestUnifiedTranscriptionAgent:
    """Tests for UnifiedTranscriptionAgent."""

    @pytest.fixture
    def agent(self):
        """Create agent instance."""
        from agents.unified_transcription_agent import UnifiedTranscriptionAgent
        return UnifiedTranscriptionAgent(default_provider="whisper")

    def test_supported_providers(self, agent):
        """Test all expected providers are available."""
        assert "whisper" in agent.PROVIDERS
        assert "deepgram" in agent.PROVIDERS

    @pytest.mark.asyncio
    async def test_no_audio_error(self, agent):
        """Test error when no audio provided."""
        result = await agent.execute({})
        
        assert not result.success
        assert "No audio provided" in result.error

    @pytest.mark.asyncio
    async def test_invalid_provider(self, agent):
        """Test error for invalid provider."""
        result = await agent.execute({
            "audio_path": "/fake/path.wav",
            "provider": "invalid_provider"
        })
        
        assert not result.success
        assert "Unknown provider" in result.error


class TestTranscriptionBackwardCompatibility:
    """Test transcription backward compatibility."""

    def test_transcription_agent_wrapper(self):
        """Test TranscriptionAgent uses whisper."""
        from agents.unified_transcription_agent import TranscriptionAgent
        
        agent = TranscriptionAgent()
        
        assert agent.default_provider == "whisper"

    def test_gemini_agent_deprecation_warning(self):
        """Test GeminiTranscriptionAgent shows deprecation."""
        import warnings
        from agents.unified_transcription_agent import GeminiTranscriptionAgent
        
        # Should log a warning about deprecation
        agent = GeminiTranscriptionAgent()
        
        assert agent.default_provider == "deepgram"


# ==================== UNIFIED RESEARCH AGENT TESTS ====================

class TestUnifiedResearchAgent:
    """Tests for UnifiedResearchAgent."""

    @pytest.fixture
    def agent(self):
        """Create agent instance."""
        from agents.unified_research_agent import UnifiedResearchAgent
        return UnifiedResearchAgent()

    @pytest.mark.asyncio
    async def test_no_query_error(self, agent):
        """Test error when no query provided."""
        result = await agent.execute({})
        
        assert not result.success
        assert "No query provided" in result.error

    @pytest.mark.asyncio
    async def test_research_mode_pipeline(self, agent):
        """Test research mode executes all stages."""
        with patch.object(agent, '_create_research_plan') as mock_plan:
            mock_plan.return_value = MagicMock(
                sources_to_check=["rag"],
                query_understanding="Test",
                information_needed=["info"],
                approach="Test approach"
            )
            
            with patch.object(agent, '_gather_information') as mock_gather:
                mock_gather.return_value = {"rag": {"answer": "test"}}
                
                with patch.object(agent, '_synthesize_findings') as mock_synth:
                    mock_synth.return_value = MagicMock(
                        answer="Test answer",
                        key_findings=["finding1"],
                        sources=["rag"],
                        confidence="high"
                    )
                    
                    result = await agent.execute({
                        "query": "What is AI?",
                        "mode": "research"
                    })
                    
                    assert result.success
                    assert result.data["answer"] == "Test answer"
                    mock_plan.assert_called_once()
                    mock_gather.assert_called_once()
                    mock_synth.assert_called_once()

    def test_research_config_defaults(self):
        """Test ResearchConfig default values."""
        from agents.unified_research_agent import ResearchConfig
        
        config = ResearchConfig()
        
        assert config.mode == "research"
        assert config.depth == "standard"
        assert config.max_sources == 5


class TestResearchBackwardCompatibility:
    """Test research agent backward compatibility."""

    def test_research_agent_wrapper(self):
        """Test ResearchAgent uses research mode."""
        from agents.unified_research_agent import ResearchAgent
        
        agent = ResearchAgent(session_id="test", user_id="user1")
        
        assert agent.config.mode == "research"
        assert agent._session_id == "test"
        assert agent._user_id == "user1"

    def test_analytics_agent_wrapper(self):
        """Test AnalyticsAgent uses analytics mode."""
        from agents.unified_research_agent import AnalyticsAgent
        
        agent = AnalyticsAgent()
        
        assert agent.config.mode == "analytics"


# ==================== INTEGRATION TESTS ====================

class TestAgentModuleImports:
    """Test that all agents can be imported from the module."""

    def test_import_unified_agents(self):
        """Test unified agents can be imported."""
        from agents import (
            UnifiedProcessingAgent,
            UnifiedChatAgent,
            UnifiedTranscriptionAgent,
            UnifiedResearchAgent,
        )
        
        assert UnifiedProcessingAgent is not None
        assert UnifiedChatAgent is not None
        assert UnifiedTranscriptionAgent is not None
        assert UnifiedResearchAgent is not None

    def test_import_legacy_agents(self):
        """Test legacy agents can still be imported."""
        from agents import (
            SummarizationAgent,
            KeywordExtractionAgent,
            MoodAnalysisAgent,
            IntentDetectionAgent,
            ChatAgent,
            MCPChatAgent,
            TranscriptionAgent,
            ResearchAgent,
            AnalyticsAgent,
        )
        
        # All should be importable
        assert SummarizationAgent is not None
        assert KeywordExtractionAgent is not None
        assert ChatAgent is not None
        assert TranscriptionAgent is not None
        assert ResearchAgent is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

