# News monitor - Procurement APAC & Middle East

Self-hosted news-monitoring app for the Head of Procurement, Asia-Pacific &
Middle East at Natixis. Pulls news from RSS feeds (and optionally
NewsAPI), uses the Claude API to classify each article for relevance and
severity, and sends a morning digest plus real-time alerts for critical
items.

## How it works

```
 RSS / NewsAPI  -->  ingest.py (every 30m, dedup by URL hash)
                           |
                           v
                     SQLite (data/news.db)
                           |
                           v
                 score.py (Claude Haiku 4.5, prompt caching)
                   tags category, severity 0-5, why it matters
                           |
             +-------------+-------------+
             v                           v
  digest.py (07:00 SGT / GST)   alert.py (severity >= 4)
  grouped HTML email            immediate email
```

Configuration lives in `config/` - edit YAML, no code changes needed.

## Setup

```bash
git clone <repo>
cd News-monitoring
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env: fill in ANTHROPIC_API_KEY, SMTP_*, DIGEST_TO, ALERT_TO
```

## Verify end-to-end

```bash
python -m src.ingest --once         # fetch feeds
sqlite3 data/news.db "SELECT COUNT(*) FROM articles;"
python -m src.score --limit 20      # classify
python -m src.digest --dry-run      # writes data/last_digest.html
open data/last_digest.html          # or xdg-open on Linux
python -m src.alert --dry-run       # log what would be sent
```

Once you're happy, remove `--dry-run` and wire up cron.

## Cron

```
*/30 * * * *  /path/to/News-monitoring/cron.sh cycle   >> /path/to/News-monitoring/logs/cron.log 2>&1
0 7   * * *   TZ=Asia/Singapore /path/to/News-monitoring/cron.sh digest >> /path/to/News-monitoring/logs/cron.log 2>&1
0 7   * * *   TZ=Asia/Dubai    /path/to/News-monitoring/cron.sh digest  >> /path/to/News-monitoring/logs/cron.log 2>&1
```

## Configuration files

| File                    | Purpose                                           |
| ----------------------- | ------------------------------------------------- |
| `config/sources.yml`    | RSS feeds + NewsAPI queries                       |
| `config/keywords.yml`   | Eight-category taxonomy sent to the classifier    |
| `config/suppliers.yml`  | Named Tier-1 vendors (auto-boosts severity +1)    |
| `.env`                  | API keys, SMTP creds, recipients                  |

## What the classifier is looking for

Eight categories, all described in `config/keywords.yml`:

1. **Supplier / vendor risk** - AWS, Bloomberg, Murex, TCS etc. + breach / outage / M&A / bankruptcy signals
2. **Banking infra** - core banking, trading platforms, CLS/DTCC/Euroclear
3. **Commodities, logistics, FX** - semiconductors, shipping lanes, oil, USD-crosses
4. **Geopolitics & sanctions** - APAC + Middle East focus: China export controls, Iran sanctions, Taiwan, Houthi, Vision 2030
5. **Regulation** - DORA, MAS/HKMA/RBI/SAMA outsourcing rules, CSRD, UFLPA, modern slavery
6. **ESG & sustainability** - scope 3, EcoVadis, forced labour, conflict minerals
7. **Cyber at vendors** - supply chain attacks, zero-days, MOVEit/Okta-class incidents
8. **Natixis / Groupe BPCE / peer banks** - HQ and competitor moves

Severity rubric (0-5):

- **5** = act today (Tier-1 breach/outage, sanctions naming a supplier)
- **4** = act this week (vendor M&A, regulator action, commodity shock)
- **3** = good to know (trend, consultation paper)
- **1-2** = background
- **0** = not relevant

## Operations

**Tune false positives / negatives.** After a few days, review the
digest and:
- Remove noisy keywords from `config/keywords.yml`.
- Add missing named vendors to `config/suppliers.yml` (auto-boosts severity).
- Drop low-signal feeds from `config/sources.yml`.

**Cost.** Haiku 4.5 at ~200 articles/day with an ~8KB cached system
prompt costs roughly USD 1-3/month. Prompt caching gives ~10x savings
after the first request in each 5-minute window.

**SMTP tips.** For Gmail, create an "App password" and use that as
`SMTP_PASSWORD`. For AWS, set `SMTP_HOST=email-smtp.<region>.amazonaws.com`
with SES SMTP credentials.

## Layout

```
News-monitoring/
├── config/
│   ├── sources.yml
│   ├── keywords.yml
│   └── suppliers.yml
├── src/
│   ├── ingest.py      # fetch + dedup
│   ├── store.py       # SQLite
│   ├── prompts.py     # build classifier prompt
│   ├── score.py       # Claude classifier
│   ├── digest.py      # morning email
│   ├── alert.py       # real-time alert
│   └── mailer.py      # SMTP helper
├── templates/
│   ├── digest.html.j2
│   └── alert.html.j2
├── data/              # SQLite lives here (gitignored)
├── cron.sh
├── requirements.txt
├── .env.example
└── README.md
```
