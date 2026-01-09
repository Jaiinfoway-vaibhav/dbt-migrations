"""
Seed insurance claims data for testing.
Generates randomized claim data with various statuses and amounts.
"""

import asyncio
import json
import random
import logging
from datetime import datetime, timedelta
from typing import Dict, Any
from uuid import uuid4

import asyncpg
from dotenv import load_dotenv
import os
from pathlib import Path

# Try to use shared database connection pool
try:
    from intellibooks_db.database import get_db_pool
    USE_SHARED_POOL = True
except ImportError:
    USE_SHARED_POOL = False

# Load .env file
env_path = Path(__file__).parent.parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Sample data for randomization
FIRST_NAMES = [
    "John", "Jane", "Bob", "Alice", "Charlie", "Diana", "Eve", "Frank",
    "Grace", "Henry", "Ivy", "Jack", "Kate", "Liam", "Mia", "Noah",
    "Olivia", "Paul", "Quinn", "Rachel", "Sam", "Tina", "Uma", "Victor",
    "Wendy", "Xavier", "Yara", "Zoe"
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Wilson",
    "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee",
    "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis",
    "Robinson", "Walker", "Young", "Allen", "King", "Wright", "Scott"
]

DEVICE_TYPES = ["iPhone", "Samsung", "iPad", "Google Pixel", "OnePlus", "Xiaomi", "Huawei"]
DEVICE_MODELS = {
    "iPhone": ["iPhone 15 Pro", "iPhone 15", "iPhone 14 Pro", "iPhone 14", "iPhone 13 Pro", "iPhone 13"],
    "Samsung": ["Galaxy S24", "Galaxy S23", "Galaxy S22", "Galaxy Note 20", "Galaxy A54"],
    "iPad": ["iPad Pro 12.9", "iPad Pro 11", "iPad Air", "iPad Mini"],
    "Google Pixel": ["Pixel 8 Pro", "Pixel 8", "Pixel 7 Pro", "Pixel 7"],
    "OnePlus": ["OnePlus 12", "OnePlus 11", "OnePlus 10 Pro"],
    "Xiaomi": ["Mi 14", "Mi 13 Pro", "Redmi Note 13"],
    "Huawei": ["P60 Pro", "Mate 50 Pro", "Nova 12"]
}

INCIDENT_DESCRIPTIONS = [
    "Screen cracked after drop",
    "Water damage from rain",
    "Battery failure",
    "Camera lens shattered",
    "Back panel cracked",
    "Display not working",
    "Charging port damaged",
    "Speaker malfunction",
    "Touch screen unresponsive",
    "Device won't power on",
    "Water damage from pool",
    "Screen burn-in",
    "Button not working",
    "Microphone not working",
    "Device overheating"
]

LOCATIONS = [
    "New York, NY", "Los Angeles, CA", "Chicago, IL", "Houston, TX",
    "Phoenix, AZ", "Philadelphia, PA", "San Antonio, TX", "San Diego, CA",
    "Dallas, TX", "San Jose, CA", "Austin, TX", "Jacksonville, FL",
    "Fort Worth, TX", "Columbus, OH", "Charlotte, NC", "San Francisco, CA",
    "Indianapolis, IN", "Seattle, WA", "Denver, CO", "Boston, MA"
]

POLICY_NUMBERS = [
    "POL-2024-001", "POL-2024-002", "POL-2024-003", "POL-2024-004",
    "POL-2024-005", "POL-2024-006", "POL-2024-007", "POL-2024-008",
    "POL-2024-009", "POL-2024-010", "POL-2023-101", "POL-2023-102",
    "POL-2023-103", "POL-2023-104", "POL-2023-105"
]

STATUSES = ["pending", "processing", "approved", "rejected", "settled"]
DECISIONS = ["APPROVE", "REJECT", "NEEDS_INFO", None]


def generate_random_claim(claim_id: str = None) -> Dict[str, Any]:
    """Generate a single randomized claim."""
    if claim_id is None:
        claim_id = f"CLM-{uuid4().hex[:8].upper()}"
    
    first_name = random.choice(FIRST_NAMES)
    last_name = random.choice(LAST_NAMES)
    customer_name = f"{first_name} {last_name}"
    customer_email = f"{first_name.lower()}.{last_name.lower()}@example.com"
    phone_number = f"{random.randint(200, 999)}-{random.randint(100, 999)}-{random.randint(1000, 9999)}"
    
    device_type = random.choice(DEVICE_TYPES)
    device_model = random.choice(DEVICE_MODELS[device_type])
    device_serial = f"SN{random.randint(100000, 999999)}"
    
    # Random dates within last 6 months
    days_ago = random.randint(0, 180)
    incident_date = datetime.now() - timedelta(days=days_ago)
    purchase_date = incident_date - timedelta(days=random.randint(30, 365))
    
    # Random claim amount (some high-value, some low-value)
    if random.random() < 0.3:  # 30% high-value claims
        claim_amount = round(random.uniform(300, 1200), 2)
    else:
        claim_amount = round(random.uniform(50, 299), 2)
    
    # Random status (weighted towards pending)
    status_weights = [0.5, 0.2, 0.1, 0.1, 0.1]  # pending, processing, approved, rejected, settled
    status = random.choices(STATUSES, weights=status_weights)[0]
    
    # Decision based on status
    decision = None
    decision_reason = None
    processed_at = None
    
    if status in ["approved", "rejected", "settled"]:
        if status == "approved":
            decision = "APPROVE"
            decision_reason = "Policy verified and ownership confirmed. Claim approved."
        elif status == "rejected":
            decision = "REJECT"
            decision_reason = random.choice([
                "Policy not found or inactive.",
                "Ownership verification failed.",
                "Incident outside coverage period.",
                "Device information does not match policy."
            ])
        processed_at = incident_date + timedelta(days=random.randint(1, 30))
    elif status == "processing":
        decision = "NEEDS_INFO"
        decision_reason = "Additional documentation required."
    
    policy_number = random.choice(POLICY_NUMBERS)
    incident_location = random.choice(LOCATIONS)
    description = random.choice(INCIDENT_DESCRIPTIONS)
    
    return {
        "claim_id": claim_id,
        "policy_number": policy_number,
        "customer_name": customer_name,
        "customer_email": customer_email,
        "phone_number": phone_number,
        "incident_date": incident_date,
        "incident_location": incident_location,
        "description": description,
        "device_type": device_type,
        "device_make_model": device_model,
        "device_serial": device_serial,
        "purchase_date": purchase_date.date(),
        "claim_amount": claim_amount,
        "status": status,
        "decision": decision,
        "decision_reason": decision_reason,
        "processed_at": processed_at,
        "created_at": incident_date - timedelta(days=random.randint(0, 5)),
        "metadata": {
            "source": "seeded",
            "seed_timestamp": datetime.now().isoformat()
        }
    }


