"""Phoenix/Arize tracing initialization and utilities."""

import os
import logging
from typing import Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Global tracer provider
_tracer_provider = None
_is_initialized = False


def init_phoenix_tracing(
    project_name: Optional[str] = None,
    endpoint: Optional[str] = None,
    auto_instrument: bool = True,
) -> bool:
    """
    Initialize Phoenix tracing for the application.

    Args:
        project_name: Phoenix project name (default: from env or 'intellibooks-studio')
        endpoint: Phoenix collector endpoint (default: from env or 'http://localhost:6006')
        auto_instrument: Whether to auto-instrument LangChain (default: True)

    Returns:
        True if initialization succeeded, False otherwise
    """
    global _tracer_provider, _is_initialized

    if _is_initialized:
        logger.debug("Phoenix tracing already initialized")
        return True

    # Check if tracing is enabled
    if not os.getenv("PHOENIX_ENABLED", "false").lower() in ("true", "1", "yes"):
        logger.info("Phoenix tracing disabled (PHOENIX_ENABLED != true)")
        return False

    try:
        from phoenix.otel import register
        from opentelemetry import trace
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        # Get configuration from environment or parameters
        project = project_name or os.getenv("PHOENIX_PROJECT_NAME", "intellibooks-studio")
        
        # Get endpoint - if provided, use it; otherwise default to OTLP gRPC endpoint (port 4317)
        # Phoenix UI is on port 6006, but OTLP traces go to port 4317
        phoenix_endpoint = endpoint or os.getenv("PHOENIX_ENDPOINT")
        
        # If endpoint is provided but uses port 6006 (UI), convert to OTLP port 4317
        if phoenix_endpoint and ":6006" in phoenix_endpoint:
            phoenix_endpoint = phoenix_endpoint.replace(":6006", ":4317")
        elif not phoenix_endpoint:
            # Default to localhost OTLP gRPC endpoint
            phoenix_endpoint = "http://localhost:4317"

        # Register with Phoenix
        # Phoenix's register() function expects the OTLP gRPC endpoint (port 4317)
        _tracer_provider = register(
            project_name=project,
            endpoint=phoenix_endpoint,
            auto_instrument=auto_instrument,  # Auto-instruments LangChain if installed
        )

        # Add BatchSpanProcessor for production performance
        # Get the tracer provider (which register() sets as global)
        tracer_provider = trace.get_tracer_provider()
        
        if isinstance(tracer_provider, TracerProvider):
            # Create OTLP exporter for the endpoint
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            exporter = OTLPSpanExporter(
                endpoint=phoenix_endpoint,
            )
            
            # Create BatchSpanProcessor with recommended settings for production
            # max_queue_size: Maximum queue size (default: 2048)
            # export_timeout_millis: Export timeout in milliseconds (default: 30000)
            # schedule_delay_millis: Delay between batch exports (default: 5000)
            batch_processor = BatchSpanProcessor(
                span_exporter=exporter,
                max_queue_size=2048,  # Maximum number of spans to queue
                export_timeout_millis=30000,  # 30 seconds timeout
                schedule_delay_millis=5000,  # 5 seconds delay between batches
            )
            
            # Add BatchSpanProcessor (it will work alongside SimpleSpanProcessor if present)
            # BatchSpanProcessor is more efficient, so it will handle most of the work
            tracer_provider.add_span_processor(batch_processor)
            
            logger.info(f"Phoenix tracing initialized with BatchSpanProcessor: project={project}, endpoint={phoenix_endpoint}")
            logger.info("BatchSpanProcessor configured: max_queue_size=2048, export_timeout=30s, schedule_delay=5s")
        else:
            logger.warning("Tracer provider is not a TracerProvider instance, cannot configure BatchSpanProcessor")
            logger.info(f"Phoenix tracing initialized: project={project}, endpoint={phoenix_endpoint}")

        _is_initialized = True

        # If auto_instrument is False, manually instrument LangChain
        if not auto_instrument:
            _instrument_langchain()

        return True

    except ImportError as e:
        logger.warning(f"Phoenix packages not installed: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to initialize Phoenix tracing: {e}")
        return False


def _instrument_langchain():
    """Manually instrument LangChain if not auto-instrumented."""
    try:
        from openinference.instrumentation.langchain import LangChainInstrumentor

        LangChainInstrumentor().instrument()
        logger.info("LangChain instrumentation enabled")
    except ImportError:
        logger.warning("openinference-instrumentation-langchain not installed")
    except Exception as e:
        logger.error(f"Failed to instrument LangChain: {e}")


def get_tracer(name: str = __name__):
    """Get an OpenTelemetry tracer for custom spans."""
    try:
        from opentelemetry import trace
        return trace.get_tracer(name)
    except ImportError:
        return None


@contextmanager
def trace_span(name: str, attributes: Optional[dict] = None):
    """
    Context manager for creating custom trace spans.

    Usage:
        with trace_span("my_operation", {"user_id": "123"}) as span:
            # do work
            span.set_attribute("result", "success")
    """
    tracer = get_tracer()
    if tracer is None:
        yield None
        return

    with tracer.start_as_current_span(name) as span:
        if attributes:
            for key, value in attributes.items():
                span.set_attribute(key, value)
        yield span


def add_session_context(session_id: str, user_id: str):
    """Add session context to current span."""
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        if span:
            span.set_attribute("session.id", session_id)
            span.set_attribute("user.id", user_id)
    except Exception:
        pass


def add_agent_context(agent_id: str, agent_name: str = None):
    """Add agent context to current span."""
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        if span:
            span.set_attribute("agent.id", agent_id)
            if agent_name:
                span.set_attribute("agent.name", agent_name)
    except Exception:
        pass


def shutdown_tracing():
    """Gracefully shutdown tracing."""
    global _tracer_provider, _is_initialized

    if _tracer_provider:
        try:
            _tracer_provider.shutdown()
            logger.info("Phoenix tracing shutdown complete")
        except Exception as e:
            logger.error(f"Error shutting down Phoenix tracing: {e}")

    _is_initialized = False
    _tracer_provider = None
