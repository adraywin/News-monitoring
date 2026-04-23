"""Shared SMTP helper for digest and alert emails."""
from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage

log = logging.getLogger("mailer")


def send_email(
    *,
    subject: str,
    html_body: str,
    text_body: str,
    to_addrs: list[str],
    from_addr: str | None = None,
) -> None:
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASSWORD"]
    sender = from_addr or os.environ.get("SMTP_FROM") or user

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(to_addrs)
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    with smtplib.SMTP(host, port) as s:
        s.starttls()
        s.login(user, password)
        s.send_message(msg)
    log.info("Sent %r to %s", subject, to_addrs)


def recipients(env_var: str) -> list[str]:
    raw = os.environ.get(env_var, "")
    return [a.strip() for a in raw.split(",") if a.strip()]
