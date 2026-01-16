"""
Shared utilities for citation and justification generation.
"""

import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


def generate_citation_instructions(
    agent_config: dict,
    available_tools: Optional[List[Dict[str, Any]]] = None  # pylint: disable=unused-argument
) -> str:
    """
    Generate citation instructions tailored to the agent's tools and domain.
    
    Args:
        agent_config: Agent configuration with tools, sub_agents, domain info
        available_tools: Optional list of available tools for examples
    
    Returns:
        Tailored citation instruction string
    """
    # Extract agent info
    agent_tools = agent_config.get("tools", [])
    agent_sub_agents = agent_config.get("sub_agents", [])
    metadata = agent_config.get("metadata", {})
    if isinstance(metadata, str):
        import json
        try:
            metadata = json.loads(metadata)
        except (json.JSONDecodeError, ValueError):
            metadata = {}
    
    agent_domain = metadata.get("domain", "general")
    
    # Build tool-specific examples
    tool_examples = []
    if agent_tools:
        # Get first few tools for examples
        example_tools = agent_tools[:3]
        for tool in example_tools:
            tool_name = tool.get("name", "") if isinstance(tool, dict) else getattr(tool, "name", "")
            tool_desc = tool.get("description", "") if isinstance(tool, dict) else getattr(tool, "description", "")
            
            if tool_name:
                # Generate example based on tool type
                if "email" in tool_name.lower() or "mail" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to retrieve the user\'s email messages. This tool will access their email account and fetch recent messages that may contain relevant information for answering their question. The email data will help me provide accurate, up-to-date information from their personal communications."'
                elif "search" in tool_name.lower() or "knowledge" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to search the knowledge base for information related to the user\'s query. This tool will perform semantic search across stored documents and return relevant excerpts with source citations. The results will enable me to provide accurate, well-sourced answers based on the available knowledge base."'
                elif "database" in tool_name.lower() or "sql" in tool_name.lower() or "query" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to query the database for specific information requested by the user. This tool will execute a database query to retrieve relevant data records. The query results will provide the factual data needed to answer the user\'s question accurately."'
                elif "github" in tool_name.lower() or "repo" in tool_name.lower():
                    example = f'Example for {tool_name}: "I am calling {tool_name} to access GitHub repository information. This tool will retrieve code, issues, or pull requests that are relevant to the user\'s request. The repository data will help me provide specific information about their codebase or development activities."'
                else:
                    example = f'Example for {tool_name}: "I am calling {tool_name} to {tool_desc.lower() if tool_desc else "perform a specific operation"}. This tool will help me gather the necessary information to answer the user\'s question accurately."'
                
                tool_examples.append(example)
    
    # Build subagent examples
    subagent_examples = []
    if agent_sub_agents:
        for sa in agent_sub_agents[:2]:
            sa_name = sa.get("name", "") if isinstance(sa, dict) else getattr(sa, "name", "")
            sa_desc = sa.get("description", "") if isinstance(sa, dict) else getattr(sa, "description", "")
            
            if sa_name:
                example = f'Example for subagent {sa_name}: "I am delegating this task to the {sa_name} subagent because {sa_desc.lower() if sa_desc else "it specializes in this type of operation"}. This subagent has the specialized tools and expertise needed to handle this request effectively. The subagent will process the request and return results that I can then synthesize into a comprehensive answer for the user."'
                subagent_examples.append(example)
    
    # Domain-specific guidance
    domain_guidance = ""
    if agent_domain == "email":
        domain_guidance = """
### Email Domain Best Practices:
- When calling email tools, explain what you're searching for (e.g., "unread messages", "emails from specific sender")
- Mention how the email content relates to the user's question
- If forwarding or sending emails, explain the purpose and recipients
"""
    elif agent_domain == "github":
        domain_guidance = """
### GitHub Domain Best Practices:
- When accessing repositories, explain what information you're retrieving (code, issues, PRs)
- Mention the specific repository or project context
- Explain how the GitHub data helps answer the user's question
"""
    elif agent_domain == "insurance":
        domain_guidance = """
### Insurance Domain Best Practices:
- When querying policies or claims, explain what specific information you're looking for
- Mention policy numbers, claim IDs, or customer information being used
- Explain how the data relates to the user's insurance-related question
"""
    elif agent_domain == "research":
        domain_guidance = """
### Research Domain Best Practices:
- When using knowledge search tools, explain the search query and what information you expect
- Mention how multiple sources will be synthesized
- Explain how the research contributes to a comprehensive answer
"""
    
    # Build the instruction string
    base_instruction = """
## CITATION AND JUSTIFICATION REQUIREMENTS

IMPORTANT: You must provide detailed justifications for all tool calls and subagent calls you make. These justifications will be used to generate citations for your responses.

### Justification Format:
- Write justifications as **paragraph-style summaries** (NOT bullet points or numbered lists)
- Each justification should be a cohesive narrative explaining:
  * What tool or subagent you are calling
  * Why you are calling it (the reasoning behind the decision)
  * What information you expect to obtain from it
  * How this information contributes to answering the user's question or completing the task

### When to Provide Justifications:
1. **For every tool call**: Include a justification field explaining your reasoning
2. **For every subagent call**: Include a justification explaining why you're delegating to that subagent
3. **For complex reasoning steps**: Provide justifications that explain your thought process

### Justification Style Guidelines:
- Write in **paragraph form** with complete sentences
- Connect ideas smoothly - explain the flow of reasoning
- Be specific about what you're trying to accomplish
- Explain the relationship between tools/subagents and the user's request
- Avoid bullet points, numbered lists, or fragmented sentences
"""
    
    # Add tool-specific examples
    if tool_examples:
        base_instruction += "\n### Tool-Specific Examples:\n"
        for example in tool_examples:
            base_instruction += f"{example}\n\n"
    
    # Add subagent examples
    if subagent_examples:
        base_instruction += "\n### Subagent Justification Examples:\n"
        for example in subagent_examples:
            base_instruction += f"{example}\n\n"
    
    # Add domain-specific guidance
    if domain_guidance:
        base_instruction += domain_guidance
    
    # Add generic example
    base_instruction += """
### Example of Good Justification (Paragraph Style):
"I am calling the knowledge_search tool to find relevant information about the user's query. This tool will search through the available knowledge base to locate documents and data that relate to their question. I expect this search to return relevant excerpts and sources that I can then synthesize into a comprehensive answer. The results from this search will help me provide accurate, well-sourced information rather than relying solely on my training data."

### Example of Bad Justification (Avoid This):
"- Using knowledge_search
- To find information
- Will get sources
- Then answer question"

### Technical Implementation:
When making tool calls or subagent calls, include a "justification" field (or "reason", "rationale", "explanation", or "purpose" field) with your paragraph-style explanation. This justification will be automatically extracted and used to generate citations for the user.

Remember: Justifications should read like a natural explanation of your reasoning process, written as flowing paragraphs that tell the story of how you arrived at your decision to use a particular tool or subagent.
"""
    
    return base_instruction
