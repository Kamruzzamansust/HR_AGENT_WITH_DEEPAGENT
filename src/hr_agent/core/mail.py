"""Outgoing mail through the company SMTP relay. Always over TLS: the password is never sent on a plain connection.

Only code calls this (Celery tasks). No model ever sees an address or a body. Nothing is logged except the outcome.
"""
import smtplib
import ssl
from email.message import EmailMessage

from hr_agent.core.config import settings
from hr_agent.core.errors import Unavailable

TIMEOUT = 20


def configured() -> bool:
    return bool(settings.SMTP_HOST and settings.MAIL_FROM)


def send(to: str, subject: str, text: str) -> None:
    """Send one plain-text mail. Raises Unavailable when mail is not configured; smtplib errors propagate (the caller records a failure and retries)."""
    if not configured():
        raise Unavailable("Outgoing mail is not configured.")
    msg = EmailMessage()  # refuses line breaks in headers, so a value cannot inject another header
    msg["From"], msg["To"], msg["Subject"] = settings.MAIL_FROM, to, subject
    msg.set_content(text)
    ctx = ssl.create_default_context()
    if settings.SMTP_PORT == 465:
        smtp = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=TIMEOUT, context=ctx)
    else:
        smtp = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=TIMEOUT)
    with smtp:
        if settings.SMTP_PORT != 465:
            smtp.ehlo()
            smtp.starttls(context=ctx)  # raises if the server does not offer it: no TLS, no login, no mail
            smtp.ehlo()
        if settings.SMTP_USER:
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(msg)
