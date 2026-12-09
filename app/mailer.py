"""Plain-text email. No extra packages: Python's own smtplib.

Set these to send real mail (any provider that offers SMTP):
    FARMLINK_SMTP_HOST   e.g. smtp.example.com        (unset = nothing is sent)
    FARMLINK_SMTP_PORT   default 587 (STARTTLS); 465 uses SSL
    FARMLINK_SMTP_USER / FARMLINK_SMTP_PASSWORD
    FARMLINK_MAIL_FROM   e.g. "FarmLink <no-reply@farmlink.example>"
    FARMLINK_PUBLIC_URL  the address people open in a browser, used in links

With no SMTP host the message is written to the server log (handy while developing, so you can
copy a password-reset link) and kept in `outbox` for tests. Sending never blocks or breaks a
request: it runs in a background thread and any failure is only logged.
"""
from __future__ import annotations

import logging
import os
import smtplib
import threading
from email.message import EmailMessage

log = logging.getLogger("farmlink.mail")
if not log.handlers:  # uvicorn hides INFO logs by default; developers need to see the emails
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(levelname)s:     %(message)s"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)
    log.propagate = False

outbox: list[dict] = []  # only filled when no SMTP host is set


def public_url() -> str:
    return os.environ.get("FARMLINK_PUBLIC_URL", "http://localhost:5173").rstrip("/")


def _deliver(msg: EmailMessage, host: str) -> None:
    try:
        port = int(os.environ.get("FARMLINK_SMTP_PORT", "587"))
        user, password = os.environ.get("FARMLINK_SMTP_USER"), os.environ.get("FARMLINK_SMTP_PASSWORD")
        smtp = smtplib.SMTP_SSL(host, port, timeout=15) if port == 465 else smtplib.SMTP(host, port, timeout=15)
        with smtp:
            if port != 465:
                smtp.starttls()
            if user:
                smtp.login(user, password or "")
            smtp.send_message(msg)
    except Exception:  # noqa: BLE001 - a mail problem must never reach the person using the app
        log.exception("Could not send email to a user")


def send(to: str, subject: str, body: str) -> None:
    host = os.environ.get("FARMLINK_SMTP_HOST")
    if not host:
        outbox.append({"to": to, "subject": subject, "body": body})
        del outbox[:-200]
        log.info("EMAIL (not sent, no SMTP host) to=%s subject=%s\n%s", to, subject, body)
        return
    msg = EmailMessage()
    msg["From"] = os.environ.get("FARMLINK_MAIL_FROM", "FarmLink <no-reply@localhost>")
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    threading.Thread(target=_deliver, args=(msg, host), daemon=True).start()


def notify(user, subject: str, body: str, path: str = "/app/enquiries") -> None:
    """Tell someone about activity, unless they switched emails off."""
    try:
        if getattr(user, "email_notifications", True):
            send(user.email, subject, f"{body}\n\nOpen FarmLink: {public_url()}{path}\n\n"
                 "You get these emails because you have a FarmLink account. You can switch them off in Settings.")
    except Exception:  # noqa: BLE001
        log.exception("Notification failed")
