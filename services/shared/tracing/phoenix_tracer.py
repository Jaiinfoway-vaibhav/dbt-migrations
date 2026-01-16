"""Phoenix/Arize tracing initialization and utilities."""

import os
import logging
from typing import Optional, Dict, Any
from contextlib import contextmanager
from datetime import datetime

logger = logging.getLogger(__name__)

# Global tracer provider
_tracer_provider = None
_is_initialized = False

# Global log provider and handler
_log_provider = None
_phoenix_log_handler = None
_logging_initialized = False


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
    # Also check PHOENIX_LOGGING_ENABLED as an alias for PHOENIX_ENABLED
    phoenix_enabled = (
        os.getenv("PHOENIX_ENABLED", "false").lower() in ("true", "1", "yes") or
        os.getenv("PHOENIX_LOGGING_ENABLED", "false").lower() in ("true", "1", "yes")
    )
    if not phoenix_enabled:
        logger.info("Phoenix tracing disabled (PHOENIX_ENABLED or PHOENIX_LOGGING_ENABLED != true)")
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


# ============ Logging Integration ============

class PhoenixLoggingHandler(logging.Handler):
    """
    Custom logging handler that sends logs to Phoenix via OpenTelemetry Logs API.
    Also attaches logs as events to current span for trace correlation.
    """
    
    def __init__(self, log_exporter, level=logging.NOTSET):
        super().__init__(level)
        self.log_exporter = log_exporter
        self.service_name = os.getenv("SERVICE_NAME", "intellibooks-studio")
        self.environment = os.getenv("ENVIRONMENT", os.getenv("ENV", "development"))
    
    def emit(self, record: logging.LogRecord):
        """Emit a log record to Phoenix."""
        try:
            from opentelemetry import trace
            try:
                from opentelemetry.sdk._logs import LogRecord as OTLPLogRecord
            except ImportError:
                # Fallback for different OpenTelemetry versions
                from opentelemetry.sdk._logs._internal import LogRecord as OTLPLogRecord
            
            # Get current span context for correlation
            span = trace.get_current_span()
            span_context = None
            trace_id = None
            span_id = None
            
            if span and span.is_recording():
                span_context = span.get_span_context()
                if span_context:
                    trace_id = format(span_context.trace_id, '032x')
                    span_id = format(span_context.span_id, '016x')
            
            # Convert log record to OTLP format
            # LogRecord body should be a string
            log_body = record.getMessage()
            
            # Create OTLP log record
            # Note: OTLPLogRecord body can be a string or AnyValue
            otlp_log_record = OTLPLogRecord(
                timestamp=int(record.created * 1_000_000_000),  # Convert to nanoseconds
                severity_number=self._get_severity_number(record.levelno),
                severity_text=record.levelname,
                body=log_body,  # String message
                attributes={
                    "log.level": record.levelname.lower(),
                    "log.logger": record.name,
                    "service.name": self.service_name,
                    "environment": self.environment,
                    "code.filepath": record.pathname,
                    "code.function": record.funcName,
                    "code.lineno": record.lineno,
                }
            )
            
            # Add trace context if available
            if trace_id:
                otlp_log_record.attributes["trace_id"] = trace_id
            if span_id:
                otlp_log_record.attributes["span_id"] = span_id
            
            # Add exception info if present
            if record.exc_info:
                import traceback
                exc_type, exc_value, exc_traceback = record.exc_info
                otlp_log_record.attributes["exception.type"] = exc_type.__name__ if exc_type else None
                otlp_log_record.attributes["exception.message"] = str(exc_value) if exc_value else None
                otlp_log_record.attributes["exception.stacktrace"] = ''.join(
                    traceback.format_exception(exc_type, exc_value, exc_traceback)
                )
            
            # Export log record
            if self.log_exporter:
                try:
                    self.log_exporter.export([otlp_log_record])
                except Exception as e:
                    # Silently fail to avoid log loops
                    pass
            
            # Also add as event to current span for correlation
            if span and span.is_recording():
                try:
                    span.add_event(
                        name=f"log.{record.levelname.lower()}",
                        attributes={
                            "log.message": record.getMessage(),
                            "log.logger": record.name,
                            "log.level": record.levelname,
                        }
                    )
                except Exception:
                    pass  # Silently fail if span doesn't support events
                    
        except Exception as e:
            # Silently fail to avoid log loops - don't log errors from the log handler
            pass
    
    def _get_severity_number(self, levelno: int) -> int:
        """Convert Python log level to OpenTelemetry severity number."""
        # OpenTelemetry severity numbers:
        # TRACE = 1-4, DEBUG = 5-8, INFO = 9-12, WARN = 13-16, ERROR = 17-20, FATAL = 21-24
        if levelno >= logging.CRITICAL:
            return 21
        elif levelno >= logging.ERROR:
            return 17
        elif levelno >= logging.WARNING:
            return 13
        elif levelno >= logging.INFO:
            return 9
        elif levelno >= logging.DEBUG:
            return 5
        else:
            return 1


