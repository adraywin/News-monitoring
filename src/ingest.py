"""Ingest articles from RSS feeds and (optional) NewsAPI keyword queries.

Run:
    python -m src.ingest          # full cycle
    python -m src.ingest --once   # same; kept for cron clarity
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import sys
from pathlib import Path

import feedparser
import httpx
import yaml
from dotenv import load_dotenv

from src import store

ROOT = Path(__file__).resolve().parent.parent
SOURCES_PATH = ROOT / "config" / "sources.yml"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("ingest")


def _clean_html(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", text).strip()


def _published(entry) -> str | None:
    for key in ("published", "updated", "pubDate"):
        value = entry.get(key)
        if value:
            return value
    return None


def load_sources() -> dict:
    with SOURCES_PATH.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def ingest_rss(conn, feeds: list[dict]) -> int:
    total_new = 0
    for feed_cfg in feeds:
        name = feed_cfg["name"]
        url = feed_cfg["url"]
        region = feed_cfg.get("region", "GLOBAL")
        trust = feed_cfg.get("trust", 3)

        try:
            parsed = feedparser.parse(url, request_headers={"User-Agent": "Mozilla/5.0 news-monitor/1.0"})
        except Exception as exc:
            log.warning("Feed fetch failed: %s (%s)", name, exc)
            continue

        if parsed.bozo and not parsed.entries:
            log.warning("Feed empty/invalid: %s", name)
            continue

        new_here = 0
        for entry in parsed.entries:
            link = entry.get("link")
            title = entry.get("title")
            if not link or not title:
                continue
            article = {
                "url": link,
                "title": title.strip(),
                "summary": _clean_html(entry.get("summary") or entry.get("description") or "")[:2000],
                "source": name,
                "region": region,
                "source_trust": trust,
                "published_at": _published(entry),
            }
            if store.insert_article(conn, article):
                new_here += 1

        log.info("  %s: %d new (of %d entries)", name, new_here, len(parsed.entries))
        total_new += new_here
    return total_new


def ingest_newsapi(conn, queries: list[str], api_key: str) -> int:
    total_new = 0
    with httpx.Client(timeout=30.0) as client:
        for q in queries:
            try:
                r = client.get(
                    "https://newsapi.org/v2/everything",
                    params={
                        "q": q,
                        "language": "en",
                        "sortBy": "publishedAt",
                        "pageSize": 50,
                        "apiKey": api_key,
                    },
                )
                r.raise_for_status()
            except httpx.HTTPError as exc:
                log.warning("NewsAPI failed for %r: %s", q, exc)
                continue

            new_here = 0
            for item in r.json().get("articles", []):
                url = item.get("url")
                title = item.get("title")
                if not url or not title:
                    continue
                source_name = (item.get("source") or {}).get("name") or "NewsAPI"
                article = {
                    "url": url,
                    "title": title.strip(),
                    "summary": (item.get("description") or "")[:2000],
                    "source": f"NewsAPI: {source_name}",
                    "region": "GLOBAL",
                    "source_trust": 3,
                    "published_at": item.get("publishedAt"),
                }
                if store.insert_article(conn, article):
                    new_here += 1

            log.info("  NewsAPI %r: %d new", q, new_here)
            total_new += new_here
    return total_new


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="Kept for cron clarity; no effect.")
    parser.parse_args()

    load_dotenv(ROOT / ".env")
    store.init_db()

    sources = load_sources()
    feeds = sources.get("feeds", [])
    queries = sources.get("newsapi_queries", [])
    newsapi_key = os.environ.get("NEWSAPI_KEY", "").strip()

    with store.connect() as conn:
        log.info("Ingesting %d RSS feeds...", len(feeds))
        rss_new = ingest_rss(conn, feeds)

        newsapi_new = 0
        if newsapi_key and queries:
            log.info("Ingesting %d NewsAPI queries...", len(queries))
            newsapi_new = ingest_newsapi(conn, queries, newsapi_key)
        elif queries:
            log.info("NEWSAPI_KEY not set; skipping %d queries.", len(queries))

    log.info("Ingest complete: %d new (RSS=%d, NewsAPI=%d)", rss_new + newsapi_new, rss_new, newsapi_new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
