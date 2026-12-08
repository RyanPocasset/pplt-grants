#!/usr/bin/env python3
"""Check the four grant lists, keep internal notes off the public site, write the CSVs.

Run from anywhere:
    python3 scripts/build_data.py              # all four lists
    python3 scripts/build_data.py bank         # one list: nonprofit, bank, corporate or farm
    python3 scripts/build_data.py --today=2027-01-15 farm   # run the date check as of another day

Each weekly refresh edits one file, data/<list>.json, then runs this with that list's name.
It checks every record and, if anything is malformed, prints the problems and exits
with an error without writing anything.

It also runs a date check and prints a CHECK line for each date that needs a look on the
funder's page: a deadline that has passed, a next date that isn't written in the record's
text or reads there as an opening date, a weekday that doesn't match its date, a window that
should have opened, a confirmed deadline still marked for a later cycle, and the like.
CHECK lines don't stop the build. Numeric dates such as 04/01/2027 in any text field, and a
window that opens after it closes, are problems: spell the month out or fix the dates.
"""
import csv
import json
import re
import sys
import calendar
from datetime import date, datetime, timedelta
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


# ---- date check ---------------------------------------------------------------------------

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MON = (r"(?P<mon>Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?"
       r"|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?")
WD = (r"(?:(?P<wd>Monday|Mon|Tuesday|Tues|Tue|Wednesday|Wed|Thursday|Thurs|Thur|Thu|Friday|Fri"
      r"|Saturday|Sat|Sunday|Sun)\.?,?\s+)?")
# "Tue Dec 8, 2026", "Dec. 4", "May 1–31, 2027"
MONTH_DAY = re.compile(r"\b" + WD + MON + r"\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?\b"
                       r"(?:\s*[–-]\s*(?P<day2>\d{1,2})\b(?!\s*[:.]\d))?(?:,?\s+(?P<year>20\d{2}))?", re.I)
# "31st January 2027", "15 October"
DAY_MONTH = re.compile(r"\b(?P<day>\d{1,2})(?:st|nd|rd|th)?\s+" + MON + r"(?:,?\s+(?P<year>20\d{2}))?\b", re.I)
# 04/01/2027 or 4.1.27: day first in much of the world, month first in the U.S.
LAST_DAY = re.compile(r"\blast day of " + MON + r"(?:,?\s+(?P<year>20\d{2}))?\b", re.I)
NUMERIC_DATE = re.compile(r"(?<![\w/.$-])\d{1,2}[/.]\d{1,2}[/.](?:\d{4}|\d{2})(?![\w/.])")
# words that make the date after them an opening date, not a deadline
OPENING = re.compile(r"(\b(re)?open(s|ed|ing)?(\s+(on|in|again))?|\bclosed until|\bstarts?|\bbegins?)\W*$", re.I)
PROJECTED = re.compile(r"\b(projected|estimated)\s+from\b", re.I)
PROJECTED_BASIS = {"Estimated", "Recurring", "Expected"}
SKIP_TEXT = {"id", "url", "next", "opens", "added", "checked"}
TAB = {"nonprofit": "Grant opportunities", "bank": "Bank foundations", "corporate": "Corporate & retail",
       "farm": "Farm funding"}
STOP = {"the", "of", "and", "for", "a", "an", "in", "on", "to", "grant", "grants", "program", "programs", "fund"}
STATE_NAMES = [("rhode island", "ri"), ("massachusetts", "ma"), ("connecticut", "ct")]


def same_url(u):
    return re.sub(r"^https?://(www\.)?", "", u.strip().lower()).rstrip("/")


def name_words(p):
    p = re.sub(r"\(.*?\)", " ", p.lower())
    for full, short in STATE_NAMES:
        p = p.replace(full, short)
    return {w for w in re.findall(r"[a-z0-9]+", p) if w not in STOP}


def text_of(name, r):
    fields = ["detail"] if name == "nonprofit" else ["what", "cycle", "detail", "steps"]
    return " ".join(r.get(f, "") for f in fields if f in LISTS[name]["fields"])


def mentions(text, iso):
    d = date.fromisoformat(iso)
    return any((x[2], x[3]) == (d.month, d.day) and x[4] in (None, d.year) for x in text_dates(text))


