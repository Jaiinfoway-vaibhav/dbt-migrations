"""
Example: Using Ollama as Base Model in Agents

This example shows how to use Ollama with BaseAgent and the unified agents.
"""

import os
from pathlib import Path
import sys

# Add paths for imports
project_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(project_root))
agent_framework_path = project_root / "packages" / "agent-framework" / "src"
if str(agent_framework_path) not in sys.path:
    sys.path.insert(0, str(agent_framework_path))

from base.agent import BaseAgent, AgentResult
from identity.card import Skill
from services.agents.src.llm_factory import create_llm_settings
from services.agents.src.config import LLMProvider, Settings


# ============================================================================
# Method 1: Using create_llm_settings() with DEFAULT_LLM_PROVIDER=ollama
# ============================================================================

def example_1_using_llm_factory():
    """Example: Use Ollama via llm_factory (recommended)."""
    print("=" * 60)
    print("Example 1: Using create_llm_settings() with Ollama")
    print("=" * 60)
    
    # Set Ollama as default provider (or set DEFAULT_LLM_PROVIDER=ollama in .env)
    # For this example, we'll create settings manually
    from services.agents.src.config import get_settings
    settings = get_settings()
    
    # Option A: Set via environment variable
    # export DEFAULT_LLM_PROVIDER=ollama
    # export OLLAMA_MODEL=llama3.1:8b
    # export OLLAMA_BASE_URL=http://localhost:11434
    
    # Option B: Create settings manually
    llm_settings = {
        "provider": "ollama",
        "model": os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
        "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    }
    
    class MyAgent(BaseAgent):
        async def execute(self, input_data, context=None):
            from langchain_core.messages import HumanMessage
            llm = self.llm
            response = await llm.ainvoke([HumanMessage(content=str(input_data))])
            return AgentResult(
                success=True,
                data=response.content,
                agent_id=self.identity.agent_id
            )
    
    agent = MyAgent(
        name="my-ollama-agent",
        agent_type="example",
        version="1.0.0",
        skills=[Skill(name="chat", confidence_score=0.9, description="Chat agent")],
        llm_settings=llm_settings
    )
    
    print(f"✅ Agent created with Ollama")
    print(f"   Model: {llm_settings['model']}")
    print(f"   Base URL: {llm_settings['base_url']}")
    print(f"   LLM instance: {type(agent.llm).__name__}")
    
    return agent


# ============================================================================
# Method 2: Using Unified Agents with Ollama
# ============================================================================

def example_2_using_unified_agents():
    """Example: Use Ollama with unified agents."""
    print("\n" + "=" * 60)
    print("Example 2: Using Unified Agents with Ollama")
    print("=" * 60)
    
    # The unified agents automatically use create_llm_settings()
    # So if DEFAULT_LLM_PROVIDER=ollama, they'll use Ollama
    
    try:
        from services.agents.src.agents.unified_chat_agent import UnifiedChatAgent, ChatConfig
        
        # Create agent with Ollama settings
        llm_settings = {
            "provider": "ollama",
            "model": os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
            "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        }
        
        # Note: UnifiedChatAgent uses create_llm_settings() internally
        # To use Ollama, either:
        # 1. Set DEFAULT_LLM_PROVIDER=ollama in .env
        # 2. Or pass llm_settings directly (if the agent supports it)
        
        config = ChatConfig(
            enable_tools=False,
            enable_rag=False,
            enable_guardrails=True
        )
        
        # UnifiedChatAgent will use create_llm_settings() which respects DEFAULT_LLM_PROVIDER
        agent = UnifiedChatAgent(config=config)
        
        print(f"✅ UnifiedChatAgent created")
        print(f"   Will use provider from DEFAULT_LLM_PROVIDER env var")
        print(f"   Set DEFAULT_LLM_PROVIDER=ollama to use Ollama")
        
    except ImportError as e:
        print(f"⚠️  Could not import UnifiedChatAgent: {e}")


# ============================================================================
# Method 3: Direct ChatOllama Instance
# ============================================================================

def example_3_direct_ollama_instance():
    """Example: Pass ChatOllama instance directly to BaseAgent."""
    print("\n" + "=" * 60)
    print("Example 3: Passing ChatOllama Instance Directly")
    print("=" * 60)
    
    try:
        from langchain_ollama import ChatOllama
        
        # Create ChatOllama instance
        llm = ChatOllama(
            model=os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            temperature=0.7
        )
        
        class MyAgent(BaseAgent):
            async def execute(self, input_data, context=None):
                from langchain_core.messages import HumanMessage
                response = await self.llm.ainvoke([HumanMessage(content=str(input_data))])
                return AgentResult(
                    success=True,
                    data=response.content,
                    agent_id=self.identity.agent_id
                )
        
        # Pass llm_instance directly (takes precedence over llm_settings)
        agent = MyAgent(
            name="direct-ollama-agent",
            agent_type="example",
            version="1.0.0",
            skills=[Skill(name="chat", confidence_score=0.9, description="Chat agent")],
            llm_instance=llm  # Pass instance directly
        )
        
        print(f"✅ Agent created with direct ChatOllama instance")
        print(f"   Model: {llm.model}")
        print(f"   Base URL: {llm.base_url}")
        
    except ImportError as e:
        print(f"⚠️  langchain-ollama not installed: {e}")


# ============================================================================
# Summary
# ============================================================================

def print_summary():
    """Print summary of how to use Ollama."""
    print("\n" + "=" * 60)
    print("Summary: How to Use Ollama as Base Model")
    print("=" * 60)
    print("""
✅ Ollama is ALREADY IMPLEMENTED in BaseAgent!

To use Ollama:

1. Set environment variables:
   export DEFAULT_LLM_PROVIDER=ollama
   export OLLAMA_MODEL=llama3.1:8b
   export OLLAMA_BASE_URL=http://localhost:11434

2. All agents using create_llm_settings() will automatically use Ollama:
   - UnifiedChatAgent
   - UnifiedProcessingAgent
   - UnifiedResearchAgent
   - Any agent that uses create_llm_settings()

3. Or pass llm_settings directly:
   llm_settings = {
       "provider": "ollama",
       "model": "llama3.1:8b",
       "base_url": "http://localhost:11434"
   }
   agent = MyAgent(..., llm_settings=llm_settings)

4. Or pass ChatOllama instance directly:
   from langchain_ollama import ChatOllama
   llm = ChatOllama(model="llama3.1:8b", base_url="http://localhost:11434")
   agent = MyAgent(..., llm_instance=llm)

✅ No code changes needed - just set DEFAULT_LLM_PROVIDER=ollama!
""")


if __name__ == "__main__":
    print_summary()
    
    # Run examples (commented out to avoid actual LLM calls)
    # Uncomment to test:
    # example_1_using_llm_factory()
    # example_2_using_unified_agents()
    # example_3_direct_ollama_instance()
