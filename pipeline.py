import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import os
import warnings
warnings.filterwarnings("ignore")

# ========================= CONFIG =========================
os.makedirs("visualizations/static", exist_ok=True)
os.makedirs("visualizations/interactive", exist_ok=True)
os.makedirs("reports", exist_ok=True)

DB_URL = "postgresql+psycopg2://analyst:analyst123@127.0.0.1:5435/eventsphere"
engine = create_engine(DB_URL)

sns.set_theme(style="darkgrid", palette="muted")
plt.rcParams.update({"figure.dpi": 150, "figure.facecolor": "#0f1117"})

print("🚀 Starting Full EventSphere Analytics Pipeline...\n")

insights = {}  # collects numbers for final report


# ─────────────────────────────────────────────
# HELPER
# ─────────────────────────────────────────────
def q(sql):
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn)


# ─────────────────────────────────────────────
# 1. OVERVIEW STATS
# ─────────────────────────────────────────────
print("📊 [1/8] Overview Stats...")

overview = q("""
SELECT
    (SELECT COUNT(*) FROM users)                          AS total_users,
    (SELECT COUNT(*) FROM user_events)                    AS total_events,
    (SELECT COUNT(DISTINCT event_type) FROM user_events)  AS event_types,
    (SELECT ROUND(AVG(cnt),1) FROM (
        SELECT COUNT(*) cnt FROM user_events GROUP BY user_id) x) AS avg_events_per_user,
    (SELECT COUNT(*) FROM users WHERE subscription_tier='pro')        AS pro_users,
    (SELECT COUNT(*) FROM users WHERE subscription_tier='enterprise') AS enterprise_users,
    (SELECT COUNT(*) FROM users WHERE subscription_tier='free')       AS free_users
""")
r = overview.iloc[0]
insights["total_users"]        = int(r.total_users)
insights["total_events"]       = int(r.total_events)
insights["avg_events_per_user"]= float(r.avg_events_per_user)
insights["pro_users"]          = int(r.pro_users)
insights["enterprise_users"]   = int(r.enterprise_users)
insights["free_users"]         = int(r.free_users)

print(f"   Users: {insights['total_users']:,}  |  Events: {insights['total_events']:,}  |  Avg events/user: {insights['avg_events_per_user']}")


# ─────────────────────────────────────────────
# 2. COHORT RETENTION HEATMAP
# ─────────────────────────────────────────────
print("📊 [2/8] Cohort Retention...")

df_cohort = q("""
WITH cohorts AS (
    SELECT user_id, DATE_TRUNC('month', MIN(event_timestamp)) AS cohort_month
    FROM user_events GROUP BY user_id
),
activity AS (
    SELECT
        c.cohort_month,
        DATE_TRUNC('month', e.event_timestamp) AS activity_month,
        COUNT(DISTINCT e.user_id) AS active_users
    FROM cohorts c
    JOIN user_events e ON e.user_id = c.user_id
    GROUP BY 1, 2
)
SELECT
    cohort_month,
    activity_month,
    active_users,
    ROUND(100.0 * active_users / FIRST_VALUE(active_users) OVER (
        PARTITION BY cohort_month ORDER BY activity_month), 2) AS retention_pct,
    (EXTRACT(YEAR FROM AGE(activity_month, cohort_month)) * 12 +
     EXTRACT(MONTH FROM AGE(activity_month, cohort_month)))::int AS months_since_cohort
FROM activity
ORDER BY cohort_month, activity_month;
""")
df_cohort['cohort_month']   = pd.to_datetime(df_cohort['cohort_month'])
df_cohort['activity_month'] = pd.to_datetime(df_cohort['activity_month'])
df_cohort = df_cohort.dropna()

pivot = df_cohort.pivot(index='cohort_month', columns='months_since_cohort', values='retention_pct')
pivot.index = pivot.index.strftime('%Y-%m')

