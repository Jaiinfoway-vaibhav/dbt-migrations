-- Insurance Claims Table
-- Stores claim data for processing and settlement

CREATE TABLE IF NOT EXISTS insurance_claims (
    claim_id VARCHAR(255) PRIMARY KEY,
    policy_number VARCHAR(255) NOT NULL,
    customer_name VARCHAR(255) NOT NULL,
    customer_email VARCHAR(255) NOT NULL,
    phone_number VARCHAR(255),
    incident_date TIMESTAMP NOT NULL,
    incident_location TEXT,
    description TEXT,
    device_type VARCHAR(255),
    device_make_model VARCHAR(255),
    device_serial VARCHAR(255),
    purchase_date DATE,
    claim_amount DECIMAL(10, 2),
    status VARCHAR(50) DEFAULT 'pending',  -- pending, processing, approved, rejected, settled
    decision VARCHAR(50),  -- APPROVE, REJECT, NEEDS_INFO
    decision_reason TEXT,
    processed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'  -- documents, verification details, etc.
);

CREATE INDEX IF NOT EXISTS idx_claims_status ON insurance_claims(status);
CREATE INDEX IF NOT EXISTS idx_claims_policy_number ON insurance_claims(policy_number);
CREATE INDEX IF NOT EXISTS idx_claims_created_at ON insurance_claims(created_at);
CREATE INDEX IF NOT EXISTS idx_claims_claim_amount ON insurance_claims(claim_amount);

