"""
Sentry Error Tracking Configuration for Intellibooks Studio.

This module provides unified Sentry setup across all Python services.
"""

import os
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

# Global flag to track initialization
_sentry_initialized = False


def init_sentry(
    service_name: str,
    dsn: Optional[str] = None,
    environment: Optional[str] = None,
    release: Optional[str] = None,
    sample_rate: float = 1.0,
    traces_sample_rate: float = 0.1,
    profiles_sample_rate: float = 0.1,
    enable_fastapi: bool = True,
    extra_integrations: Optional[list] = None,
) -> bool:
    """
    Initialize Sentry for a service.

    Args:
        service_name: Name of the service (e.g., 'rag-service', 'websocket-service')
        dsn: Sentry DSN. If not provided, reads from SENTRY_DSN env var
        environment: Deployment environment (dev/staging/production)
        release: Release version. If not provided, reads from RELEASE_VERSION env var
        sample_rate: Error event sample rate (0.0 to 1.0)
        traces_sample_rate: Performance traces sample rate (0.0 to 1.0)
        profiles_sample_rate: Profiling sample rate (0.0 to 1.0)
        enable_fastapi: Whether to enable FastAPI integration
        extra_integrations: Additional Sentry integrations to enable

    Returns:
        True if Sentry was initialized successfully, False otherwise
    """
    global _sentry_initialized

    if _sentry_initialized:
        logger.debug("Sentry already initialized, skipping")
        return True

    # Get DSN from parameter or environment
    sentry_dsn = dsn or os.getenv("SENTRY_DSN")

    if not sentry_dsn:
        logger.info(f"Sentry DSN not configured for {service_name}. Error tracking disabled.")
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.logging import LoggingIntegration
        from sentry_sdk.integrations.asyncio import AsyncioIntegration

        # Build integrations list
        integrations = [
            LoggingIntegration(
                level=logging.INFO,  # Capture info and above as breadcrumbs
                event_level=logging.ERROR,  # Send errors and above as events
            ),
            AsyncioIntegration(),
        ]

        # Add FastAPI integration if enabled
        if enable_fastapi:
            try:
                from sentry_sdk.integrations.fastapi import FastApiIntegration
                from sentry_sdk.integrations.starlette import StarletteIntegration
                integrations.extend([
                    FastApiIntegration(transaction_style="endpoint"),
                    StarletteIntegration(transaction_style="endpoint"),
                ])
            except ImportError:
                logger.warning("FastAPI integration not available")

        # Add SQLAlchemy integration if available
        try:
            from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
            integrations.append(SqlalchemyIntegration())
        except ImportError:
            pass

        # Add Redis integration if available
        try:
            from sentry_sdk.integrations.redis import RedisIntegration
            integrations.append(RedisIntegration())
        except ImportError:
            pass

        # Add httpx integration if available
        try:
            from sentry_sdk.integrations.httpx import HttpxIntegration
            integrations.append(HttpxIntegration())
        except ImportError:
            pass

        # Add any extra integrations
        if extra_integrations:
            integrations.extend(extra_integrations)

        # Determine environment
        env = environment or os.getenv("ENVIRONMENT", "development")
        rel = release or os.getenv("RELEASE_VERSION", "1.0.0")

        # Initialize Sentry
        sentry_sdk.init(
            dsn=sentry_dsn,
            environment=env,
            release=f"{service_name}@{rel}",
            sample_rate=sample_rate,
            traces_sample_rate=traces_sample_rate,
            profiles_sample_rate=profiles_sample_rate,
            integrations=integrations,
            # Performance monitoring settings
            enable_tracing=True,
            # Additional settings
            attach_stacktrace=True,
            send_default_pii=False,  # Don't send PII by default
            max_breadcrumbs=50,
            # Filter sensitive data
            before_send=_before_send,
            before_send_transaction=_before_send_transaction,
        )

        # Set service tags
        sentry_sdk.set_tag("service", service_name)
        sentry_sdk.set_tag("environment", env)

        _sentry_initialized = True
        logger.info(f"✅ Sentry initialized for {service_name} (env: {env})")
        return True

    except ImportError:
        logger.warning("Sentry SDK not installed. Run: pip install sentry-sdk[fastapi]")
        return False
    except Exception as e:
        logger.error(f"Failed to initialize Sentry: {e}")
        return False


