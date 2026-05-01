-- 1. Cohort Retention Analysis (Monthly)
WITH user_cohorts AS (
    SELECT 
        user_id,
        DATE_TRUNC('month', MIN(event_timestamp)) AS cohort_month
    FROM user_events
    GROUP BY user_id
),
monthly_activity AS (
    SELECT 
        uc.cohort_month,
        DATE_TRUNC('month', e.event_timestamp) AS activity_month,
        COUNT(DISTINCT e.user_id) AS active_users
    FROM user_cohorts uc
    JOIN user_events e ON e.user_id = uc.user_id
    GROUP BY 1, 2
)
SELECT 
    cohort_month,
    activity_month,
    active_users,
    ROUND(100.0 * active_users / FIRST_VALUE(active_users) OVER (PARTITION BY cohort_month ORDER BY activity_month), 2) AS retention_pct
FROM monthly_activity
ORDER BY cohort_month, activity_month;
