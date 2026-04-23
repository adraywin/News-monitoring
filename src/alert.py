"""Send real-time email alerts for high-severity items.

Run this after every ingest+score cycle. Only scored items above the
SEVERITY_ALERT_THRESHOLD (default 4) that haven't been alerted yet go out.

Run:
    python -m src.alert
    python -m src.alert --dry-run
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from jinja2 import Environment, FileSystemLoader, select_autoescape

from src import mailer, store

ROOT = Path(__file__).resolve().parent.parent

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("alert")


def _render(item: dict) -> tuple[str, str, str]:
    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=select_autoescape(["html"]),
    )
    tmpl = env.get_template("alert.html.j2")
    subject = f"[PROC-ALERT sev{item['severity']}] {item['title'][:90]}"
    html = tmpl.render(subject=subject, item=item)
    text = (
        f"{subject}\n\n"
        f"{item['source']} - {item['region']}\n"
        f"{item['url']}\n\n"
        f"Why it matters: {item['why_it_matters']}\n\n"
        f"Action: {item['suggested_action']}\n"
    )
    return subject, html, text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")
    threshold = int(os.environ.get("SEVERITY_ALERT_THRESHOLD", "4"))
    store.init_db()

    with store.connect() as conn:
        rows = store.fetch_pending_alerts(conn, threshold)
        if not rows:
            log.info("No pending alerts (threshold=%d).", threshold)
            return 0

        to = mailer.recipients("ALERT_TO")
        if not to and not args.dry_run:
            log.error("ALERT_TO not set in .env.")
            return 2

        sent_ids: list[int] = []
        for row in rows:
            item = dict(row)
            subject, html, text = _render(item)
            if args.dry_run:
                log.info("DRY RUN alert: %s", subject)
            else:
                mailer.send_email(subject=subject, html_body=html, text_body=text, to_addrs=to)
            sent_ids.append(row["id"])

        if not args.dry_run:
            store.mark_alerted(conn, sent_ids)

    log.info("Alert run complete: %d item(s).", len(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
