# Fast & Accurate Agent Routing System

## Performance Requirements

- ⚡ **Routing decision: < 100ms** (target: 50ms)
- 🎯 **Accuracy: > 95%**
- 🔄 **Fallback: < 50ms**
- 📊 **Total overhead: < 150ms**

## Problem with Pure LLM-Based Routing

```
User Query → LLM Intent Detection (500-2000ms) → Agent Selection → Execute
                    ❌ TOO SLOW!
```

## Solution: Hybrid Routing System

### Stage 1: Fast Pattern Matching (< 10ms) - 80% accuracy
### Stage 2: LLM Verification (optional, 500ms) - 99% accuracy

```
User Query
    │
    ▼
Fast Pattern Matcher (regex + embeddings) ← 10ms
    │
    ├─► High confidence (>0.9) ──► Execute immediately
    │
    └─► Low confidence (<0.9) ──► LLM verification (500ms) ──► Execute
```

## Implementation

### 1. Fast Pattern Matcher (Primary Router)

```python
class FastRouter:
    """Ultra-fast routing using pattern matching + embeddings"""

    def __init__(self):
        # Pre-compiled regex patterns
        self.patterns = {
            "mcp_email": [
                r"\b(email|mail|inbox|gmail|zoho|outlook)\b",
                r"\b(last|recent|unread|new)\s+(email|mail|message)",
                r"\bfrom:.*@\b",  # Gmail query syntax
            ],
            "mcp_code": [
                r"\b(github|gitlab|repo|repository|repositories)\b",
                r"\b(pull request|pr|commit|branch)\b",
            ],
            "mcp_chat": [
                r"\b(slack|teams|discord|message|chat|channel)\b",
            ],
            "knowledge_base": [
                r"\b(document|pdf|report|transcript|upload|file)\b",
                r"\bwhat('s| is) in (the )?(.*?(report|document|file))\b",
            ],
            "database": [
                r"\b(query|select|database|sql|table)\b",
                r"\b(count|sum|average|group by)\b",
            ],
        }

        # Pre-computed embeddings for common query patterns
        self.pattern_embeddings = self._precompute_pattern_embeddings()

        # Load embedding model (cached)
        self.model = SentenceTransformer('all-MiniLM-L6-v2')

    def _precompute_pattern_embeddings(self):
        """Pre-compute embeddings for common queries (done once at startup)"""
        examples = {
            "mcp_email": [
                "show my emails",
                "last 5 gmail messages",
                "unread zoho mail",
                "emails from boss",
            ],
            "mcp_code": [
                "list my repos",
                "github repositories",
                "show pull requests",
            ],
            "knowledge_base": [
                "what's in the report",
                "search documents",
                "uploaded pdf about X",
            ],
        }

        embeddings = {}
        for intent, queries in examples.items():
            embeddings[intent] = self.model.encode(queries)

        return embeddings

    async def route(self, query: str) -> Tuple[str, float]:
        """
        Fast routing using pattern matching + similarity.

        Returns: (intent, confidence)

        Performance: < 10ms for pattern match, < 50ms with embeddings
        """
        query_lower = query.lower()

        # Step 1: Try regex patterns (< 1ms)
        intent, regex_confidence = self._regex_match(query_lower)
        if regex_confidence > 0.9:
            logger.info(f"⚡ Fast route (regex): {intent} ({regex_confidence:.2f})")
            return intent, regex_confidence

        # Step 2: Try embedding similarity (< 50ms)
        intent, embedding_confidence = await self._embedding_match(query)
        if embedding_confidence > 0.8:
            logger.info(f"⚡ Fast route (embedding): {intent} ({embedding_confidence:.2f})")
            return intent, embedding_confidence

        # Step 3: Return best guess with low confidence (triggers LLM fallback)
        logger.info(f"⚠️ Low confidence ({embedding_confidence:.2f}), will use LLM")
        return intent, embedding_confidence

    def _regex_match(self, query: str) -> Tuple[str, float]:
        """Pattern matching using regex (< 1ms)"""
        scores = {}

        for intent, patterns in self.patterns.items():
            score = 0
            for pattern in patterns:
                if re.search(pattern, query, re.IGNORECASE):
                    score += 1

            if score > 0:
                # Normalize to 0-1 range
                confidence = min(score / len(patterns), 1.0)
                scores[intent] = confidence

        if not scores:
            return "general_chat", 0.0

        # Return highest scoring intent
        best_intent = max(scores, key=scores.get)
        return best_intent, scores[best_intent]

    async def _embedding_match(self, query: str) -> Tuple[str, float]:
        """Semantic similarity using embeddings (< 50ms)"""
        # Encode query
        query_embedding = self.model.encode([query])[0]

        # Calculate similarity with each intent's example embeddings
        scores = {}
        for intent, example_embeddings in self.pattern_embeddings.items():
            # Cosine similarity with all examples
            similarities = cosine_similarity(
                query_embedding.reshape(1, -1),
                example_embeddings
            )[0]

            # Take max similarity
            scores[intent] = float(np.max(similarities))

        if not scores:
            return "general_chat", 0.0

        best_intent = max(scores, key=scores.get)
        return best_intent, scores[best_intent]
```

