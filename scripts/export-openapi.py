#!/usr/bin/env python3
"""
Export OpenAPI schemas from FastAPI services.

This script generates OpenAPI JSON schemas for all FastAPI services
and saves them to the docs/api/openapi/ directory.
"""

import json
import sys
from pathlib import Path

# Add services to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "services" / "rag" / "src"))

def export_rag_service_schema():
    """Export OpenAPI schema from RAG service."""
    try:
        from api.main import app
        schema = app.openapi()
        return schema
    except Exception as e:
        print(f"Error exporting RAG service schema: {e}")
        return None


def export_websocket_service_schema():
    """Export OpenAPI schema from WebSocket service."""
    try:
        sys.path.insert(0, str(project_root / "services" / "websocket" / "src"))
        from main import app
        schema = app.openapi()
        return schema
    except Exception as e:
        print(f"Error exporting WebSocket service schema: {e}")
        return None


def main():
    output_dir = project_root / "docs" / "api" / "openapi"
    output_dir.mkdir(parents=True, exist_ok=True)

    services = {
        "rag-service": export_rag_service_schema,
        # "websocket-service": export_websocket_service_schema,
    }

    for service_name, export_func in services.items():
        print(f"Exporting {service_name} OpenAPI schema...")
        schema = export_func()
        if schema:
            output_file = output_dir / f"{service_name}-openapi.json"
            with open(output_file, "w") as f:
                json.dump(schema, f, indent=2)
            print(f"  ✅ Saved to {output_file}")
        else:
            print(f"  ❌ Failed to export {service_name}")

    print("\nDone!")


if __name__ == "__main__":
    main()