def init_phoenix_logging(
    endpoint: Optional[str] = None,
    log_level: Optional[str] = None,
    batch_size: int = 512,
    export_timeout: int = 30,
) -> bool:
    """
    Initialize Phoenix logging integration.
    
    Args:
        endpoint: Phoenix OTLP endpoint (default: from env or 'http://localhost:4317')
        log_level: Minimum log level (default: from env or 'INFO')
        batch_size: Batch size for log export (default: 512)
        export_timeout: Export timeout in seconds (default: 30)
    
    Returns:
        True if initialization succeeded, False otherwise
    """
    global _log_provider, _phoenix_log_handler, _logging_initialized
    
    if _logging_initialized:
        logger.debug("Phoenix logging already initialized")
        return True
    
    # Check if logging is enabled
    if not os.getenv("PHOENIX_LOGGING_ENABLED", "true").lower() in ("true", "1", "yes"):
        logger.info("Phoenix logging disabled (PHOENIX_LOGGING_ENABLED != true)")
        return False
    
    # Check if Phoenix tracing is initialized (required for logging)
    if not _is_initialized:
        logger.warning("Phoenix tracing must be initialized before logging. Call init_phoenix_tracing() first.")
        return False
    
    try:
        from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler as OTLPLoggingHandler
        from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
        from opentelemetry._logs import set_logger_provider
        try:
            # Try the standard import path
            from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
        except ImportError:
            # Fallback to alternative import path
            from opentelemetry.exporter.otlp.proto.grpc.log_exporter import OTLPLogExporter
        
        # Get endpoint - use same endpoint as tracing
        phoenix_endpoint = endpoint or os.getenv("PHOENIX_ENDPOINT")
        if phoenix_endpoint and ":6006" in phoenix_endpoint:
            phoenix_endpoint = phoenix_endpoint.replace(":6006", ":4317")
        elif not phoenix_endpoint:
            phoenix_endpoint = "http://localhost:4317"
        
        # Create log exporter
        log_exporter = OTLPLogExporter(
            endpoint=phoenix_endpoint,
            insecure=True,  # For local development
        )
        
        # Create logger provider
        _log_provider = LoggerProvider()
        set_logger_provider(_log_provider)
        
        # Create batch processor
        batch_processor = BatchLogRecordProcessor(
            log_exporter,
            max_queue_size=batch_size,
            export_timeout_millis=export_timeout * 1000,
            schedule_delay_millis=5000,  # 5 seconds delay between batches
        )
        
        _log_provider.add_log_record_processor(batch_processor)
        
        # Create custom handler
        _phoenix_log_handler = PhoenixLoggingHandler(log_exporter)
        
        # Set log level
        level_str = log_level or os.getenv("PHOENIX_LOG_LEVEL", "INFO")
        level = getattr(logging, level_str.upper(), logging.INFO)
        _phoenix_log_handler.setLevel(level)
        
        # Add handler to root logger
        # Don't change root logger level - let existing configuration handle that
        # The handler will filter based on its own level
        root_logger = logging.getLogger()
        root_logger.addHandler(_phoenix_log_handler)
        
        _logging_initialized = True
        logger.info(f"Phoenix logging initialized: endpoint={phoenix_endpoint}, level={level_str}, batch_size={batch_size}")
        
        return True
        
    except ImportError as e:
        logger.warning(f"Phoenix logging packages not installed: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to initialize Phoenix logging: {e}")
        return False


def get_phoenix_log_handler() -> Optional[PhoenixLoggingHandler]:
    """Get the configured Phoenix log handler."""
    return _phoenix_log_handler


def add_log_to_span(message: str, level: str = "info", attributes: Optional[Dict[str, Any]] = None):
    """
    Add a log message as an event to the current span.
    
    Args:
        message: Log message
        level: Log level (debug, info, warning, error)
        attributes: Additional attributes to add
    """
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        if span and span.is_recording():
            event_attributes = {
                "log.message": message,
                "log.level": level,
            }
            if attributes:
                event_attributes.update(attributes)
            span.add_event(f"log.{level}", attributes=event_attributes)
    except Exception:
        pass  # Silently fail if span not available


def shutdown_logging():
    """Gracefully shutdown logging."""
    global _log_provider, _phoenix_log_handler, _logging_initialized
    
    if _phoenix_log_handler:
        try:
            root_logger = logging.getLogger()
            root_logger.removeHandler(_phoenix_log_handler)
        except Exception:
            pass
    
    if _log_provider:
        try:
            _log_provider.shutdown()
            logger.info("Phoenix logging shutdown complete")
        except Exception as e:
            logger.error(f"Error shutting down Phoenix logging: {e}")
    
    _logging_initialized = False
    _log_provider = None
    _phoenix_log_handler = None
