#!/usr/bin/env python3
"""Check the four grant lists, keep internal notes off the public site, write the CSVs.

Run from anywhere:
    python3 scripts/build_data.py              # all four lists
    python3 scripts/build_data.py bank         # one list: nonprofit, bank, corporate or farm

Each weekly refresh edits one file, data/<list>.json, then runs this with that list's name.
It checks every record and, if anything is malformed, prints the problems and exits
with an error without writing anything.
"""
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

# Text naming PPLT itself, its properties or partners is internal. The nonprofit list is written
# from the team's tracker, so such sentences are dropped there; the other lists must not have any.
INTERNAL = re.compile(r"\b(PPLT|Pocasset Pokanoket|Wainer|Mello|DNRT|IPN|Tomaquag)\b", re.I)
# An amount that describes PPLT's own ask or award is replaced.
OWN_MONEY = re.compile(r"\b(ask|asked|requested|received|awarded to us)\b", re.I)

STATES = ["RI", "MA", "CT"]
AGIKS_BASIS = ["Confirmed", "Expected", "Rolling", "TBD"]

LISTS = {
    "nonprofit": {
        "prefix": "G",
        "fields": ["id", "program", "url", "funder", "amount", "next", "detail",
                   "basis", "status", "geo", "theme", "added", "checked"],
        "dates": ["next", "added", "checked"],
        "required": ["program"],
        "url": (r"^https?://\S+$", "http(s)"),
        "enums": {
            "status": ["Apply now", "Next cycle", "Rolling / anytime",
                       "Relationship / renew", "Partner route only", "Watch"],
            "basis": ["Confirmed", "Recurring", "Estimated", "Listed — verify", "Rolling", "TBD"],
        },
        "lists": {},
    },
    "bank": {
        "prefix": "B",
        "fields": ["id", "program", "url", "funder", "kind", "what", "amount", "states", "area",
                   "who", "focus", "how", "status", "next", "opens", "basis", "cycle", "detail",
                   "steps", "contact", "added", "checked"],
        "dates": ["next", "opens", "added", "checked"],
        "required": ["program", "funder", "what", "amount", "area", "who", "cycle", "detail",
                     "steps", "contact", "added", "checked"],
        "url": (r"^https://\S+$", "https"),
        "enums": {
            "kind": ["Bank", "Credit union", "Farm Credit"],
            "how": ["Online application", "Letter of inquiry first", "Email or mail", "Invitation only"],
            "status": ["Open now", "Opens later", "Apply anytime", "Watch"],
            "basis": AGIKS_BASIS,
        },
        "lists": {
            "states": (STATES, 1),
            "focus": (["Basic needs & food security", "Housing", "Education & youth",
                       "Workforce & jobs", "Financial education",
                       "Small business & economic development", "Community development",
                       "Health & human services", "Arts & culture", "Environment & conservation",
                       "Agriculture & food systems", "Veterans & military", "Capacity building"], 1),
        },
    },
    "corporate": {
        "prefix": "C",
        "fields": ["id", "program", "url", "funder", "kind", "reach", "gives", "what", "amount",
                   "states", "area", "who", "focus", "how", "status", "next", "opens", "basis",
                   "cycle", "detail", "steps", "contact", "added", "checked"],
        "dates": ["next", "opens", "added", "checked"],
        "required": ["program", "funder", "what", "amount", "area", "who", "cycle", "detail",
                     "steps", "contact", "added", "checked"],
        "url": (r"^https://\S+$", "https"),
        "enums": {
            "kind": ["Outdoor brand", "Food & drink brand", "Consumer brand", "Grocery", "Retail",
                     "Casino & sports", "Utility", "Insurance & finance", "Health", "Telecom",
                     "Manufacturer"],
            "reach": ["National", "Northeast"],
            "how": ["Online application", "Letter of inquiry first", "Email or mail",
                    "Through a local store", "Employee nomination", "Invitation only"],
            "status": ["Open now", "Opens later", "Apply anytime", "Invitation only", "Watch"],
            "basis": AGIKS_BASIS,
        },
        "lists": {
            "gives": (["Cash grants", "In-kind", "Sponsorships", "Cause marketing"], 1),
            "states": (STATES, 1),
            "focus": (["Basic needs & food security", "Housing", "Education & youth",
                       "Workforce & jobs", "Community development", "Health & human services",
                       "Arts & culture", "Environment & conservation", "Agriculture & food systems",
                       "Climate & energy", "Outdoor recreation & access", "Indigenous communities",
                       "Social & environmental justice", "Older adults", "Veterans & military",
                       "Animal welfare", "Public safety & fire", "Broad community needs"], 1),
        },
    },
    "farm": {
        "prefix": "F",
        "fields": ["id", "program", "url", "funder", "what", "type", "amount", "match", "who",
                   "area", "for", "uses", "status", "next", "opens", "basis", "detail", "steps",
                   "contact", "added", "checked"],
        "dates": ["next", "opens", "added", "checked"],
        "required": ["program", "funder", "what", "amount", "who", "detail", "steps", "contact",
                     "added", "checked"],
        "url": (r"^https://\S+$", "https"),
        "enums": {
            "type": ["Grant", "Cost-share", "Loan", "Disaster & risk", "Tax & bill savings",
                     "Land protection"],
            "area": ["Federal", "Northeast", "National", "Rhode Island", "Massachusetts",
                     "Connecticut"],
            "status": ["Open now", "Opens later", "Apply anytime", "Watch"],
            "basis": AGIKS_BASIS,
        },
        "lists": {
            "for": (["Beginning", "Young (40 or under)", "Veteran", "BIPOC & Indigenous", "Organic",
                     "Dairy", "Livestock", "Fruit & vegetable", "Shellfish & aquaculture",
                     "Woodland", "Urban"], 0),
            "uses": (["Equipment & buildings", "Conservation & soil", "Energy", "Land & succession",
                      "Processing & value-added", "Marketing & sales", "Disaster & losses",
                      "Operating costs", "On-farm research", "Food safety & certification",
                      "Business planning"], 1),
        },
    },
}


