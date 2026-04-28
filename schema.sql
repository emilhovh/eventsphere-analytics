CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Users
CREATE TABLE users (
    user_id SERIAL PRIMARY KEY,
    user_uuid UUID DEFAULT uuid_generate_v4() UNIQUE NOT NULL,
    signup_date TIMESTAMPTZ NOT NULL,
    acquisition_channel VARCHAR(50),
    country VARCHAR(60),
    subscription_tier VARCHAR(20) DEFAULT 'free',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- User Events
CREATE TABLE user_events (
    event_id BIGSERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(user_id) ON DELETE CASCADE,
    event_timestamp TIMESTAMPTZ NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    session_id UUID,
    device_type VARCHAR(20),
    os VARCHAR(30),
    country VARCHAR(60),
    event_properties JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX idc_user_events_user_id ON user_events(user_id);
CREATE INDEX idc_user_events_event_timestamp ON user_events(event_timestamp);
CREATE INDEX idc_user_events_event_type ON user_events(event_type);
CREATE INDEX idx_users_country ON users(country);
CREATE INDEX idx_users_channel ON users(acquisition_channel);

