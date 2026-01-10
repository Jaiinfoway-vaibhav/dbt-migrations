"""LLM-based Entity Extractor for Knowledge Graph construction."""

import logging
import json
import hashlib
from typing import List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

from ..config import get_settings

logger = logging.getLogger(__name__)


class EntityType(str, Enum):
    """Domain-agnostic entity types."""
    PERSON = "Person"
    ORGANIZATION = "Organization"
    CONCEPT = "Concept"
    TOPIC = "Topic"
    EVENT = "Event"
    LOCATION = "Location"
    PRODUCT = "Product"
    TECHNOLOGY = "Technology"
    DATE = "Date"
    METRIC = "Metric"


class RelationshipType(str, Enum):
    """Relationship types between entities."""
    RELATED_TO = "RELATED_TO"
    PART_OF = "PART_OF"
    CAUSES = "CAUSES"
    MENTIONS = "MENTIONS"
    WORKS_FOR = "WORKS_FOR"
    LOCATED_IN = "LOCATED_IN"
    CREATED_BY = "CREATED_BY"
    DEPENDS_ON = "DEPENDS_ON"
    PRECEDES = "PRECEDES"
    FOLLOWS = "FOLLOWS"


@dataclass
class Entity:
    """Represents an extracted entity."""
    name: str
    type: EntityType
    description: Optional[str] = None
    confidence: float = 1.0
    id: str = field(default="")

    def __post_init__(self):
        if not self.id:
            # Generate deterministic ID from name and type
            self.id = hashlib.md5(
                f"{self.name.lower()}:{self.type}".encode()
            ).hexdigest()[:16]


@dataclass
class Relationship:
    """Represents a relationship between two entities."""
    source: Entity
    target: Entity
    relationship_type: RelationshipType
    confidence: float = 1.0
    id: str = field(default="")

    def __post_init__(self):
        if not self.id:
            self.id = hashlib.md5(
                f"{self.source.id}:{self.relationship_type}:{self.target.id}".encode()
            ).hexdigest()[:16]


EXTRACTION_PROMPT = """Extract named entities and their relationships from the text below.

Focus on extracting:
1. Named entities mentioned IN THE TEXT (people, organizations, concepts, topics, events, locations, products, technologies, dates, metrics)
2. Relationships between these entities as described IN THE TEXT

IMPORTANT: Only extract entities that are explicitly mentioned or discussed in the provided text. Do NOT extract meta-concepts about entity extraction or analysis processes.

Output ONLY valid JSON with this exact structure:
{{
    "entities": [
        {{
            "name": "Entity Name",
            "type": "Person|Organization|Concept|Topic|Event|Location|Product|Technology|Date|Metric",
            "description": "Brief description of what this entity represents in the context",
            "confidence": 0.95
        }}
    ],
    "relationships": [
        {{
            "source": "Source Entity Name",
            "target": "Target Entity Name",
            "type": "RELATED_TO|PART_OF|CAUSES|MENTIONS|WORKS_FOR|LOCATED_IN|CREATED_BY|DEPENDS_ON|PRECEDES|FOLLOWS",
            "confidence": 0.9
        }}
    ]
}}

Guidelines:
- Extract ONLY entities that are actually mentioned or discussed in the text content
- Extract specific, meaningful entities (not generic words like "system" or "process")
- Normalize entity names (e.g., "Dr. John Smith" and "John Smith" should be the same entity)
- Confidence should reflect certainty (0.5-1.0)
- Only include relationships that are clearly stated or strongly implied in the text
- Keep descriptions concise (under 100 characters)

Text to analyze:
{{text}}

JSON Output:"""


