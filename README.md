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
