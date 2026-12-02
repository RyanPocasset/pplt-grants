# PPLT grant opportunities

A public list of grant and funding opportunities for land, water, food and cultural work in Rhode Island, Massachusetts and Connecticut, kept by the Pocasset Pokanoket Land Trust (PPLT) Land Division.

Live site (once GitHub Pages is on): https://ryanpocasset.github.io/pplt-grants/

## How it stays current

- The team tracks grants in a private Claude Sheet: status, owners, notes, amounts requested and awarded. None of those team fields come here.
- Every Monday a scheduled Claude task re-checks deadlines against funder pages and adds new grants to the Sheet. It then writes the public columns to `data/grants.json`, runs `scripts/build_data.py` and pushes the result.
- `build_data.py` checks every record (ids, links, dates, allowed labels), drops any sentence that names PPLT's own plans, properties or partners, and writes `data/grants.csv`. If a record is malformed it stops and changes nothing.

## Files

| Path | What it is |
| --- | --- |
| `index.html` | The site: figures, a 12-month deadline strip and a filterable list. No build step. |
| `data/grants.json` | One record per line: id, program, url, funder, amount, next, detail, basis, status, geo, theme, added, checked. |
| `data/grants.csv` | The same list as a spreadsheet download. Generated; don't edit by hand. |
| `scripts/build_data.py` | Validator and CSV writer. Run it after any edit to `grants.json`. |

## Turn on GitHub Pages

Settings → Pages → Build and deployment → Source: **Deploy from a branch** → Branch: **main**, folder **/ (root)** → Save. The site is public on the internet even if the repository is private.

## Preview locally

```sh
python3 scripts/build_data.py
python3 -m http.server 8000
# open http://localhost:8000
```

## Reading the dates

- **Confirmed**: on the funder's page.
- **Recurring**: the same date every year.
- **Estimated**: projected from the last cycle; the new call isn't out yet.
- **Listed — verify**: from a secondary list (the RI Land Trust Council's).
- **Rolling / TBD**: no fixed deadline.

Confirm every date with the funder before you plan around it.
