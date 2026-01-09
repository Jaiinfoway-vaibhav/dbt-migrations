#!/usr/bin/env python3
"""
Create insurance_claims table using the shared database connection.
"""

import asyncio
import sys
from pathlib import Path

# Add services to path
services_path = Path(__file__).parent.parent / "services"
if str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))

async def create_claims_table():
    """Create the insurance_claims table."""
    try:
        from intellibooks_db.database import get_db_pool
        
        pool = await get_db_pool()
        if not pool:
            print("[ERROR] Database connection pool not available")
            return False
        
        async with pool.acquire() as conn:
            # Read the migration file
            migration_path = Path(__file__).parent.parent / "infrastructure" / "docker" / "init-scripts" / "06_claims_schema.sql"
            if not migration_path.exists():
                print(f"[ERROR] Migration file not found: {migration_path}")
                return False
            
            migration_sql = migration_path.read_text()
            
            try:
                await conn.execute(migration_sql)
                print("[OK] Insurance claims table created successfully!")
                return True
            except Exception as e:
                error_msg = str(e).lower()
                if 'already exists' in error_msg or 'duplicate' in error_msg:
                    print("[OK] Insurance claims table already exists")
                    return True
                else:
                    print(f"[ERROR] Error creating table: {e}")
                    raise
    
    except ImportError as e:
        print(f"[ERROR] Failed to import database module: {e}")
        print("   Make sure you're running this from the project root with the virtual environment activated")
        return False
    except Exception as e:
        print(f"[ERROR] Failed to create table: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = asyncio.run(create_claims_table())
    sys.exit(0 if success else 1)