### 2. LLM Fallback (for Low Confidence)

```python
class LLMRouter:
    """Accurate but slower LLM-based routing for ambiguous queries"""

    def __init__(self):
        self.llm = ChatAnthropic(model="claude-sonnet-4", temperature=0)

        # Use structured output for speed
        self.router = self.llm.with_structured_output(RoutingDecision)

    async def route(self, query: str) -> Tuple[str, float, Dict]:
        """
        Accurate routing using LLM (500-1000ms)

        Only called when FastRouter confidence < 0.9
        """
        prompt = f"""Route this query to the correct agent:

Query: "{query}"

Agents:
- mcp_email: Live emails (Gmail, Zoho)
- mcp_code: GitHub repos
- mcp_chat: Slack/Teams messages
- knowledge_base: Uploaded documents
- database: SQL queries
- general_chat: Conversation

Return JSON with intent, confidence (0-1), and metadata.
"""

        result = await self.router.ainvoke(prompt)
        return result.intent, result.confidence, result.metadata
```

### 3. Hybrid Router (Combines Both)

```python
class HybridRouter:
    """Fast + accurate routing with automatic fallback"""

    def __init__(self):
        self.fast_router = FastRouter()
        self.llm_router = LLMRouter()

        # Performance tracking
        self.metrics = {
            "fast_hits": 0,
            "llm_fallbacks": 0,
            "avg_fast_time": 0,
            "avg_llm_time": 0,
        }

    async def route(self, query: str) -> Tuple[str, float, Dict]:
        """
        Route using fast matcher first, LLM as fallback.

        Performance:
        - Fast path (90% of queries): < 50ms
        - Slow path (10% of queries): < 600ms
        - Average: ~100ms
        """
        start_time = time.time()

        # Try fast router first
        intent, confidence = await self.fast_router.route(query)

        fast_time = (time.time() - start_time) * 1000
        logger.info(f"⚡ Fast router: {fast_time:.1f}ms")

        # High confidence - use fast result
        if confidence > 0.85:
            self.metrics["fast_hits"] += 1
            self.metrics["avg_fast_time"] = \
                (self.metrics["avg_fast_time"] + fast_time) / 2

            return intent, confidence, {"source": "fast_router"}

        # Low confidence - verify with LLM
        logger.info(f"⚠️ Low confidence ({confidence:.2f}), using LLM fallback")

        llm_start = time.time()
        intent, confidence, metadata = await self.llm_router.route(query)

        llm_time = (time.time() - llm_start) * 1000
        logger.info(f"🤖 LLM router: {llm_time:.1f}ms")

        self.metrics["llm_fallbacks"] += 1
        self.metrics["avg_llm_time"] = \
            (self.metrics["avg_llm_time"] + llm_time) / 2

        metadata["source"] = "llm_router"
        metadata["fast_time_ms"] = fast_time
        metadata["llm_time_ms"] = llm_time

        return intent, confidence, metadata

    def get_metrics(self):
        """Get performance metrics"""
        total = self.metrics["fast_hits"] + self.metrics["llm_fallbacks"]
        fast_percentage = (self.metrics["fast_hits"] / total * 100) if total > 0 else 0

        return {
            **self.metrics,
            "total_queries": total,
            "fast_percentage": fast_percentage,
            "avg_total_time": (
                self.metrics["avg_fast_time"] * (self.metrics["fast_hits"] / total) +
                self.metrics["avg_llm_time"] * (self.metrics["llm_fallbacks"] / total)
            ) if total > 0 else 0
        }
```

## Performance Optimization Techniques

### 1. Pre-compilation

```python
# Compile regex at startup (not per-request)
PATTERNS = {
    "email": re.compile(r"\b(email|mail|inbox)\b", re.IGNORECASE),
    "github": re.compile(r"\b(github|repo)\b", re.IGNORECASE),
}
```

### 2. Embedding Caching

```python
# Cache embeddings for common queries
@lru_cache(maxsize=1000)
def get_query_embedding(query: str) -> np.ndarray:
    return model.encode([query])[0]
```

### 3. Parallel Pattern Matching

```python
async def match_all_patterns(query: str):
    """Check all patterns in parallel"""
    tasks = [
        check_pattern(pattern, query)
        for pattern in PATTERNS.values()
    ]
    results = await asyncio.gather(*tasks)
    return max(results, key=lambda x: x[1])  # Return best match
```

### 4. Early Exit

```python
# Stop checking patterns once we find a strong match
for pattern in patterns:
    if pattern.search(query):
        confidence = calculate_confidence(pattern, query)
        if confidence > 0.95:
            return (intent, confidence)  # Early exit
```

## Accuracy Improvements