def scrub(text: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(s for s in sentences if s and not INTERNAL.search(s)).strip()


def check(name, rows):
    spec = LISTS[name]
    fields, prefix = spec["fields"], spec["prefix"]
    errors, seen, clean = [], set(), []
    if not isinstance(rows, list):
        return [f"{name}.json must be one JSON array"], []
    for i, raw in enumerate(rows):
        where = f"{name} record {i + 1} ({raw.get('id', '?') if isinstance(raw, dict) else '?'})"
        if not isinstance(raw, dict):
            errors.append(f"{where}: not an object")
            continue
        missing = [f for f in fields if f not in raw]
        extra = [f for f in raw if f not in fields]
        if missing:
            errors.append(f"{where}: missing {', '.join(missing)}")
            continue
        if extra:
            errors.append(f"{where}: unexpected field(s) {', '.join(extra)}")
        rec = {}
        for f in fields:
            v = raw[f]
            if f in spec["lists"]:
                if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                    errors.append(f"{where}: {f} must be a list of labels")
                    v = []
                rec[f] = [x.strip() for x in v]
            else:
                rec[f] = "" if v is None else str(v).strip()
        if not re.fullmatch(prefix + r"\d{3,}", rec["id"]):
            errors.append(f"{where}: id must look like {prefix}001")
        if rec["id"] in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(rec["id"])
        for f in spec["required"]:
            if not rec[f]:
                errors.append(f"{where}: {f} is empty")
        pattern, kind = spec["url"]
        if not re.match(pattern, rec["url"]):
            errors.append(f"{where}: url must be a full {kind} link")
        for f in spec["dates"]:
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
        for f, allowed in spec["enums"].items():
            if rec[f] not in allowed:
                errors.append(f"{where}: {f} '{rec[f]}' is not one of: {', '.join(allowed)}")
        for f, (allowed, least) in spec["lists"].items():
            bad = [x for x in rec[f] if x not in allowed]
            if bad:
                errors.append(f"{where}: {f} has label(s) not allowed: {', '.join(bad)}")
            if len(set(rec[f])) != len(rec[f]):
                errors.append(f"{where}: {f} repeats a label")
            if len(rec[f]) < least:
                errors.append(f"{where}: {f} needs at least one label")
        if name == "nonprofit":
            rec["funder"] = scrub(rec["funder"])
            rec["detail"] = scrub(rec["detail"])
            amount = scrub(rec["amount"])
            rec["amount"] = amount if amount and not OWN_MONEY.search(amount) else "See funder page"
        else:
            if rec["status"] == "Open now" and not rec["next"]:
                errors.append(f"{where}: status Open now needs a next date (the deadline)")
            for f in fields:
                v = rec[f]
                text = " ".join(v) if isinstance(v, list) else v
                hit = INTERNAL.search(text)
                if hit:
                    errors.append(f"{where}: {f} mentions '{hit.group(0)}'; describe the program only")
        clean.append(rec)
    return errors, clean


def order(name, rows):
    if name == "nonprofit":
        return sorted(rows, key=lambda r: (r["next"] == "", r["next"], r["program"].lower()))
    rank = {s: i for i, s in enumerate(LISTS[name]["enums"]["status"])}
    return sorted(rows, key=lambda r: (rank[r["status"]], r["next"] == "", r["next"],
                                       r["program"].lower()))


def write(name, rows):
    fields = LISTS[name]["fields"]
    path = DATA / f"{name}.json"
    path.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n",
                    encoding="utf-8")
    with (DATA / f"{name}.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow({f: "; ".join(r[f]) if isinstance(r[f], list) else r[f] for f in fields})


def main(argv):
    names = argv or list(LISTS)
    unknown = [n for n in names if n not in LISTS]
    if unknown:
        sys.exit(f"Unknown list {', '.join(unknown)}. Use: {', '.join(LISTS)}")
    errors, ready = [], {}
    for name in names:
        src = DATA / f"{name}.json"
        try:
            rows = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Could not read {src.relative_to(ROOT)}: {exc}")
            continue
        errs, clean = check(name, rows)
        errors += errs
        ready[name] = order(name, clean)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(f"{len(errors)} problem(s); nothing written.")
    for name, rows in ready.items():
        write(name, rows)
        print(f"OK: {len(rows)} programs -> data/{name}.json, data/{name}.csv")


if __name__ == "__main__":
    main(sys.argv[1:])
