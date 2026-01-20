"""
LLM-based Compliance Checker Service.

Uses a lightweight local LLM (via Ollama) or OpenAI to perform context-aware
compliance checking instead of heuristic regex patterns.
"""

import asyncio
import json
import logging
from typing import Dict, List, Optional, Any
import hashlib
import httpx
from collections import OrderedDict
from enum import Enum

logger = logging.getLogger(__name__)


class ComplianceProvider(str, Enum):
    """Compliance checking provider options."""
    OLLAMA = "ollama"
    OPENAI = "openai"


class ComplianceCheckerService:
    """
    LLM-based compliance checker service.
    
    Uses a lightweight local LLM to evaluate compliance violations
    with context awareness and natural language understanding.
    """
    
    def __init__(
        self,
        provider: str = "ollama",
        model_name: str = "llama3.2:1b-instruct",
        ollama_base_url: str = "http://localhost:11434",
        openai_api_key: Optional[str] = None,
        openai_model: str = "gpt-4o-mini",
        cache_size: int = 1000,
        timeout_seconds: float = 5.0,
        enable_cache: bool = True,
    ):
        """
        Initialize compliance checker service.
        
        Args:
            provider: Provider to use ("ollama" or "openai")
            model_name: Model name (Ollama model name or OpenAI model)
            ollama_base_url: Base URL for Ollama API (if using Ollama)
            openai_api_key: OpenAI API key (if using OpenAI)
            openai_model: OpenAI model to use (if using OpenAI)
            cache_size: Maximum number of cached results
            timeout_seconds: Timeout for LLM API calls
            enable_cache: Whether to enable result caching
        """
        self.provider = ComplianceProvider(provider.lower())
        self.model_name = model_name
        self.ollama_base_url = ollama_base_url.rstrip('/')
        self.openai_api_key = openai_api_key
        self.openai_model = openai_model
        self.timeout = timeout_seconds
        self.enable_cache = enable_cache
        self.client = httpx.AsyncClient(timeout=timeout_seconds)
        # Use OrderedDict for LRU-like behavior
        self._cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._cache_max_size = cache_size
        self._health_check_passed = False
        
    async def check_compliance(
        self,
        content: str,
        built_in_policies: Optional[List[str]] = None,
        custom_policies: Optional[List[Dict[str, Any]]] = None,
        context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Check content for compliance violations using LLM.
        
        Args:
            content: Text content to check
            built_in_policies: List of built-in policy descriptions
            custom_policies: List of custom policy dictionaries
            context: Optional context about the conversation
            
        Returns:
            {
                "is_compliant": bool,
                "violations": List[Dict],
                "confidence": float,
                "reasoning": str,
            }
        """
        # Check cache first
        cache_key = self._get_cache_key(content, built_in_policies, custom_policies)
        if self.enable_cache and cache_key in self._cache:
            logger.debug("Cache hit for compliance check")
            # Move to end (most recently used)
            result = self._cache.pop(cache_key)
            self._cache[cache_key] = result
            return result
        
        try:
            # Build prompt
            prompt = self._build_compliance_prompt(
                content, built_in_policies, custom_policies, context
            )
            
            # Call LLM based on provider
            if self.provider == ComplianceProvider.OPENAI:
                response = await self._call_openai(prompt)
            else:  # Ollama
                response = await self._call_ollama(prompt)
            
            # Parse response
            result = self._parse_llm_response(response)
            
            # Cache result
            if self.enable_cache:
                self._cache_result(cache_key, result)
            
            return result
            
        except Exception as e:
            logger.error(f"LLM compliance check failed: {e}")
            # Fallback to simple keyword-based checking
            return self._fallback_check(content, built_in_policies, custom_policies)
    
    def _build_compliance_prompt(
        self,
        content: str,
        built_in_policies: Optional[List[str]],
        custom_policies: Optional[List[Dict]],
        context: Optional[str],
    ) -> str:
        """Build prompt for compliance checking."""
        prompt_parts = [
            "You are a compliance checker. Analyze the following text for policy violations.",
            "",
            "TEXT TO CHECK:",
            content,
            "",
        ]
        
        if built_in_policies:
            prompt_parts.extend([
                "BUILT-IN POLICIES:",
                *[f"- {policy}" for policy in built_in_policies],
                "",
            ])
        
        if custom_policies:
            prompt_parts.extend([
                "CUSTOM POLICIES:",
            ])
            for policy in custom_policies:
                if policy.get("enabled", True):
                    policy_desc = f"- {policy.get('name', 'Policy')}: {policy.get('description', '')}"
                    if policy.get("severity"):
                        policy_desc += f" (Severity: {policy.get('severity')})"
                    prompt_parts.append(policy_desc)
            prompt_parts.append("")
        
        if context:
            prompt_parts.extend([
                "CONTEXT:",
                context,
                "",
            ])
        
        prompt_parts.extend([
            "Analyze the text and respond with a JSON object:",
            "{",
            '  "is_compliant": true/false,',
            '  "violations": [',
            '    {',
            '      "type": "built_in" or "custom",',
            '      "policy_name": "name of violated policy",',
            '      "severity": "low/medium/high/critical",',
            '      "reasoning": "explanation of violation",',
            '      "suggested_fix": "how to fix the violation"',
            '    }',
            '  ],',
            '  "confidence": 0.0-1.0',
            '}',
        ])
        
        return "\n".join(prompt_parts)
    
    async def _call_ollama(self, prompt: str) -> str:
        """Call Ollama API for inference."""
        try:
            response = await self.client.post(
                f"{self.ollama_base_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1,  # Low temperature for consistent classification
                        "top_p": 0.9,
                        "num_predict": 500,  # Limit response length
                    },
                },
            )
            response.raise_for_status()
            result = response.json()
            return result.get("response", "")
        except httpx.TimeoutException:
            logger.warning("Ollama inference timeout, using fallback")
            raise
        except httpx.RequestError as e:
            logger.error(f"Ollama API request failed: {e}")
            raise
        except Exception as e:
            logger.error(f"Ollama API call failed: {e}")
            raise
    
    async def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API for inference."""
        if not self.openai_api_key:
            raise ValueError("OpenAI API key is required for OpenAI provider")
        
        try:
            response = await self.client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.openai_model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a compliance checker. Analyze text for policy violations and respond with valid JSON only.",
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    "temperature": 0.1,  # Low temperature for consistent classification
                    "max_tokens": 500,
                    "response_format": {"type": "json_object"},  # Request JSON response
                },
            )
            response.raise_for_status()
            result = response.json()
            return result["choices"][0]["message"]["content"]
        except httpx.TimeoutException:
            logger.warning("OpenAI inference timeout, using fallback")
            raise
        except httpx.RequestError as e:
            logger.error(f"OpenAI API request failed: {e}")
            raise
        except Exception as e:
            logger.error(f"OpenAI API call failed: {e}")
            raise
    
    def _parse_llm_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM JSON response."""
        try:
            # Extract JSON from response (might have markdown code blocks)
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                parsed = json.loads(json_str)
                
                # Validate structure
                violations = parsed.get("violations", [])
                if not isinstance(violations, list):
                    violations = []
                
                return {
                    "is_compliant": parsed.get("is_compliant", len(violations) == 0),
                    "violations": violations,
                    "confidence": min(max(parsed.get("confidence", 0.5), 0.0), 1.0),
                    "reasoning": parsed.get("reasoning", ""),
                }
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to parse LLM response: {e}, response: {response[:200]}")
        
        # Fallback: return safe default
        return {
            "is_compliant": True,
            "violations": [],
            "confidence": 0.0,
            "reasoning": "Failed to parse LLM response",
        }
    
    def _fallback_check(
        self,
        content: str,
        built_in_policies: Optional[List[str]],
        custom_policies: Optional[List[Dict]],
    ) -> Dict[str, Any]:
        """Fallback to simple keyword-based checking."""
        violations = []
        content_lower = content.lower()
        
        # Simple keyword matching as fallback
        if built_in_policies:
            for policy in built_in_policies:
                # Extract keywords from policy description
                keywords = self._extract_keywords(policy)
                for keyword in keywords:
                    if keyword in content_lower:
                        violations.append({
                            "type": "built_in",
                            "policy_name": policy,
                            "severity": "medium",
                            "reasoning": f"Keyword '{keyword}' found (fallback check)",
                            "suggested_fix": "Review content for compliance",
                        })
        
        # Check custom policies
        if custom_policies:
            for policy in custom_policies:
                if not policy.get("enabled", True):
                    continue
                description = policy.get("description", "").lower()
                keywords = self._extract_keywords(description)
                for keyword in keywords:
                    if keyword in content_lower:
                        violations.append({
                            "type": "custom",
                            "policy_name": policy.get("name", "Custom Policy"),
                            "severity": policy.get("severity", "medium"),
                            "reasoning": f"Keyword '{keyword}' found in custom policy (fallback check)",
                            "suggested_fix": "Review content against custom policy",
                        })
        
        return {
            "is_compliant": len(violations) == 0,
            "violations": violations,
            "confidence": 0.3,  # Low confidence for fallback
            "reasoning": "Used fallback keyword matching",
        }
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract potential keywords from policy text."""
        # Simple extraction - can be improved
        words = text.lower().split()
        # Filter common words
        stop_words = {
            "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
            "of", "with", "by", "from", "as", "is", "are", "was", "were", "be",
            "been", "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "should", "could", "may", "might", "must", "can", "this",
            "that", "these", "those", "it", "its", "they", "them", "their",
        }
        keywords = [w.strip('.,!?;:()[]{}"\'') for w in words if len(w) > 3 and w.lower() not in stop_words]
        return list(set(keywords))[:5]  # Return top 5 unique keywords
    
    def _get_cache_key(
        self,
        content: str,
        built_in_policies: Optional[List[str]],
        custom_policies: Optional[List[Dict]],
    ) -> str:
        """Generate cache key."""
        # Use first 200 chars and hash for cache key
        content_hash = hashlib.md5(content[:200].encode()).hexdigest()
        built_in_hash = hashlib.md5(
            json.dumps(sorted(built_in_policies or []), sort_keys=True).encode()
        ).hexdigest()
        custom_hash = hashlib.md5(
            json.dumps(
                sorted([p.get("name", "") for p in (custom_policies or [])]),
                sort_keys=True
            ).encode()
        ).hexdigest()
        
        combined = f"{content_hash}:{built_in_hash}:{custom_hash}"
        return hashlib.md5(combined.encode()).hexdigest()
    
    def _cache_result(self, cache_key: str, result: Dict[str, Any]):
        """Cache result with size limit (LRU eviction)."""
        # Remove oldest if at capacity
        if len(self._cache) >= self._cache_max_size:
            self._cache.popitem(last=False)  # Remove oldest (FIFO)
        
        self._cache[cache_key] = result
    
    async def health_check(self) -> bool:
        """Check if LLM service is available."""
        if self.provider == ComplianceProvider.OPENAI:
            # Check OpenAI by making a minimal API call
            if not self.openai_api_key:
                logger.warning("OpenAI API key not provided")
                return False
            try:
                response = await self.client.get(
                    "https://api.openai.com/v1/models",
                    headers={"Authorization": f"Bearer {self.openai_api_key}"},
                    timeout=2.0,
                )
                if response.status_code == 200:
                    self._health_check_passed = True
                    return True
                return False
            except Exception as e:
                logger.debug(f"OpenAI health check failed: {e}")
                self._health_check_passed = False
                return False
        else:  # Ollama
            try:
                response = await self.client.get(f"{self.ollama_base_url}/api/tags", timeout=2.0)
                if response.status_code == 200:
                    self._health_check_passed = True
                    return True
                return False
            except Exception as e:
                logger.debug(f"Ollama health check failed: {e}")
                self._health_check_passed = False
                return False
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "cache_size": len(self._cache),
            "cache_max_size": self._cache_max_size,
            "cache_enabled": self.enable_cache,
        }