def cross_checks(name, rows, others):
    """A program listed on two tabs should carry the same next date on both."""
    checks = []
    for r in rows:
        mine = name_words(r["program"])
        for other, orows in others.items():
            for o in orows:
                theirs = name_words(o["program"])
                small = min(len(mine), len(theirs))
                if not ((small >= 2 and (mine <= theirs or theirs <= mine))
                        or (same_url(r["url"]) == same_url(o["url"]) and len(mine & theirs) >= 2)):
                    continue
                a, b = r.get("next", ""), o.get("next", "")
                if a == b:
                    continue
                # a blank next date only conflicts with a date the funder has posted
                if not (a and b) and (r if a else o).get("basis") != "Confirmed":
                    continue
                # a difference the text accounts for (one record writes the other's date) is fine
                if (b and mentions(text_of(name, r), b)) or (a and mentions(text_of(other, o), a)):
                    continue
                them = nice(date.fromisoformat(b)) if b else "no date"
                me = nice(date.fromisoformat(a)) if a else "no date"
                checks.append(f"{name} {r['id']} {r['program'][:60]}: the {TAB[other]} tab lists this "
                              f"program ({o['id']}) with next date {them}; this record has {me}. Check "
                              f"the funder's page and make them agree, or write the other date into "
                              f"this record's text and say why they differ.")
    return checks


def today_ny():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/New_York")).date()
    except Exception:
        return (datetime.utcnow() - timedelta(hours=5)).date()


def nice(d):
    return f"{d:%b} {d.day}, {d.year}"


def text_dates(text):
    """Dates written with a month name: (start, end, month, day, year or None, weekday or None, range end?)."""
    found, spans = [], []
    for m in MONTH_DAY.finditer(text):
        mon, year = MONTHS[m.group("mon")[:3].lower()], m.group("year")
        year = int(year) if year else None
        found.append((m.start(), m.end(), mon, int(m.group("day")), year, m.group("wd"), False))
        if m.group("day2"):
            found.append((m.start(), m.end(), mon, int(m.group("day2")), year, None, True))
        spans.append((m.start(), m.end()))
    for m in DAY_MONTH.finditer(text):
        if any(s < m.end() and m.start() < e for s, e in spans):
            continue
        year = int(m.group("year")) if m.group("year") else None
        found.append((m.start(), m.end(), MONTHS[m.group("mon")[:3].lower()], int(m.group("day")),
                      year, None, False))
    for m in LAST_DAY.finditer(text):  # "the last day of February"
        mon = MONTHS[m.group("mon")[:3].lower()]
        year = int(m.group("year")) if m.group("year") else None
        days = {calendar.monthrange(year or y, mon)[1] for y in (2027, 2028)}
        if year:
            days = {calendar.monthrange(year, mon)[1]}
        for d in sorted(days):
            found.append((m.start(), m.end(), mon, d, year, None, False))
    return sorted(found)


