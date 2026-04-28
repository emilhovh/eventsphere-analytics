-- =============================================
-- EventSphere Analytics - Full Seed Data
-- ~1,500 users + ~45,000 realistic events
-- Highly varied behavior for complex analysis
-- =============================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

TRUNCATE TABLE user_events CASCADE;
TRUNCATE TABLE users RESTART IDENTITY CASCADE;

-- =============================================
-- 1. Insert Users (~1,500 users)
-- =============================================

INSERT INTO users (signup_date, acquisition_channel, country, subscription_tier)
SELECT 
    NOW() - (RANDOM() * INTERVAL '540 days'),
    (ARRAY['organic','google_ads','linkedin','referral','direct','twitter','facebook','instagram'])[FLOOR(RANDOM()*8+1)::int],
    (ARRAY['Armenia','USA','India','Germany','Brazil','Russia','France','United Kingdom','Canada','Australia','Netherlands','Spain','Ukraine'])[FLOOR(RANDOM()*13+1)::int],
    (ARRAY['free','pro','enterprise'])[FLOOR(RANDOM()*3+1)::int]
FROM generate_series(1, 1500);

-- =============================================
-- 2. Insert Rich User Events (~45,000 rows)
-- =============================================
INSERT INTO user_events (
    user_id,
    event_timestamp,
    event_type,
    session_id,
    device_type,
    os,
    country,
    event_properties
)
SELECT
    u.user_id,
    u.signup_date + (RANDOM() * INTERVAL '520 days'),
    events.event_type,
    uuid_generate_v4(),
    devices.device_type,
    oss.os_name,
    u.country,
    jsonb_build_object(
        'session_duration_minutes', FLOOR(RANDOM() * 240 + 3)::int,
        'projects_count',          FLOOR(RANDOM() * 15)::int,
        'tasks_completed',         FLOOR(RANDOM() * 120)::int,
        'files_uploaded',          FLOOR(RANDOM() * 8)::int,
        'invites_sent',            FLOOR(RANDOM() * 6)::int,
        'comments_count',          FLOOR(RANDOM() * 12)::int
    )
FROM users u
CROSS JOIN (
    VALUES
        ('signup',              1.00),
        ('login',               0.92),
        ('dashboard_viewed',    0.85),
        ('project_created',     0.68),
        ('task_created',        0.75),
        ('task_completed',      0.82),
        ('comment_posted',      0.55),
        ('invite_sent',         0.48),
        ('file_uploaded',       0.62),
        ('report_exported',     0.41),
        ('upgrade_clicked',     0.22),
        ('upgrade_completed',   0.09)
) AS events(event_type, probability)
CROSS JOIN (SELECT unnest(ARRAY['desktop', 'mobile', 'tablet']) AS device_type) devices
CROSS JOIN (SELECT unnest(ARRAY['Windows', 'macOS', 'Linux', 'iOS', 'Android']) AS os_name) oss
WHERE RANDOM() < events.probability * 0.78 * 0.83;

SELECT 
    'Users inserted:' AS info, COUNT(*) FROM users
UNION ALL
SELECT 
    'Events inserted:', COUNT(*) FROM user_events;