class EntityExtractor:
    """
    LLM-based entity and relationship extractor.

    Uses OpenRouter/OpenAI/Anthropic to extract entities and relationships
    from text chunks for building a knowledge graph.

    Includes fallback to gpt-4o-mini for more reliable structured output.
    """

    def __init__(self):
        self.settings = get_settings()
        self._primary_client = None
        self._fallback_client = None
        self._primary_model = None
        self._fallback_model = None

    async def _init_clients(self):
        """Initialize primary and fallback LLM clients."""
        if self._primary_client is not None:
            return

        provider = self.settings.default_llm_provider

        # Initialize primary client
        if provider == "openrouter" and self.settings.openrouter_api_key:
            from openai import AsyncOpenAI
            self._primary_client = AsyncOpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=self.settings.openrouter_api_key,
            )
            self._primary_model = self.settings.openrouter_model
        elif provider == "openai" and self.settings.openai_api_key:
            from openai import AsyncOpenAI
            self._primary_client = AsyncOpenAI(api_key=self.settings.openai_api_key)
            self._primary_model = "gpt-4o-mini"
        elif provider == "anthropic" and self.settings.anthropic_api_key:
            from anthropic import AsyncAnthropic
            self._primary_client = AsyncAnthropic(api_key=self.settings.anthropic_api_key)
            self._primary_model = "claude-3-haiku-20240307"
        else:
            logger.warning("No LLM provider configured for entity extraction")

        # Initialize fallback client (always use gpt-4o-mini via OpenAI or OpenRouter)
        # gpt-4o-mini is more reliable with structured JSON output
        if self.settings.openai_api_key:
            from openai import AsyncOpenAI
            self._fallback_client = AsyncOpenAI(api_key=self.settings.openai_api_key)
            self._fallback_model = "gpt-4o-mini"
            logger.info("Fallback entity extraction model: OpenAI gpt-4o-mini")
        elif self.settings.openrouter_api_key:
            from openai import AsyncOpenAI
            self._fallback_client = AsyncOpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=self.settings.openrouter_api_key,
            )
            self._fallback_model = "openai/gpt-4o-mini"
            logger.info("Fallback entity extraction model: OpenRouter gpt-4o-mini")

    async def _get_client(self):
        """Get primary client (for backward compatibility)."""
        await self._init_clients()
        return self._primary_client

    async def _call_llm(
        self, client, model: str, prompt: str, is_anthropic: bool = False
    ) -> Optional[str]:
        """Make an LLM call and return the response text."""
        try:
            if is_anthropic:
                response = await client.messages.create(
                    model=model,
                    max_tokens=2000,
                    messages=[{"role": "user", "content": prompt}]
                )
                return response.content[0].text
            else:
                # Check if model supports response_format (most OpenAI-compatible models do)
                supports_json_mode = "gpt" in model.lower() or "openai" in model.lower()

                completion_params = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": "You are a precise entity extraction system. You MUST output ONLY valid JSON with NO additional text, explanation, or markdown. Start your response with { and end with }. All property names MUST be enclosed in double quotes."},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,
                    "max_tokens": 2000,
                }

                # Add response_format for JSON mode if supported
                if supports_json_mode:
                    completion_params["response_format"] = {"type": "json_object"}

                response = await client.chat.completions.create(**completion_params)
                content = response.choices[0].message.content
                # Ensure we return a string
                if content is not None:
                    if not isinstance(content, str):
                        logger.warning(f"LLM response is not a string, type: {type(content).__name__}")
                        content = str(content)
                    logger.debug(f"LLM response ({model}): {content[:200]}...")
                return content
        except Exception as e:
            logger.warning(f"LLM call to {model} failed: {type(e).__name__}: {e}")
            return None

    async def extract_from_text(
        self, text: str, max_retries: int = 2
    ) -> Tuple[List[Entity], List[Relationship]]:
        """
        Extract entities and relationships from text using LLM.

        Uses primary model first, falls back to gpt-4o-mini if primary fails
        or returns invalid JSON.

        Args:
            text: The text to analyze
            max_retries: Number of retry attempts on failure

        Returns:
            Tuple of (entities, relationships)
        """
        try:
            await self._init_clients()

            if self._primary_client is None and self._fallback_client is None:
                logger.error("No LLM clients available for entity extraction")
                return [], []

            # Truncate text if too long
            max_chars = 4000
            if len(text) > max_chars:
                text = text[:max_chars] + "..."

            prompt = EXTRACTION_PROMPT.format(text=text)

            # Try primary model first
            if self._primary_client is not None:
                is_anthropic = hasattr(self._primary_client, 'messages') and not hasattr(self._primary_client, 'chat')

                for attempt in range(max_retries + 1):
                    try:
                        result_text = await self._call_llm(
                            self._primary_client,
                            self._primary_model,
                            prompt,
                            is_anthropic
                        )

                        if result_text:
                            logger.debug(f"Primary model raw response (first 500 chars): {result_text[:500]}")
                            entities, relationships = self._parse_extraction_result(result_text)
                            if entities or relationships:
                                return entities, relationships
                            logger.warning(f"Primary model returned invalid/empty result (attempt {attempt + 1})")
                    except Exception as e:
                        logger.warning(f"Primary model attempt {attempt + 1} exception: {type(e).__name__}: {e}")

                logger.warning(f"Primary model ({self._primary_model}) failed after {max_retries + 1} attempts, trying fallback")

            # Fallback to gpt-4o-mini
            if self._fallback_client is not None:
                logger.info(f"Using fallback model: {self._fallback_model}")

                for attempt in range(max_retries + 1):
                    try:
                        result_text = await self._call_llm(
                            self._fallback_client,
                            self._fallback_model,
                            prompt,
                            is_anthropic=False  # Fallback is always OpenAI-style
                        )

                        if result_text:
                            logger.debug(f"Fallback model raw response (first 500 chars): {result_text[:500]}")
                            entities, relationships = self._parse_extraction_result(result_text)
                            if entities or relationships:
                                logger.info(f"Fallback model succeeded: {len(entities)} entities, {len(relationships)} relationships")
                                return entities, relationships
                            logger.warning(f"Fallback model returned invalid/empty result (attempt {attempt + 1})")
                    except Exception as e:
                        logger.warning(f"Fallback model attempt {attempt + 1} exception: {type(e).__name__}: {e}")

                logger.error(f"Fallback model ({self._fallback_model}) also failed after {max_retries + 1} attempts")

            return [], []

        except Exception as e:
            import traceback
            logger.error(f"Unexpected error in extract_from_text: {type(e).__name__}: {e}")
            logger.error(f"Full traceback: {traceback.format_exc()}")
            return [], []

    def _parse_extraction_result(
        self, result_text: str
    ) -> Tuple[List[Entity], List[Relationship]]:
        """Parse the LLM response into Entity and Relationship objects."""
        try:
            # Ensure result_text is actually a string
            if not isinstance(result_text, str):
                logger.warning(f"_parse_extraction_result received non-string: {type(result_text).__name__}")
                return [], []

            # Try to extract JSON from the response
            result_text = result_text.strip()

            # Handle markdown code blocks
            if "```json" in result_text:
                result_text = result_text.split("```json")[1].split("```")[0]
            elif "```" in result_text:
                result_text = result_text.split("```")[1].split("```")[0]

            # Handle truncated/incomplete JSON responses
            result_text = result_text.strip()

            # Try to find a complete JSON object
            if not result_text.startswith("{"):
                # If response doesn't start with {, try to find it
                start_idx = result_text.find("{")
                if start_idx != -1:
                    result_text = result_text[start_idx:]
                else:
                    logger.warning(f"No JSON object found in response: {result_text[:100]}")
                    return [], []

            # Try to repair truncated JSON by finding matching braces
            brace_count = 0
            end_idx = -1
            for i, char in enumerate(result_text):
                if char == "{":
                    brace_count += 1
                elif char == "}":
                    brace_count -= 1
                    if brace_count == 0:
                        end_idx = i + 1
                        break

            if end_idx > 0:
                result_text = result_text[:end_idx]

            # If JSON is clearly truncated (no closing brace), return empty
            if result_text.count("{") != result_text.count("}"):
                logger.warning("Truncated JSON response from LLM - skipping entity extraction for this chunk")
                return [], []

            data = json.loads(result_text)

            # Validate that data is a dictionary
            if not isinstance(data, dict):
                logger.warning(f"JSON parsed to non-dict type: {type(data).__name__}")
                return [], []

            # Parse entities
            entities = []
            entity_map = {}  # name -> Entity for relationship resolution

            entities_data = data.get("entities", [])
            if not isinstance(entities_data, list):
                logger.warning(f"'entities' is not a list: {type(entities_data).__name__}")
                return [], []

            for e_data in entities_data:
                try:
                    if not isinstance(e_data, dict):
                        logger.warning(f"Entity data is not a dict: {type(e_data).__name__}")
                        continue

                    name = e_data.get("name")
                    if not name:
                        logger.warning("Entity missing 'name' field, skipping")
                        continue

                    try:
                        entity_type = EntityType(e_data.get("type", "Concept"))
                    except ValueError:
                        entity_type = EntityType.CONCEPT

                    entity = Entity(
                        name=name,
                        type=entity_type,
                        description=e_data.get("description"),
                        confidence=float(e_data.get("confidence", 0.8)),
                    )
                    entities.append(entity)
                    entity_map[entity.name.lower()] = entity
                except Exception as entity_err:
                    logger.warning(f"Error parsing entity: {entity_err}")

            # Parse relationships
            relationships = []
            relationships_data = data.get("relationships", [])
            if not isinstance(relationships_data, list):
                logger.warning(f"'relationships' is not a list: {type(relationships_data).__name__}")
                relationships_data = []

            for r_data in relationships_data:
                try:
                    if not isinstance(r_data, dict):
                        logger.warning(f"Relationship data is not a dict: {type(r_data).__name__}")
                        continue

                    source_name = r_data.get("source", "").lower()
                    target_name = r_data.get("target", "").lower()

                    source = entity_map.get(source_name)
                    target = entity_map.get(target_name)

                    if source and target:
                        try:
                            rel_type = RelationshipType(r_data.get("type", "RELATED_TO"))
                        except ValueError:
                            rel_type = RelationshipType.RELATED_TO

                        relationship = Relationship(
                            source=source,
                            target=target,
                            relationship_type=rel_type,
                            confidence=float(r_data.get("confidence", 0.8)),
                        )
                        relationships.append(relationship)
                except Exception as rel_err:
                    logger.warning(f"Error parsing relationship: {rel_err}")

            logger.info(f"Extracted {len(entities)} entities and {len(relationships)} relationships")
            return entities, relationships

        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse extraction result as JSON: {e}")
            logger.debug(f"JSON that failed to parse: {result_text[:300] if result_text else 'empty'}")
            return [], []
        except Exception as e:
            logger.error(f"Error parsing extraction result: {type(e).__name__}: {e}")
            return [], []

    async def extract_from_chunks(
        self, chunks: List[str], batch_size: int = 5
    ) -> Tuple[List[Entity], List[Relationship]]:
        """
        Extract entities from multiple text chunks, deduplicating results.

        Args:
            chunks: List of text chunks to analyze
            batch_size: Number of chunks to process concurrently

        Returns:
            Tuple of (deduplicated entities, deduplicated relationships)
        """
        all_entities: dict[str, Entity] = {}
        all_relationships: dict[str, Relationship] = {}

        # Process chunks
        import asyncio
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            tasks = [self.extract_from_text(chunk) for chunk in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for idx, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Chunk extraction failed with exception: {type(result).__name__}: {result}")
                    continue

                if not isinstance(result, tuple) or len(result) != 2:
                    logger.error(f"Chunk extraction returned unexpected result type: {type(result)}")
                    continue

                entities, relationships = result

                # Deduplicate entities by ID
                for entity in entities:
                    if entity.id not in all_entities:
                        all_entities[entity.id] = entity
                    else:
                        # Update confidence if new extraction has higher confidence
                        existing = all_entities[entity.id]
                        if entity.confidence > existing.confidence:
                            all_entities[entity.id] = entity

                # Deduplicate relationships by ID
                for rel in relationships:
                    if rel.id not in all_relationships:
                        all_relationships[rel.id] = rel

        return list(all_entities.values()), list(all_relationships.values())