### 1. Context-Aware Patterns

```python
# Consider previous messages for context
class ContextualRouter:
    def __init__(self):
        self.conversation_history = []

    async def route(self, query: str):
        # Check if query is a follow-up
        if is_followup(query, self.conversation_history):
            # Use same intent as previous message
            return self.conversation_history[-1]["intent"]

        # Otherwise use pattern matching
        return await self.fast_router.route(query)

# Example:
# User: "show my emails"  → mcp_email
# User: "filter by unread"  → mcp_email (follow-up)
```

### 2. Multi-Pattern Scoring

```python
def calculate_intent_score(query: str, intent: str) -> float:
    """Score based on multiple signals"""
    score = 0.0

    # Regex match
    if regex_matches(query, intent):
        score += 0.4

    # Keyword presence
    keywords = INTENT_KEYWORDS[intent]
    keyword_score = sum(1 for kw in keywords if kw in query) / len(keywords)
    score += keyword_score * 0.3

    # Embedding similarity
    similarity = embedding_similarity(query, intent)
    score += similarity * 0.3

    return score
```

### 3. Training Data Collection

```python
# Collect real queries for pattern refinement
async def route_with_feedback(query: str, user_id: str):
    intent, confidence = await router.route(query)

    # Log for training
    await log_routing_decision(
        query=query,
        predicted_intent=intent,
        confidence=confidence,
        user_id=user_id,
        timestamp=datetime.now()
    )

    return intent, confidence
```

## Benchmarks

### Expected Performance

| Query Type | Fast Router | LLM Fallback | Accuracy |
|------------|-------------|--------------|----------|
| Obvious email query | 5ms | N/A | 99% |
| Obvious document query | 5ms | N/A | 98% |
| Ambiguous query | 50ms | +500ms | 95% |
| Complex query | 50ms | +500ms | 99% |

### Real-World Distribution

```
90% of queries: Fast path (< 50ms)
10% of queries: LLM fallback (< 600ms)

Average routing time: ~100ms
99th percentile: 600ms
```

## Integration with Smart Handler

```python
async def process_smart_message(message: ChatMessage):
    """Process message with fast routing"""

    # Route query (< 100ms average)
    router = HybridRouter()
    intent, confidence, metadata = await router.route(message.content)

    logger.info(f"🎯 Routed to: {intent} ({confidence:.2f})")
    logger.info(f"⚡ Routing time: {metadata.get('fast_time_ms', 0):.1f}ms")

    # Select agent based on intent
    agent = select_agent(intent, message)

    # Execute
    response = await agent.execute(message)

    # Add routing metadata to response
    response.metadata["routing"] = {
        "intent": intent,
        "confidence": confidence,
        "routing_time_ms": metadata.get("fast_time_ms", 0),
        "source": metadata.get("source"),
    }

    return response
```

## Monitoring & Optimization

### 1. Real-Time Metrics Dashboard

```python
# Track routing performance
metrics = {
    "routing_time_p50": 45,  # ms
    "routing_time_p95": 550,  # ms
    "routing_time_p99": 650,  # ms
    "fast_hit_rate": 92%,     # queries resolved by fast router
    "accuracy": 96%,           # correct intent prediction
    "fallback_rate": 8%,       # queries needing LLM
}
```

### 2. A/B Testing

```python
# Test different routing strategies
async def route_with_experiment(query: str, user_id: str):
    # 10% of users get new routing algorithm
    if user_id % 10 == 0:
        return await new_router.route(query)
    else:
        return await current_router.route(query)
```

### 3. Pattern Auto-Tuning

```python
# Automatically update patterns based on feedback
async def update_patterns_from_feedback():
    # Get queries where routing was wrong
    wrong_routes = await db.query("""
        SELECT query, predicted_intent, actual_intent
        FROM routing_logs
        WHERE predicted_intent != actual_intent
        AND timestamp > NOW() - INTERVAL '7 days'
    """)

    # Identify common patterns in wrong routes
    for wrong_route in wrong_routes:
        update_pattern_weights(wrong_route)
```

## Success Criteria

- ✅ 90%+ queries resolved by fast router (< 50ms)
- ✅ Average routing time < 100ms
- ✅ 95%+ routing accuracy
- ✅ 99th percentile < 600ms
- ✅ Zero degradation in user experience

## Implementation Priority

1. ✅ **IMMEDIATE**: Implement FastRouter with regex patterns
2. ✅ **WEEK 1**: Add embedding similarity matching
3. ⬜ **WEEK 2**: Add LLM fallback for low confidence
4. ⬜ **WEEK 3**: Add context-aware routing
5. ⬜ **ONGOING**: Pattern tuning based on real data

## Estimated Effort

- FastRouter implementation: 1 day
- Embedding matching: 1 day
- LLM fallback: 0.5 days
- Integration: 0.5 days
- Testing & tuning: 1 day

**Total: 4 days** (compared to 7 days for pure agent-based approach)
