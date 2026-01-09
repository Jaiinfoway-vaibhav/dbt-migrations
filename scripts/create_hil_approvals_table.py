#!/usr/bin/env python3
"""
Create hil_approvals table if it doesn't exist.
"""

import asyncio
import sys
from pathlib import Path

# Add services to path
services_path = Path(__file__).parent.parent / "services"
if str(services_path) not in sys.path:
    sys.path.insert(0, str(services_path))


async def create_hil_approvals_table():
    """Create hil_approvals table."""
    try:
        from intellibooks_db.database import get_db_pool
        
        pool = await get_db_pool()
        if not pool:
            print("[ERROR] Database connection pool not available")
            return False
        
        async with pool.acquire() as conn:
            # Create table
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS hil_approvals (
                    approval_id VARCHAR(255) PRIMARY KEY,
                    agent_id VARCHAR(255) NOT NULL,
                    user_id VARCHAR(255) NOT NULL,
                    session_id VARCHAR(255) NOT NULL,
                    tool_name VARCHAR(255) NOT NULL,
                    tool_arguments JSONB NOT NULL DEFAULT '{}',
                    status VARCHAR(50) NOT NULL DEFAULT 'pending',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    responded_at TIMESTAMP WITH TIME ZONE,
                    timeout_seconds INTEGER DEFAULT 300,
                    expires_at TIMESTAMP WITH TIME ZONE,
                    metadata JSONB DEFAULT '{}',
                    response_metadata JSONB DEFAULT '{}'
                )
            """)
            
            # Create indexes
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_hil_approvals_agent_id ON hil_approvals(agent_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_hil_approvals_user_id ON hil_approvals(user_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_hil_approvals_session_id ON hil_approvals(session_id)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_hil_approvals_status ON hil_approvals(status)
            """)
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_hil_approvals_expires_at ON hil_approvals(expires_at)
            """)
            
            print("[OK] hil_approvals table and indexes created successfully!")
            return True
    
    except ImportError as e:
        print(f"[ERROR] Failed to import database module: {e}")
        print("   Make sure you're running this from the project root with the virtual environment activated")
        return False
    except Exception as e:
        error_msg = str(e).lower()
        if 'already exists' in error_msg or 'duplicate' in error_msg:
            print("[OK] hil_approvals table already exists")
            return True
        else:
            print(f"[ERROR] Failed to create table: {e}")
            import traceback
            traceback.print_exc()
            return False


if __name__ == "__main__":
    success = asyncio.run(create_hil_approvals_table())
    sys.exit(0 if success else 1)