def _before_send(event: Dict[str, Any], hint: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Filter events before sending to Sentry.
    Used to scrub sensitive data and filter noise.
    """
    # Filter out specific exceptions that are too noisy
    if "exc_info" in hint:
        exc_type, exc_value, _ = hint["exc_info"]

        # Skip connection errors that are expected during startup
        if exc_type.__name__ in ["ConnectionRefusedError", "ConnectionResetError"]:
            return None

        # Skip HTTP 4xx errors (client errors)
        if hasattr(exc_value, "status_code"):
            if 400 <= exc_value.status_code < 500:
                return None

    # Scrub sensitive data from request headers
    if "request" in event:
        headers = event["request"].get("headers", {})
        sensitive_headers = ["authorization", "cookie", "x-api-key", "api-key"]
        for header in sensitive_headers:
            if header in headers:
                headers[header] = "[Filtered]"

    return event


def _before_send_transaction(
    event: Dict[str, Any], hint: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """
    Filter transactions before sending to Sentry.
    Used to reduce noise from health checks and static files.
    """
    transaction_name = event.get("transaction", "")

    # Skip health check endpoints
    if any(
        path in transaction_name
        for path in ["/health", "/ready", "/live", "/metrics", "/_next/"]
    ):
        return None

    return event


def capture_exception(
    exception: Exception,
    extra: Optional[Dict[str, Any]] = None,
    tags: Optional[Dict[str, str]] = None,
    level: str = "error",
) -> Optional[str]:
    """
    Capture an exception and send to Sentry.

    Args:
        exception: The exception to capture
        extra: Additional context data
        tags: Tags to add to the event
        level: Severity level (error, warning, info)

    Returns:
        Event ID if captured, None otherwise
    """
    if not _sentry_initialized:
        logger.error(f"Exception (Sentry not initialized): {exception}")
        return None

    try:
        import sentry_sdk

        with sentry_sdk.push_scope() as scope:
            if extra:
                for key, value in extra.items():
                    scope.set_extra(key, value)
            if tags:
                for key, value in tags.items():
                    scope.set_tag(key, value)
            scope.level = level

            return sentry_sdk.capture_exception(exception)
    except Exception as e:
        logger.error(f"Failed to capture exception in Sentry: {e}")
        return None


def capture_message(
    message: str,
    level: str = "info",
    extra: Optional[Dict[str, Any]] = None,
    tags: Optional[Dict[str, str]] = None,
) -> Optional[str]:
    """
    Capture a message and send to Sentry.

    Args:
        message: The message to capture
        level: Severity level (error, warning, info, debug)
        extra: Additional context data
        tags: Tags to add to the event

    Returns:
        Event ID if captured, None otherwise
    """
    if not _sentry_initialized:
        logger.info(f"Message (Sentry not initialized): {message}")
        return None

    try:
        import sentry_sdk

        with sentry_sdk.push_scope() as scope:
            if extra:
                for key, value in extra.items():
                    scope.set_extra(key, value)
            if tags:
                for key, value in tags.items():
                    scope.set_tag(key, value)

            return sentry_sdk.capture_message(message, level=level)
    except Exception as e:
        logger.error(f"Failed to capture message in Sentry: {e}")
        return None


def set_user(user_id: str, email: Optional[str] = None, username: Optional[str] = None):
    """Set user context for Sentry events."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        sentry_sdk.set_user({
            "id": user_id,
            "email": email,
            "username": username,
        })
    except Exception:
        pass


def set_context(name: str, data: Dict[str, Any]):
    """Set additional context for Sentry events."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        sentry_sdk.set_context(name, data)
    except Exception:
        pass


def add_breadcrumb(
    message: str,
    category: str = "default",
    level: str = "info",
    data: Optional[Dict[str, Any]] = None,
):
    """Add a breadcrumb for debugging."""
    if not _sentry_initialized:
        return

    try:
        import sentry_sdk
        sentry_sdk.add_breadcrumb(
            message=message,
            category=category,
            level=level,
            data=data,
        )
    except Exception:
        pass