fig, ax = plt.subplots(figsize=(16, 8), facecolor="#0f1117")
ax.set_facecolor("#0f1117")
sns.heatmap(pivot, annot=True, fmt=".0f", cmap="YlGnBu",
            linewidths=0.3, ax=ax, cbar_kws={"label": "Retention %"})
ax.set_title("Monthly Cohort Retention Heatmap (%)", color="white", fontsize=15, pad=12)
ax.tick_params(colors="white")
plt.tight_layout()
plt.savefig("visualizations/static/01_retention_heatmap.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()

df_cohort_filtered = df_cohort[df_cohort.months_since_cohort <= 12].copy()
df_cohort_filtered['cohort_label'] = df_cohort_filtered['cohort_month'].dt.strftime('%Y-%m')
fig2 = px.line(df_cohort_filtered,
               x='months_since_cohort', y='retention_pct',
               color='cohort_label',
               title="Cohort Retention Curves",
               labels={"cohort_label": "Cohort", "months_since_cohort": "Month #", "retention_pct": "Retention %"})
fig2.write_html("visualizations/interactive/01_retention_curves.html")

avg_m1 = df_cohort[df_cohort.months_since_cohort == 1]['retention_pct'].mean()
insights["avg_m1_retention"] = round(avg_m1, 1)
print(f"   Avg Month-1 Retention: {avg_m1:.1f}%")

# ─────────────────────────────────────────────
# 3. CONVERSION FUNNEL
# ─────────────────────────────────────────────
print("📊 [3/8] Funnel Analysis...")

df_funnel = q("""
SELECT
    event_type,
    COUNT(DISTINCT user_id) AS unique_users
FROM user_events
WHERE event_type IN ('signup','login','dashboard_viewed','project_created',
                     'task_created','task_completed','upgrade_clicked','upgrade_completed')
GROUP BY event_type
""")

funnel_order = ['signup','login','dashboard_viewed','project_created',
                'task_created','task_completed','upgrade_clicked','upgrade_completed']
df_funnel['event_type'] = pd.Categorical(df_funnel['event_type'], categories=funnel_order, ordered=True)
df_funnel = df_funnel.sort_values('event_type')
top = df_funnel.iloc[0]['unique_users']
df_funnel['pct_of_top'] = (df_funnel['unique_users'] / top * 100).round(1)

fig, ax = plt.subplots(figsize=(12, 7), facecolor="#0f1117")
ax.set_facecolor("#0f1117")
colors = sns.color_palette("Blues_r", len(df_funnel))
bars = ax.barh(df_funnel['event_type'][::-1], df_funnel['unique_users'][::-1], color=colors)
for bar, pct in zip(bars, df_funnel['pct_of_top'][::-1]):
    ax.text(bar.get_width() + 50, bar.get_y() + bar.get_height()/2,
            f"{pct:.1f}%", va='center', color='white', fontsize=9)
ax.set_title("Conversion Funnel — Unique Users per Step", color='white', fontsize=14)
ax.tick_params(colors='white')
ax.xaxis.label.set_color('white')
plt.tight_layout()
plt.savefig("visualizations/static/02_funnel.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()

upgrade_rate = df_funnel[df_funnel.event_type=='upgrade_completed']['pct_of_top'].values
insights["upgrade_rate"] = float(upgrade_rate[0]) if len(upgrade_rate) else 0
print(f"   Signup→Upgrade conversion: {insights['upgrade_rate']}%")


# ─────────────────────────────────────────────
# 4. RFM SEGMENTATION
# ─────────────────────────────────────────────
print("📊 [4/8] RFM Segmentation...")

df_rfm = q("""
WITH rfm_base AS (
    SELECT
        user_id,
        MAX(event_timestamp)                              AS last_active,
        COUNT(*)                                          AS frequency,
        COUNT(DISTINCT DATE_TRUNC('day', event_timestamp)) AS active_days
    FROM user_events
    GROUP BY user_id
),
scored AS (
    SELECT *,
        EXTRACT(DAY FROM NOW() - last_active)::int        AS recency_days,
        NTILE(5) OVER (ORDER BY last_active DESC)         AS r_score,
        NTILE(5) OVER (ORDER BY frequency ASC)            AS f_score,
        NTILE(5) OVER (ORDER BY active_days ASC)          AS m_score
    FROM rfm_base
)
SELECT *,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 3 THEN 'Loyal Users'
        WHEN r_score >= 4 AND f_score <= 2 THEN 'New Users'
        WHEN r_score <= 2 AND f_score >= 3 THEN 'At Risk'
        WHEN r_score <= 2 AND f_score <= 2 THEN 'Lost'
        ELSE 'Potential Loyalists'
    END AS segment
FROM scored;
""")

seg_counts = df_rfm['segment'].value_counts()
insights["champions_count"] = int(seg_counts.get("Champions", 0))
insights["at_risk_count"]   = int(seg_counts.get("At Risk", 0))

palette = {"Champions":"#00c9a7","Loyal Users":"#4d96ff","New Users":"#a8dadc",
           "Potential Loyalists":"#f4a261","At Risk":"#e76f51","Lost":"#6c757d"}

fig, axes = plt.subplots(1, 2, figsize=(16, 7), facecolor="#0f1117")
for ax in axes: ax.set_facecolor("#0f1117")

seg_counts.plot(kind='bar', ax=axes[0],
                color=[palette.get(s,"gray") for s in seg_counts.index])
axes[0].set_title("RFM Segments — User Count", color='white', fontsize=13)
axes[0].tick_params(colors='white', axis='both'); axes[0].set_xlabel("")

axes[1].scatter(df_rfm['recency_days'], df_rfm['frequency'],
                c=[{"Champions":"#00c9a7","Loyal Users":"#4d96ff","New Users":"#a8dadc",
                    "Potential Loyalists":"#f4a261","At Risk":"#e76f51","Lost":"#6c757d"}.get(s,"gray")
                   for s in df_rfm['segment']],
                alpha=0.4, s=12)
axes[1].set_title("Recency vs Frequency (coloured by segment)", color='white', fontsize=13)
axes[1].set_xlabel("Days since last active", color='white')
axes[1].set_ylabel("Event count", color='white')
axes[1].tick_params(colors='white')
plt.tight_layout()
plt.savefig("visualizations/static/03_rfm.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()

fig3 = px.scatter(df_rfm, x='recency_days', y='frequency', color='segment',
                  color_discrete_map=palette, opacity=0.6,
                  title="RFM — Recency vs Frequency",
                  labels={"recency_days":"Days Since Last Active","frequency":"Total Events"})
fig3.write_html("visualizations/interactive/03_rfm_scatter.html")
print(f"   Champions: {insights['champions_count']}  |  At Risk: {insights['at_risk_count']}")


# ─────────────────────────────────────────────
# 5. CHURN RISK SIGNALS
# ─────────────────────────────────────────────
print("📊 [5/8] Churn Risk...")

df_churn = q("""
WITH user_activity AS (
    SELECT
        u.user_id,
        u.subscription_tier,
        u.acquisition_channel,
        MAX(e.event_timestamp)                             AS last_event,
        COUNT(*)                                           AS total_events,
        EXTRACT(DAY FROM NOW() - MAX(e.event_timestamp))::int AS days_inactive,
        COUNT(*) FILTER (WHERE e.event_type = 'login')    AS logins,
        COUNT(*) FILTER (WHERE e.event_type = 'project_created') AS projects,
        COUNT(*) FILTER (WHERE e.event_type = 'upgrade_completed') AS upgrades
    FROM users u
    JOIN user_events e ON e.user_id = u.user_id
    GROUP BY u.user_id, u.subscription_tier, u.acquisition_channel
)
SELECT *,
    CASE
        WHEN days_inactive > 90  THEN 'High Risk'
        WHEN days_inactive > 45  THEN 'Medium Risk'
        WHEN days_inactive > 21  THEN 'Low Risk'
        ELSE 'Active'
    END AS churn_risk
FROM user_activity;
""")

risk_counts = df_churn['churn_risk'].value_counts()
insights["high_churn_pct"] = round(risk_counts.get("High Risk", 0) / len(df_churn) * 100, 1)

risk_order  = ['High Risk','Medium Risk','Low Risk','Active']
risk_colors = ['#e76f51','#f4a261','#a8dadc','#00c9a7']

fig, axes = plt.subplots(1, 2, figsize=(16, 7), facecolor="#0f1117")
for ax in axes: ax.set_facecolor("#0f1117")

vals = [risk_counts.get(r, 0) for r in risk_order]
axes[0].pie(vals, labels=risk_order, colors=risk_colors,
            autopct='%1.1f%%', textprops={'color':'white'})
axes[0].set_title("Churn Risk Distribution", color='white', fontsize=13)

tier_risk = df_churn.groupby(['subscription_tier','churn_risk']).size().unstack(fill_value=0)
tier_risk = tier_risk.reindex(columns=risk_order, fill_value=0)
tier_risk.plot(kind='bar', stacked=True, ax=axes[1],
               color=risk_colors)
axes[1].set_title("Churn Risk by Subscription Tier", color='white', fontsize=13)
axes[1].tick_params(colors='white'); axes[1].set_xlabel("")
axes[1].legend(facecolor='#1a1a2e', labelcolor='white')
plt.tight_layout()
plt.savefig("visualizations/static/04_churn_risk.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()
print(f"   High churn risk: {insights['high_churn_pct']}% of users")


# ─────────────────────────────────────────────
# 6. CHANNEL PERFORMANCE
# ─────────────────────────────────────────────
print("📊 [6/8] Channel Performance...")

df_channel = q("""
SELECT
    u.acquisition_channel,
    COUNT(DISTINCT u.user_id)                              AS users,
    COUNT(e.event_id)                                      AS total_events,
    ROUND(COUNT(e.event_id)::numeric / COUNT(DISTINCT u.user_id), 1) AS events_per_user,
    COUNT(DISTINCT u.user_id) FILTER (WHERE u.subscription_tier != 'free') AS paid_users,
    ROUND(100.0 * COUNT(DISTINCT u.user_id) FILTER (WHERE u.subscription_tier != 'free')
          / COUNT(DISTINCT u.user_id), 1) AS paid_conversion_pct
FROM users u
LEFT JOIN user_events e ON e.user_id = u.user_id
GROUP BY u.acquisition_channel
ORDER BY paid_conversion_pct DESC;
""")

insights["best_channel"] = df_channel.iloc[0]['acquisition_channel']
insights["best_channel_conv"] = float(df_channel.iloc[0]['paid_conversion_pct'])

fig, axes = plt.subplots(1, 2, figsize=(16, 7), facecolor="#0f1117")
for ax in axes: ax.set_facecolor("#0f1117")

df_channel_s = df_channel.sort_values('users', ascending=True)
axes[0].barh(df_channel_s['acquisition_channel'], df_channel_s['users'],
             color=sns.color_palette("muted", len(df_channel_s)))
axes[0].set_title("Users by Acquisition Channel", color='white', fontsize=13)
axes[0].tick_params(colors='white')

df_channel_s2 = df_channel.sort_values('paid_conversion_pct', ascending=True)
axes[1].barh(df_channel_s2['acquisition_channel'], df_channel_s2['paid_conversion_pct'],
             color=sns.color_palette("flare", len(df_channel_s2)))
axes[1].set_title("Paid Conversion % by Channel", color='white', fontsize=13)
axes[1].tick_params(colors='white')
axes[1].xaxis.set_major_formatter(mtick.PercentFormatter())
plt.tight_layout()
plt.savefig("visualizations/static/05_channel_performance.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()

fig4 = px.scatter(df_channel, x='users', y='paid_conversion_pct',
                  size='events_per_user', color='acquisition_channel',
                  text='acquisition_channel',
                  title="Channel: Volume vs Paid Conversion",
                  labels={"users":"Total Users","paid_conversion_pct":"Paid Conv %","events_per_user":"Avg Events"})
fig4.write_html("visualizations/interactive/05_channel_bubble.html")
print(f"   Best channel: {insights['best_channel']} ({insights['best_channel_conv']}% paid conv.)")


# ─────────────────────────────────────────────
# 7. DEVICE & OS BREAKDOWN
# ─────────────────────────────────────────────
print("📊 [7/8] Device & OS Breakdown...")

df_device = q("""
SELECT
    device_type,
    os,
    COUNT(*)                                AS events,
    COUNT(DISTINCT user_id)                 AS users,
    ROUND(AVG((event_properties->>'session_duration_minutes')::int), 1) AS avg_session_min
FROM user_events
WHERE event_properties->>'session_duration_minutes' IS NOT NULL
GROUP BY device_type, os
ORDER BY events DESC;
""")

fig, axes = plt.subplots(1, 3, figsize=(18, 7), facecolor="#0f1117")
for ax in axes: ax.set_facecolor("#0f1117")

device_agg = df_device.groupby('device_type')['events'].sum()
axes[0].pie(device_agg, labels=device_agg.index,
            colors=sns.color_palette("Set2", len(device_agg)),
            autopct='%1.1f%%', textprops={'color':'white'})
axes[0].set_title("Events by Device Type", color='white', fontsize=12)

os_agg = df_device.groupby('os')['events'].sum().sort_values()
axes[1].barh(os_agg.index, os_agg.values,
             color=sns.color_palette("pastel", len(os_agg)))
axes[1].set_title("Events by OS", color='white', fontsize=12)
axes[1].tick_params(colors='white')

session_agg = df_device.groupby('device_type')['avg_session_min'].mean().sort_values()
axes[2].bar(session_agg.index, session_agg.values,
            color=sns.color_palette("coolwarm", len(session_agg)))
axes[2].set_title("Avg Session Duration by Device (min)", color='white', fontsize=12)
axes[2].tick_params(colors='white')
plt.tight_layout()
plt.savefig("visualizations/static/06_device_os.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()

fig5 = px.treemap(df_device, path=['device_type','os'], values='events',
                  color='avg_session_min', color_continuous_scale='Blues',
                  title="Events Treemap: Device → OS (colour = avg session min)")
fig5.write_html("visualizations/interactive/06_device_treemap.html")
print("   Device & OS charts saved.")


# ─────────────────────────────────────────────
# 8. POWER USERS vs CASUAL + EVENT VELOCITY
# ─────────────────────────────────────────────
print("📊 [8/8] Power Users & Event Velocity...")

df_power = q("""
WITH user_stats AS (
    SELECT
        u.user_id,
        u.subscription_tier,
        u.country,
        COUNT(e.event_id) AS total_events,
        COUNT(DISTINCT DATE_TRUNC('day', e.event_timestamp)) AS active_days,
        NTILE(10) OVER (ORDER BY COUNT(e.event_id)) AS decile
    FROM users u
    JOIN user_events e ON e.user_id = u.user_id
    GROUP BY u.user_id, u.subscription_tier, u.country
)
SELECT *,
    CASE WHEN decile >= 9 THEN 'Power User'
         WHEN decile >= 5 THEN 'Regular'
         ELSE 'Casual'
    END AS user_type
FROM user_stats;
""")

type_counts = df_power['user_type'].value_counts()
insights["power_user_pct"] = round(type_counts.get("Power User", 0) / len(df_power) * 100, 1)

df_velocity = q("""
SELECT
    DATE_TRUNC('week', event_timestamp) AS week,
    event_type,
    COUNT(*) AS events
FROM user_events
GROUP BY 1, 2
ORDER BY 1, 2;
""")
df_velocity['week'] = pd.to_datetime(df_velocity['week'])

fig, axes = plt.subplots(2, 2, figsize=(18, 12), facecolor="#0f1117")
for ax in axes.flat: ax.set_facecolor("#0f1117")

# Power user distribution
df_power['total_events'].clip(upper=df_power['total_events'].quantile(0.99)).hist(
    bins=50, ax=axes[0,0], color='#4d96ff', edgecolor='#0f1117')
axes[0,0].set_title("Event Count Distribution (clipped 99th pct)", color='white', fontsize=12)
axes[0,0].tick_params(colors='white')

# Tier breakdown of user types
tier_type = df_power.groupby(['subscription_tier','user_type']).size().unstack(fill_value=0)
tier_type.plot(kind='bar', ax=axes[0,1],
               color=['#6c757d','#4d96ff','#00c9a7'])
axes[0,1].set_title("User Type by Subscription Tier", color='white', fontsize=12)
axes[0,1].tick_params(colors='white'); axes[0,1].set_xlabel("")
axes[0,1].legend(facecolor='#1a1a2e', labelcolor='white')

# Weekly event velocity
top_events = df_velocity.groupby('event_type')['events'].sum().nlargest(5).index
for et in top_events:
    sub = df_velocity[df_velocity.event_type == et]
    axes[1,0].plot(sub['week'], sub['events'], label=et, linewidth=1.5)
axes[1,0].set_title("Weekly Event Velocity (Top 5 Events)", color='white', fontsize=12)
axes[1,0].tick_params(colors='white')
axes[1,0].legend(facecolor='#1a1a2e', labelcolor='white', fontsize=8)

# Country heatmap (top 10 countries)
country_type = df_power.groupby(['country','user_type']).size().unstack(fill_value=0)
top_countries = df_power['country'].value_counts().head(10).index
country_type = country_type.loc[country_type.index.isin(top_countries)]
sns.heatmap(country_type, annot=True, fmt='d', cmap='Blues',
            ax=axes[1,1], linewidths=0.3, cbar_kws={"label":"Users"})
axes[1,1].set_title("User Type by Country (Top 10)", color='white', fontsize=12)
axes[1,1].tick_params(colors='white')

plt.tight_layout()
plt.savefig("visualizations/static/07_power_users.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()

fig6 = px.bar(df_velocity[df_velocity.event_type.isin(top_events)],
              x='week', y='events', color='event_type', barmode='stack',
              title="Weekly Event Velocity (Stacked)")
fig6.write_html("visualizations/interactive/07_event_velocity.html")
print(f"   Power users: {insights['power_user_pct']}% of user base")


# ─────────────────────────────────────────────
# 9. UPGRADE / REVENUE PROXY
# ─────────────────────────────────────────────
print("💰 [+] Upgrade & Revenue Proxy...")

df_upgrade = q("""
SELECT
    u.acquisition_channel,
    u.country,
    u.subscription_tier,
    COUNT(DISTINCT u.user_id) FILTER (WHERE e.event_type='upgrade_clicked')    AS clicked,
    COUNT(DISTINCT u.user_id) FILTER (WHERE e.event_type='upgrade_completed')  AS completed,
    ROUND(100.0 *
        COUNT(DISTINCT u.user_id) FILTER (WHERE e.event_type='upgrade_completed') /
        NULLIF(COUNT(DISTINCT u.user_id) FILTER (WHERE e.event_type='upgrade_clicked'),0), 1
    ) AS click_to_complete_pct
FROM users u
JOIN user_events e ON e.user_id = u.user_id
GROUP BY 1,2,3
HAVING COUNT(DISTINCT u.user_id) FILTER (WHERE e.event_type='upgrade_clicked') > 0;
""")

fig7 = px.sunburst(df_upgrade.dropna(), path=['acquisition_channel','country'],
                   values='completed', color='click_to_complete_pct',
                   color_continuous_scale='Greens',
                   title="Upgrade Completions: Channel → Country (colour = click→complete %)")
fig7.write_html("visualizations/interactive/08_upgrade_sunburst.html")

channel_up = df_upgrade.groupby('acquisition_channel')[['clicked','completed']].sum()
channel_up['conv'] = (channel_up['completed'] / channel_up['clicked'] * 100).round(1)
fig, ax = plt.subplots(figsize=(12, 6), facecolor="#0f1117")
ax.set_facecolor("#0f1117")
x = range(len(channel_up))
ax.bar(x, channel_up['clicked'], label='Clicked', color='#4d96ff', alpha=0.7)
ax.bar(x, channel_up['completed'], label='Completed', color='#00c9a7', alpha=0.9)
ax.set_xticks(list(x)); ax.set_xticklabels(channel_up.index, rotation=30, color='white')
ax.set_title("Upgrade Clicks vs Completions by Channel", color='white', fontsize=13)
ax.tick_params(colors='white')
ax.legend(facecolor='#1a1a2e', labelcolor='white')
plt.tight_layout()
plt.savefig("visualizations/static/08_upgrades.png", dpi=150, bbox_inches='tight', facecolor="#0f1117")
plt.close()


# ─────────────────────────────────────────────
# FINAL REPORT
# ─────────────────────────────────────────────
report = f"""# EventSphere Analytics Report
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}

---

## 📈 Overview
| Metric | Value |
|--------|-------|
| Total Users | {insights['total_users']:,} |
| Total Events | {insights['total_events']:,} |
| Avg Events / User | {insights['avg_events_per_user']} |
| Free Users | {insights['free_users']:,} |
| Pro Users | {insights['pro_users']:,} |
| Enterprise Users | {insights['enterprise_users']:,} |

---

## 🔁 Retention
- Average Month-1 retention across all cohorts: **{insights['avg_m1_retention']}%**
- See `01_retention_heatmap.png` for full cohort breakdown.

## 🌀 Funnel
- Signup → Upgrade completion rate: **{insights['upgrade_rate']}%**

## 🧠 RFM Segments
- Champions (high value, active): **{insights['champions_count']} users**
- At Risk (high value, going quiet): **{insights['at_risk_count']} users**

## ⚠️ Churn Risk
- High churn risk users (90+ days inactive): **{insights['high_churn_pct']}%**

## 📣 Channels
- Best converting channel: **{insights['best_channel']}** ({insights['best_channel_conv']}% paid conversion)

## ⚡ Power Users
- Power users (top 20% by activity): **{insights['power_user_pct']}%** of user base

---

## 📁 Outputs

### Static PNGs (`visualizations/static/`)
| File | Description |
|------|-------------|
| 01_retention_heatmap.png | Monthly cohort retention grid |
| 02_funnel.png | Signup-to-upgrade funnel |
| 03_rfm.png | RFM segments bar + scatter |
| 04_churn_risk.png | Churn risk pie + tier breakdown |
| 05_channel_performance.png | Users & conversion by channel |
| 06_device_os.png | Device/OS pie, bar, session duration |
| 07_power_users.png | Power user analysis + weekly velocity |
| 08_upgrades.png | Upgrade clicks vs completions |

### Interactive HTML (`visualizations/interactive/`)
| File | Description |
|------|-------------|
| 01_retention_curves.html | Hover-able retention lines by cohort |
| 03_rfm_scatter.html | Zoomable RFM scatter plot |
| 05_channel_bubble.html | Channel volume vs conversion bubble |
| 06_device_treemap.html | Device/OS treemap by session time |
| 07_event_velocity.html | Stacked weekly event volume |
| 08_upgrade_sunburst.html | Upgrade funnel sunburst by channel/country |
"""

with open("reports/analysis_report.md", "w", encoding="utf-8") as f:
    f.write(report)

print("\n" + "="*55)
print("✅  Pipeline complete!")
print(f"   📊  8 static PNGs  →  visualizations/static/")
print(f"   🌐  6 interactive  →  visualizations/interactive/")
print(f"   📄  Report         →  reports/analysis_report.md")
print("="*55)