async def clear_claims(conn: asyncpg.Connection) -> int:
    """Clear all seeded claims from the database."""
    result = await conn.execute("DELETE FROM insurance_claims WHERE metadata->>'source' = 'seeded'")
    return int(result.split()[-1]) if result else 0


async def _get_connection():
    """Get a database connection, using shared pool if available."""
    if USE_SHARED_POOL:
        pool = await get_db_pool()
        if pool:
            return await pool.acquire()
    
    # Fallback to direct connection
    database_url = os.getenv("POSTGRES_URL") or os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("POSTGRES_URL or DATABASE_URL environment variable must be set")
    
    # Fix postgres:// to postgresql:// for asyncpg
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    
    return await asyncpg.connect(database_url)


async def _release_connection(conn: asyncpg.Connection):
    """Release a database connection."""
    if USE_SHARED_POOL:
        pool = await get_db_pool()
        if pool:
            await pool.release(conn)
            return
    
    # Fallback: close direct connection
    await conn.close()


async def seed_claims(count: int = 20, clear_existing: bool = True) -> Dict[str, Any]:
    """Seed the database with randomized insurance claims."""
    conn = await _get_connection()
    
    try:
        deleted_count = 0
        if clear_existing:
            deleted_count = await clear_claims(conn)
            logger.info(f"Cleared {deleted_count} existing seeded claims")
        
        # Generate claims
        claims = [generate_random_claim() for _ in range(count)]
        
        # Insert claims
        inserted_count = 0
        for claim in claims:
            try:
                await conn.execute("""
                    INSERT INTO insurance_claims (
                        claim_id, policy_number, customer_name, customer_email,
                        phone_number, incident_date, incident_location, description,
                        device_type, device_make_model, device_serial, purchase_date,
                        claim_amount, status, decision, decision_reason, processed_at,
                        created_at, metadata
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
                    ON CONFLICT (claim_id) DO UPDATE SET
                        policy_number = EXCLUDED.policy_number,
                        customer_name = EXCLUDED.customer_name,
                        customer_email = EXCLUDED.customer_email,
                        phone_number = EXCLUDED.phone_number,
                        incident_date = EXCLUDED.incident_date,
                        incident_location = EXCLUDED.incident_location,
                        description = EXCLUDED.description,
                        device_type = EXCLUDED.device_type,
                        device_make_model = EXCLUDED.device_make_model,
                        device_serial = EXCLUDED.device_serial,
                        purchase_date = EXCLUDED.purchase_date,
                        claim_amount = EXCLUDED.claim_amount,
                        status = EXCLUDED.status,
                        decision = EXCLUDED.decision,
                        decision_reason = EXCLUDED.decision_reason,
                        processed_at = EXCLUDED.processed_at,
                        metadata = EXCLUDED.metadata
                """,
                    claim["claim_id"],
                    claim["policy_number"],
                    claim["customer_name"],
                    claim["customer_email"],
                    claim["phone_number"],
                    claim["incident_date"],
                    claim["incident_location"],
                    claim["description"],
                    claim["device_type"],
                    claim["device_make_model"],
                    claim["device_serial"],
                    claim["purchase_date"],
                    claim["claim_amount"],
                    claim["status"],
                    claim["decision"],
                    claim["decision_reason"],
                    claim["processed_at"],
                    claim["created_at"],
                    json.dumps(claim["metadata"]) if isinstance(claim["metadata"], dict) else claim["metadata"]
                )
                inserted_count += 1
            except Exception as e:
                logger.error(f"Failed to insert claim {claim['claim_id']}: {e}")
        
        logger.info(f"Seeded {inserted_count} claims successfully")
        
        return {
            "success": True,
            "deleted": deleted_count,
            "inserted": inserted_count,
            "total": inserted_count
        }
    
    finally:
        await _release_connection(conn)


if __name__ == "__main__":
    import json
    result = asyncio.run(seed_claims(count=20, clear_existing=True))
    print(json.dumps(result, indent=2, default=str))

