"""Build data/seed_seen.json from the private job log (job-log.md, not committed).

Usage:  python scripts/build_seed.py job-log.md

Extracts:
  - every URL in the log (table links and links in notes)
  - "company|title" pairs from the markdown table
  - requisition / job ids mentioned anywhere (J-00351686, R-10067411, R0347561,
    JR_00148260, Greenhouse/Allseas/LinkedIn numeric ids, Lever id prefixes, Booking reqs)
Only these keys go into the public repo - no statuses, names, notes or contact details.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ID_PATTERNS = [
    r"\bJ-?\d{8}\b",            # ASML
    r"\bR-\d{8}\b",             # NXP
    r"\bR0\d{6}\b",             # Thales
    r"\bJR_\d{8}\b",            # Rabobank
    r"(?<![\w.,€-])\d{6,11}(?![\d.,])",   # Greenhouse, Allseas, Sioux, ING, Magnet, LinkedIn ...
    r"\b(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{8}\b(?!-)",  # Lever id prefixes (38bcb97c), not full UUIDs
]
# never publish links to personal files or mailboxes
PRIVATE_URL = re.compile(r"(drive|docs|mail)\.google\.com|dropbox|onedrive|icloud", re.I)
SHORT_ID_CONTEXT = re.compile(r"(?:req|jobs/|Booking\.com[^|\n]{0,80}?)\s*(\d{5})\b", re.I)


def build(text: str) -> dict:
    urls = sorted({u.rstrip(").,;") for u in re.findall(r"https?://[^\s|)>\]]+", text)
                   if not PRIVATE_URL.search(u)})
    company_titles = set()
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and re.match(r"\d{4}-\d{2}-\d{2}$", cells[0]):
            title, company = cells[1], cells[2]
            company = re.split(r",| via | / |\(", company)[0].strip()
            title = re.sub(r"\s*\(.*?\)\s*", " ", title).strip()
            for t in re.split(r"\s+[–-]\s+|\s+/\s+", title) + [title]:
                if t == title or len(t) >= 15:
                    company_titles.add(f"{company}|{t}")
    ids = set()
    for pat in ID_PATTERNS:
        ids.update(re.findall(pat, text))
    short_ids = set(SHORT_ID_CONTEXT.findall(text))
    # Drop numbers that are obviously not ids (years, salaries written without separators).
    ids = {i for i in ids if not re.fullmatch(r"20\d{2}", i)}
    return {"urls": urls, "company_titles": sorted(company_titles),
            "id_tokens": sorted(ids), "short_ids": sorted(short_ids)}


def main() -> int:
    log = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "job-log.md")
    seed = build(log.read_text(encoding="utf-8"))
    out = ROOT / "data" / "seed_seen.json"
    out.write_text(json.dumps(seed, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{out}: {len(seed['urls'])} urls, {len(seed['company_titles'])} company|title, "
          f"{len(seed['id_tokens'])} ids, {len(seed['short_ids'])} short ids")
    return 0


if __name__ == "__main__":
    sys.exit(main())