def date_checks(name, rows, today):
    """Return (problems, checks) for one list. Problems stop the build; checks are things to verify."""
    problems, checks = [], []
    text_fields = ["detail"] if name == "nonprofit" else ["what", "cycle", "detail", "steps"]
    text_fields = [f for f in text_fields if f in LISTS[name]["fields"]]
    for r in rows:
        tag = f"{name} {r['id']} {r['program'][:60]}"
        for f, v in r.items():
            if f in SKIP_TEXT or not isinstance(v, str):
                continue
            for m in NUMERIC_DATE.finditer(v):
                problems.append(f"{tag}: {f} writes a date as {m.group(0)}. Spell the month out: some "
                                f"funders write dates day first and some month first.")
        nxt = date.fromisoformat(r["next"]) if r.get("next") else None
        opn = date.fromisoformat(r["opens"]) if r.get("opens") else None
        if nxt and opn and opn > nxt:
            problems.append(f"{tag}: the window opens {nice(opn)}, after its deadline {nice(nxt)}.")
        found = [(f,) + d for f in text_fields for d in text_dates(r.get(f, ""))]
        for f, s, e, mon, day, year, wd, _ in found:
            if not wd:
                continue
            if year is None and nxt and (nxt.month, nxt.day) == (mon, day):
                year = nxt.year
            if year is None:
                continue
            try:
                real = date(year, mon, day)
            except ValueError:
                checks.append(f"{tag}: {f} has an impossible date ({r[f][s:e]}).")
                continue
            if WEEKDAYS[real.weekday()] != wd[:3].lower():
                checks.append(f"{tag}: {f} says {r[f][s:e]}, but {nice(real)} is a {real:%A}.")
        if nxt:
            days_out = (nxt - today).days
            # a projected date may be written as the past deadline it repeats (same month and day)
            projected = r["basis"] in PROJECTED_BASIS
            hits = [x for x in found if (x[3], x[4]) == (nxt.month, nxt.day)
                    and (x[5] in (None, nxt.year) or (projected and x[5] < nxt.year))]
            if not hits:
                checks.append(f"{tag}: the next date ({nice(nxt)}) isn't written in {' or '.join(text_fields)}. "
                              + ("Say which past deadline it's projected from."
                                 if r["basis"] in PROJECTED_BASIS else
                                 "Confirm the deadline on the funder's page and state it in words."))
            else:
                def opening(hit):
                    f, s = hit[0], hit[1]
                    if hit[7]:
                        return False
                    prev = max([x[2] for x in found if x[0] == f and x[2] <= s] or [0])
                    return bool(OPENING.search(r[f][prev:s]))
                if all(opening(h) for h in hits):
                    checks.append(f"{tag}: the next date ({nice(nxt)}) reads as an opening date in the text. "
                                  f"The next date should be the deadline"
                                  + ("; an opening date goes in opens." if name != "nonprofit" else "."))
            if days_out < 0:
                checks.append(f"{tag}: the next date ({nice(nxt)}) has passed. Roll it to the next posted "
                              f"date, or change the status.")
            elif days_out > 450:
                checks.append(f"{tag}: the next date ({nice(nxt)}) is more than 15 months out. Check the year.")
            if name == "nonprofit":
                if r["status"] == "Next cycle" and r["basis"] == "Confirmed" and days_out <= 60:
                    checks.append(f"{tag}: a confirmed deadline {days_out} days out is marked Next cycle. "
                                  f"If the call is open or opens soon, Triage should be Apply now.")
                if r["status"] == "Apply now" and days_out > 180:
                    checks.append(f"{tag}: marked Apply now, but the deadline is {days_out} days out. "
                                  f"Check the Triage.")
        if name != "nonprofit" and opn:
            if r["status"] == "Opens later" and opn <= today and (not nxt or nxt >= today):
                checks.append(f"{tag}: the window was due to open {nice(opn)}. If it's open, set Open now.")
            if r["status"] == "Open now" and opn > today:
                checks.append(f"{tag}: marked Open now, but the window opens {nice(opn)}.")
        basis_text = " ".join(r.get(f, "") for f in text_fields)
        if r["basis"] == "Confirmed" and PROJECTED.search(basis_text):
            checks.append(f"{tag}: the date basis is Confirmed, but the text says the date is projected.")
    return problems, checks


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
    today, names = today_ny(), []
    for arg in argv:
        if arg.startswith("--today="):
            today = date.fromisoformat(arg.split("=", 1)[1])
        else:
            names.append(arg)
    names = names or list(LISTS)
    unknown = [n for n in names if n not in LISTS]
    if unknown:
        sys.exit(f"Unknown list {', '.join(unknown)}. Use: {', '.join(LISTS)}")
    errors, ready, checks = [], {}, []
    for name in names:
        src = DATA / f"{name}.json"
        try:
            rows = json.loads(src.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Could not read {src.relative_to(ROOT)}: {exc}")
            continue
        errs, clean = check(name, rows)
        errors += errs
        if not errs:
            problems, found = date_checks(name, clean, today)
            errors += problems
            checks += found
            others = {}
            for other in LISTS:
                if other == name:
                    continue
                try:
                    others[other] = json.loads((DATA / f"{other}.json").read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    pass
            checks += cross_checks(name, clean, others)
        ready[name] = order(name, clean)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(f"{len(errors)} problem(s); nothing written.")
    for line in checks:
        print("CHECK " + line)
    for name, rows in ready.items():
        write(name, rows)
        print(f"OK: {len(rows)} programs -> data/{name}.json, data/{name}.csv")
    print(f"Date check as of {nice(today)}: "
          + (f"{len(checks)} date(s) to verify on the funder's page (CHECK lines above)." if checks
             else "nothing to verify."))


if __name__ == "__main__":
    main(sys.argv[1:])
