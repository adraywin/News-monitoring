"""Build and send the morning digest email.

Run:
    python -m src.digest              # send
    python -m src.digest --dry-run    # write HTML to data/last_digest.html, no send
    python -m src.digest --window 24  # change the look-back window (hours)
"""
from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from jinja2 import Environment, FileSystemLoader, select_autoescape

from src import mailer, store

ROOT = Path(__file__).resolve().parent.parent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("digest")


def _group(items: list[dict]) -> list[dict]:
    critical = [i for i in items if i["severity"] >= 5]
    action = [i for i in items if i["severity"] == 4]
    watch = [i for i in items if i["severity"] == 3]
    background = [i for i in items if i["severity"] <= 2]
    return [
        {"heading": "Critical - act today", "items": critical},
        {"heading": "Action this week", "items": action},
        {"heading": "Watch list", "items": watch},
        {"heading": "Background", "items": background},
    ]


def _render(items: list[dict], window_hours: int) -> tuple[str, str, str]:
    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=select_autoescape(["html"]),
    )
    tmpl = env.get_template("digest.html.j2")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    crit_count = sum(1 for i in items if i["severity"] >= 4)
    subject = (
        f"[Procurement APAC/ME] {len(items)} items, {crit_count} sev4+ - {now}"
    )
    html = tmpl.render(
        subject=subject,
        generated_at=now,
        window_hours=window_hours,
        total=len(items),
        sections=_group(items),
    )
    text_lines = [subject, ""]
    for section in _group(items):
        if not section["items"]:
            continue
        text_lines.append(f"== {section['heading']} ==")
        for it in section["items"]:
            text_lines.append(
                f"  [SEV {it['severity']}] {it['title']}  ({it['source']})\n"
                f"    {it['url']}\n"
                f"    Why: {it['why_it_matters']}\n"
                f"    Action: {it['suggested_action']}\n"
            )
        text_lines.append("")
    return subject, html, "\n".join(text_lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--window", type=int, default=24, help="Look-back window in hours.")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    store.init_db()

    since = (datetime.now(timezone.utc) - timedelta(hours=args.window)).isoformat(timespec="seconds")
    with store.connect() as conn:
        rows = store.fetch_digest_items(conn, since)
        items = [dict(r) for r in rows]
        if not items:
            log.info("No relevant items in the last %dh - skipping digest.", args.window)
            return 0

        subject, html, text = _render(items, args.window)

        if args.dry_run:
            out = ROOT / "data" / "last_digest.html"
            out.write_text(html, encoding="utf-8")
            log.info("Dry run: wrote %s (%d items).", out, len(items))
            return 0

        to = mailer.recipients("DIGEST_TO")
        if not to:
            log.error("DIGEST_TO not set in .env.")
            return 2

        mailer.send_email(subject=subject, html_body=html, text_body=text, to_addrs=to)
        store.mark_digested(conn, [r["id"] for r in rows])

    return 0


if __name__ == "__main__":
    sys.exit(main())
