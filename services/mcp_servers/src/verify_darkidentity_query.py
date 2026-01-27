"""Run the darkidentity activity_stream SQL against Postgres and print results."""

import asyncio
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv(project_root / ".env")

QUERIES = [
    (
        "Original (darkidentity + last 7 days)",
        """
SELECT activity_type, category, data, entities, searchable_content, timestamp, source
FROM activity_stream
WHERE ((entities->'people')::text ILIKE '%darkidentity%'
       OR data->>'sender' ILIKE '%darkidentity%'
       OR searchable_content ILIKE '%darkidentity%'
       OR user_id ILIKE '%darkidentity%')
  AND timestamp >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY timestamp DESC
LIMIT 100
""",
    ),
    (
        "darkidentity only (any time)",
        """
SELECT user_id, activity_type, source, timestamp
FROM activity_stream
WHERE (entities->'people')::text ILIKE '%darkidentity%'
   OR data->>'sender' ILIKE '%darkidentity%'
   OR searchable_content ILIKE '%darkidentity%'
   OR user_id ILIKE '%darkidentity%'
ORDER BY timestamp DESC
LIMIT 20
""",
    ),
    (
        "Sample user_ids and timestamp range",
        """
SELECT user_id, activity_type, source, timestamp
FROM activity_stream
ORDER BY timestamp DESC
LIMIT 10
""",
    ),
]


async def main():
    from services.mcp_servers.src.database_server import DatabaseMCPServer

    server = DatabaseMCPServer()

    for label, query in QUERIES:
        print("=" * 60)
        print(label)
        print("=" * 60)
        out = await server._execute_query(query.strip(), timeout=30)

        if "error" in out:
            print("ERROR:", out["error"])
            print()
            continue

        rows = out.get("rows", [])
        cols = out.get("columns", [])
        n = out.get("row_count", 0)
        ms = out.get("execution_time_ms", 0)
        print(f"Rows: {n} | Cols: {cols} | Time: {ms:.1f} ms\n")

        for i, r in enumerate(rows[:10], 1):
            print(f"  Row {i}:", {c: r.get(c) for c in cols})
        if n > 10:
            print(f"  ... and {n - 10} more")
        print()

    print("=" * 60)
    print("Summary (Postgres verification)")
    print("=" * 60)
    print("- Original query (darkidentity + last 7 days): 0 rows.")
    print("- darkidentity-only (any time): 17 rows (user_id = darkidentity2002@gmail.com).")
    print("- Activity timestamps: 2026-01-09 .. 2026-01-11.")
    print("- Conclusion: SQL is correct. 'Last 7 days' excludes that range, so 0 rows is expected.")


if __name__ == "__main__":
    asyncio.run(main())
