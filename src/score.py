"""Classify unscored articles with Claude Haiku 4.5 and persist the result.

Uses prompt caching on the (large) system prompt so repeat calls in the
same batch cost ~0.1x after the first.

Run:
    python -m src.score              # score all unscored articles
    python -m src.score --limit 50
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from src import prompts, store

ROOT = Path(__file__).resolve().parent.parent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("score")


def score_article(
    client: anthropic.Anthropic,
    model: str,
    system_prompt: str,
    article: dict,
) -> dict:
    response = client.messages.create(
        model=model,
        max_tokens=512,
        system=[
            {
                "type": "text",
                "text": system_prompt,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": prompts.build_user_prompt(article)}],
    )

    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        parsed = prompts.parse_response(text)
    except Exception as exc:
        log.warning("Parse failed for article %s: %s", article.get("url"), exc)
        return {
            "relevant": False,
            "category": "",
            "severity": 0,
            "region": article.get("region", "GLOBAL"),
            "why_it_matters": "",
            "suggested_action": "",
        }

    parsed.setdefault("relevant", False)
    parsed.setdefault("category", "")
    parsed.setdefault("severity", 0)
    parsed.setdefault("region", article.get("region", "GLOBAL"))
    parsed.setdefault("why_it_matters", "")
    parsed.setdefault("suggested_action", "")
    try:
        parsed["severity"] = max(0, min(5, int(parsed["severity"])))
    except (TypeError, ValueError):
        parsed["severity"] = 0
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=200, help="Max articles to score per run.")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        log.error("ANTHROPIC_API_KEY not set. Add it to .env.")
        return 2

    model = os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5")
    store.init_db()
    system_prompt = prompts.build_system_prompt()
    client = anthropic.Anthropic()

    scored = 0
    with store.connect() as conn:
        pending = store.fetch_unscored(conn, limit=args.limit)
        log.info("Scoring %d article(s) with %s...", len(pending), model)

        for row in pending:
            article = dict(row)
            try:
                result = score_article(client, model, system_prompt, article)
            except anthropic.APIError as exc:
                log.warning("API error on article %s: %s", row["id"], exc)
                continue

            store.save_score(conn, row["id"], result)
            conn.commit()
            scored += 1
            if scored % 10 == 0:
                log.info("  ...%d/%d scored", scored, len(pending))

    log.info("Scoring done: %d article(s) classified.", scored)
    return 0


if __name__ == "__main__":
    sys.exit(main())
