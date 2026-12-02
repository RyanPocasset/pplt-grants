#!/usr/bin/env python3
"""Validate data/grants.json, keep internal notes off the public site, write data/grants.csv.

Run from anywhere:  python3 scripts/build_data.py

The weekly refresh writes data/grants.json from the team's tracker, then runs this.
It exits with an error (and changes nothing) if any record is malformed.
"""
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "grants.json"
CSV_OUT = ROOT / "data" / "grants.csv"

FIELDS = ["id", "program", "url", "funder", "amount", "next", "detail",
          "basis", "status", "geo", "theme", "added", "checked"]
STATUS = {"Apply now", "Next cycle", "Rolling / anytime",
          "Relationship / renew", "Partner route only", "Watch"}
BASIS = {"Confirmed", "Recurring", "Estimated", "Listed — verify", "Rolling", "TBD"}
DATE_FIELDS = ("next", "added", "checked")

# Sentences naming PPLT itself, its properties or partners are internal: drop them.
INTERNAL = re.compile(r"\b(PPLT|Pocasset Pokanoket|Wainer|Mello|DNRT|IPN|Tomaquag)\b", re.I)
# An amount that describes PPLT's own ask or award is replaced.
OWN_MONEY = re.compile(r"\b(ask|asked|requested|received|awarded to us)\b", re.I)


def scrub(text: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(s for s in sentences if s and not INTERNAL.search(s)).strip()


def check(rows):
    errors, seen, clean = [], set(), []
    if not isinstance(rows, list):
        return ["grants.json must be one JSON array"], []
    for i, raw in enumerate(rows):
        where = f"record {i + 1} ({raw.get('id', '?') if isinstance(raw, dict) else '?'})"
        if not isinstance(raw, dict):
            errors.append(f"{where}: not an object")
            continue
        missing = [f for f in FIELDS if f not in raw]
        extra = [f for f in raw if f not in FIELDS]
        if missing:
            errors.append(f"{where}: missing {', '.join(missing)}")
            continue
        if extra:
            errors.append(f"{where}: unexpected field(s) {', '.join(extra)}")
        rec = {f: "" if raw[f] is None else str(raw[f]).strip() for f in FIELDS}
        if not re.fullmatch(r"G\d{3,}", rec["id"]):
            errors.append(f"{where}: id must look like G001")
        if rec["id"] in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(rec["id"])
        if not rec["program"]:
            errors.append(f"{where}: program is empty")
        if not re.match(r"^https?://\S+$", rec["url"]):
            errors.append(f"{where}: url must be a full http(s) link")
        for f in DATE_FIELDS:
            v = rec[f]
            if not v:
                continue
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                errors.append(f"{where}: {f} must be YYYY-MM-DD or empty")
                continue
            try:
                date.fromisoformat(v)
            except ValueError:
                errors.append(f"{where}: {f} is not a real date")
        if rec["status"] not in STATUS:
            errors.append(f"{where}: status '{rec['status']}' is not one of {sorted(STATUS)}")
        if rec["basis"] not in BASIS:
            errors.append(f"{where}: basis '{rec['basis']}' is not one of {sorted(BASIS)}")
        rec["funder"] = scrub(rec["funder"])
        rec["detail"] = scrub(rec["detail"])
        amount = scrub(rec["amount"])
        rec["amount"] = amount if amount and not OWN_MONEY.search(amount) else "See funder page"
        clean.append(rec)
    return errors, clean


def main():
    try:
        rows = json.loads(SRC.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        sys.exit(f"Could not read {SRC}: {exc}")
    errors, clean = check(rows)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(f"{len(errors)} problem(s); nothing written.")
    clean.sort(key=lambda r: (r["next"] == "", r["next"], r["program"].lower()))
    SRC.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in clean) + "\n]\n",
                   encoding="utf-8")
    with CSV_OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(clean)
    print(f"OK: {len(clean)} grants -> data/grants.json, data/grants.csv")


if __name__ == "__main__":
    main()
