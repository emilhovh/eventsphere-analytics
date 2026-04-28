# EventSphere Analytics

A self-contained behavioral analytics pipeline built on PostgreSQL + Python, simulating a real SaaS product with 1,500 users and 150,000+ events. Runs entirely in Docker — no cloud required.

---

## What It Does

Ingests synthetic user event data and produces 8 full analyses across 14 output files (static PNGs + interactive HTML dashboards):

| #   | Analysis                     | Output                                        |
| --- | ---------------------------- | --------------------------------------------- |
| 1   | Cohort Retention             | Heatmap + interactive retention curves        |
| 2   | Conversion Funnel            | Signup → upgrade step breakdown               |
| 3   | RFM Segmentation             | Champions, Loyal, At Risk, Lost               |
| 4   | Churn Risk Signals           | 90/45/21-day inactivity tiers                 |
| 5   | Channel Performance          | Users, events, paid conversion %              |
| 6   | Device & OS Breakdown        | Treemap + session duration by platform        |
| 7   | Power Users & Event Velocity | Decile segmentation + weekly trends           |
| 8   | Upgrade / Revenue Proxy      | Click-to-complete sunburst by channel/country |

---

## Stack

- **PostgreSQL 16** (Docker) — storage and all aggregation logic
- **Python 3.13** — orchestration and visualizations
- **SQLAlchemy + psycopg2** — database connection
- **Pandas + NumPy** — data wrangling
- **Matplotlib + Seaborn** — static charts
- **Plotly Express** — interactive HTML dashboards

---

## Project Structure

```
eventsphere-analytics/
├── docker-compose.yml       # PostgreSQL service
├── schema.sql               # Table definitions + indexes
├── seed.sql                 # 1,500 users + ~150,000 events
├── pipeline.py              # Full analytics pipeline
├── visualizations/
│   ├── static/              # PNG charts (8 files)
│   └── interactive/         # HTML dashboards (6 files)
└── reports/
    └── analysis_report.md   # Auto-generated report with real numbers
```

---

## Quick Start

### 1. Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- Python 3.10+

### 2. Clone & start the database

```bash
git clone https://github.com/YOUR_USERNAME/eventsphere-analytics.git
cd eventsphere-analytics

docker compose up -d
docker compose logs -f postgres
# Wait for: "database system is ready to accept connections"
```

### 3. Install Python dependencies

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install pandas sqlalchemy psycopg2-binary matplotlib seaborn plotly numpy
```

### 4. Run the pipeline

```bash
python pipeline.py
```

### 5. View outputs

- Open any `.html` file in `visualizations/interactive/` in your browser
- Open PNGs in `visualizations/static/`
- Read `reports/analysis_report.md`

---

## Database

| Table         | Rows     | Description                          |
| ------------- | -------- | ------------------------------------ |
| `users`       | 1,500    | Signup date, channel, country, tier  |
| `user_events` | ~150,000 | 12 event types with JSONB properties |

Connection string (local dev):

```
postgresql://analyst:analyst123@localhost:5432/eventsphere
```

> **Note:** If you have a local PostgreSQL installation, change the port in `docker-compose.yml` (`5433:5432`) and update `pipeline.py` accordingly.

---

## Key Findings (sample run)

- Average Month-1 retention: **~99%** (high due to synthetic data distribution)
- Highest converting channel: **Facebook** (~70% paid conversion)
- Power users (top 20% by activity): **20%** of user base
- High churn risk (90+ days inactive): varies by seed randomness

---

## Notes

- Data is randomly generated on every fresh Docker volume — results will vary slightly between runs
- To reset and reseed: `docker compose down -v && docker compose up -d`
- All SQL aggregations run inside PostgreSQL for performance — Python only handles rendering
