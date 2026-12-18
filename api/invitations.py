"""Build private interview invitations and hand them to a TLS SMTP server."""

import os
import re
import smtplib
import ssl
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.policy import SMTP
from email.utils import formatdate
from urllib.parse import urlparse

from .resume import roles

IST = timezone(timedelta(hours=5, minutes=30))


def valid(address):
    return len(address) <= 254 and bool(
        re.fullmatch(r"[A-Za-z0-9_+.%'-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}", address)
    )


def mode():
    if not os.getenv("SMTP_HOST"):
        return "preview"
    if not valid(os.getenv("SMTP_FROM", "")) or os.getenv(
        "SMTP_SECURITY", "starttls"
    ) not in ("starttls", "ssl"):
        return "misconfigured"
    if bool(os.getenv("SMTP_USER")) != bool(os.getenv("SMTP_PASSWORD")):
        return "misconfigured"
    try:
        if not 1 <= int(os.getenv("SMTP_PORT", "587")) <= 65535:
            return "misconfigured"
    except ValueError:
        return "misconfigured"
    return "smtp"


def prepare(address, panel):
    return dict(
        to=address,
        slot=panel["slot"],
        status="pending" if address else "no address",
        attempts=0,
    )


def message(role, panel, mail):
    start = datetime.fromtimestamp(panel["timestamp"], timezone.utc)
    end = start + timedelta(minutes=panel["minutes"])
    label = roles[role]["title"]
    location = " ".join(panel["location"].splitlines())
    link = os.getenv("PUBLIC_URL", "").strip()
    url = urlparse(link)
    portal = (
        f"\nCandidate portal: {link}\n"
        if url.scheme == "https" and url.hostname and not url.username
        else ""
    )
    msg = EmailMessage(policy=SMTP)
    sender = os.getenv("SMTP_FROM", "")
    msg["From"] = sender if valid(sender) else "preview@relay.invalid"
    msg["To"] = mail["to"]
    msg["Date"] = formatdate(localtime=False)
    msg["Message-ID"] = f"<{panel['slot']}@{msg['From'].addresses[0].domain}>"
    msg["Subject"] = (
        f"{'Updated interview' if panel.get('sequence', 0) else 'Interview invitation'} | {label}"
    )
    msg.set_content(f"""Hello,

The hiring team has invited you to a live interview for {label}.

When: {start.astimezone(IST):%A, %d %B %Y at %I:%M %p} IST (UTC+05:30)
Duration: {panel["minutes"]} minutes
Meeting link or address: {location}
{portal}
Use your private application code in the candidate portal to confirm attendance or request another time. If this is an update, replace your previous calendar entry.

Thank you,
Hiring team""")

    def esc(value):
        return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Relay//Interviews//EN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{panel.get('uid', panel['slot'])}@relay.local",
        f"SEQUENCE:{panel.get('sequence', 0)}",
        f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART:{start:%Y%m%dT%H%M%SZ}",
        f"DTEND:{end:%Y%m%dT%H%M%SZ}",
        "SUMMARY:Interview - " + esc(label),
        "LOCATION:" + esc(location),
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]
    msg.add_attachment(
        "\r\n".join(lines),
        subtype="calendar",
        filename="interview.ics",
        params={"method": "PUBLISH"},
    )
    return msg


def deliver(role, panel, mail):
    if not mail["to"]:
        return
    state = mode()
    mail.update(updated=time.time(), status=state)
    if state != "smtp":
        return
    mail.update(attempts=mail["attempts"] + 1, status="failed")
    try:
        msg = message(role, panel, mail)
        context = ssl.create_default_context()
        secure = os.getenv("SMTP_SECURITY", "starttls") == "ssl"
        host = os.environ["SMTP_HOST"]
        port = int(os.getenv("SMTP_PORT", "465" if secure else "587"))
        conn = (
            smtplib.SMTP_SSL(host, port, timeout=12, context=context)
            if secure
            else smtplib.SMTP(host, port, timeout=12)
        )
        with conn:
            if not secure:
                conn.starttls(context=context)
            if os.getenv("SMTP_USER"):
                conn.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            conn.send_message(msg)
            mail["status"] = "accepted"
    except (OSError, ValueError, smtplib.SMTPException):
        # Never store raw SMTP errors, which can contain addresses or credentials.
        return
