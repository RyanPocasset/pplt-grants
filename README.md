# PPLT Grants & Funding

Four funding lists in one site, one tab each, produced by PPLT AGIKS (Pocasset Pokanoket Land Trust).

Live site: https://ryanpocasset.github.io/pplt-grants/

| Tab | Link | Data file | What it lists |
| --- | --- | --- | --- |
| Grant opportunities | `#grants` | `data/nonprofit.json` | Grants for land, water, food and cultural work in RI, MA and CT: the public columns of the team's grant tracker |
| Bank foundations | `#bank` | `data/bank.json` | Bank, credit union and Farm Credit giving for nonprofits in RI, southeastern MA and eastern CT |
| Corporate & retail | `#corporate` | `data/corporate.json` | Company, store, utility, insurer, casino and sports-team giving for nonprofits in the same area, plus national brand programs |
| Farm funding | `#farm` | `data/farm.json` | Grants, cost-share, loans and other money farmers themselves can apply for in RI, MA and CT |

Link straight to a tab by adding its name: `https://ryanpocasset.github.io/pplt-grants/#farm`.

## How it stays current

- A scheduled Claude task refreshes each list once a week: farm funding and grant opportunities on Mondays, bank foundations on Tuesdays, corporate and retail on Wednesdays.
- Each run re-checks deadlines against funders' own pages, adds new programs, edits only its own `data/<list>.json`, runs `python3 scripts/build_data.py <list>` and commits only files under `data/`.
- The grant opportunities list comes from the team's private Claude Sheet. Team fields (status, owners, notes, amounts requested and awarded, fit notes, contacts) never come here.
- `scripts/build_data.py` checks every record (ids, links, dates, allowed labels), keeps text about PPLT's own plans, properties and partners off the site, sorts the list and writes the matching CSV. If anything is malformed it prints the problems and writes nothing.
- It also runs a date check (below). Each weekly run resolves every `CHECK` line on the funder's page before publishing, and lists any it can't settle for a person to look at.

## Date check

Some funders write dates day first: the Mohamed bin Zayed fund's `04/01/2027` is January 4, not April 1. So the build refuses any numeric date like that in a record's text, and every date is written with the month spelled out.

After validating, the build prints a `CHECK` line, without blocking, for any record whose dates need a second look:

- the next date isn't written in the record's text (an estimate has to name the past deadline it repeats, same month and day)
- a weekday doesn't match its date ("Tue Jan 31, 2027" when Jan 31, 2027 is a Sunday)
- the next date has passed, or is more than 15 months out
- the next date reads as an opening date ("opens Jan 4") rather than a deadline
- the status doesn't fit the dates (open before the window opens, Next cycle with a confirmed deadline weeks away)
- another tab lists the same program with a different date, and neither record's text explains it

It ends with `Date check as of <today>: nothing to verify.` or a count of dates to verify. `--today=YYYY-MM-DD` runs it as of another day.

## Files

| Path | What it is |
| --- | --- |
| `index.html` | The site: four tabs, each with figures, a 12-month deadline strip, filters and program cards. No build step. |
| `data/<list>.json` | One record per line. Field rules are in `scripts/build_data.py`. |
| `data/<list>.csv` | The same list as a spreadsheet download. Generated; don't edit by hand. |
| `scripts/build_data.py` | Validator and CSV writer. Run it after any edit to a data file. |

## Preview locally

```sh
python3 scripts/build_data.py          # all four lists
python3 -m http.server 8000
# open http://localhost:8000
```

## Reading the dates

Grant opportunities: **Confirmed** is on the funder's page, **Recurring** is the same date every year, **Estimated** is projected from the last cycle, **Listed — verify** comes from a secondary list (the RI Land Trust Council's), and **Rolling / TBD** has no fixed deadline.

Bank, corporate and farm lists: **Confirmed** dates are posted by the funder, **Expected** dates follow last year's pattern, **Rolling** programs take requests anytime, and **TBD** means no date is announced.

Confirm every date with the funder before you plan around it.

## License

© 2026 Pocasset Pokanoket Land Trust. All rights reserved. You're welcome to use the site, link to it and embed it unchanged with its credit; the code, text and data aren't licensed for reuse without permission. Third-party data and libraries keep their own terms. See [`LICENSE`](LICENSE).
