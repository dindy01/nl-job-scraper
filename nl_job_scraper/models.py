"""The one job shape every source returns."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone


def make_job(source: str, company: str, job_id, title, url, location=None, posted=None) -> dict:
    return {
        "id": f"{source}:{company}:{job_id}",
        "company": company,
        "title": clean(title),
        "url": url,
        "location": clean(location) or "",
        "posted": posted or None,
        "source": source,
    }


def clean(text) -> str:
    if text is None:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def iso_date(value) -> str | None:
    """Turn ISO strings, epoch millis or seconds into YYYY-MM-DD."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        secs = value / 1000 if value > 10**11 else value
        return datetime.fromtimestamp(secs, tz=timezone.utc).date().isoformat()
    m = re.match(r"(\d{4}-\d{2}-\d{2})", str(value))
    return m.group(1) if m else None


def workday_posted(text: str | None, today: date | None = None) -> str | None:
    """Workday says 'Posted Today', 'Posted Yesterday', 'Posted 3 Days Ago', 'Posted 30+ Days Ago'."""
    if not text:
        return None
    today = today or datetime.now(timezone.utc).date()
    t = text.lower()
    if "today" in t:
        return today.isoformat()
    if "yesterday" in t:
        return (today - timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\+?\s*day", t)
    if m:
        return (today - timedelta(days=int(m.group(1)))).isoformat()
    return None
