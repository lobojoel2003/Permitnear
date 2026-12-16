# Adding a state

Thank you! A state plugin is usually 100–200 lines plus fixtures.

## 1. Find the notices

Look for the page where the agency posts draft or proposed **air** permits for
public comment. Good signs: one listing page (or a few), a comment deadline per
notice, a facility address or an agency facility id, and links to the notice
documents. Note whether the agency also lists water and waste permits; your
parser must keep air permits only.

Check that automated access is allowed (robots.txt, terms of use). Permitnear
identifies itself honestly (`Permitnear/x.y.z (+repository URL)`), waits between
requests and never works around blocks.

## 2. Save fixtures

Save the listing page (and a few detail pages or PDF texts) under
`pipeline/tests/fixtures/<state>/`. Trim scripts and styles. Replace the names,
direct phone numbers and personal emails of individual agency staff with
placeholders; keep facility and company names, which are public record.

## 3. Write the plugin

Create `pipeline/src/permitnear/scrapers/<state>.py`:

```python
class TexasTCEQ(Scraper):
    id = "tx-tceq"                 # <state>-<agency>
    state = "TX"
    agency = "Texas Commission on Environmental Quality"
    agency_short = "TCEQ"
    homepage = "https://www.tceq.texas.gov/"
    list_url = "https://..."
    frs_program = None             # e.g. "LA-TEMPO" if notices carry an id EPA FRS knows
    min_expected = 1               # 0 if the listing can legitimately be empty

    def scrape(self) -> Iterator[RawNotice]:
        yield from parse_listing(self.http.get_text(self.list_url), self.list_url)
```

Rules for `parse_listing()` and friends:

- **Fail loudly.** If the table, headings or columns you rely on are missing,
  raise `PageStructureError`. Never return an empty list because a selector
  stopped matching. Map columns by their header text, not position.
- **Stable ids.** `source_id` must stay the same for the same notice across
  runs (agency notice id, or facility id + permit number + document name).
- **Dates** with `permitnear.text.dates.parse_date()` / `parse_range()`.
- **Stage**: `DRAFT`, `PROPOSED` (Title V sent to EPA), `HEARING` or `FINAL`
  (set `issued_on`).
- Fill what the agency gives: address, county, `county_fips`, coordinates,
  `comment_email`, `comment_url`, `comment_address`, `hearing_on`,
  `documents`, `description` (the agency's own words), `ej_community`.
- Pollutants: run `find_pollutants()` on the agency's description.

Register it in `scrapers/__init__.py` (`BUILTIN`) and in `pyproject.toml`
under `[project.entry-points."permitnear.scrapers"]`. A plugin can also live
in its own package and register the same entry point.

## 4. Test it

Add `pipeline/tests/test_<state>.py` like the existing ones: parse the
fixtures, assert real values from them, assert `PageStructureError` on a
redesigned page, and mock `scrape()` with `respx`. Then run it against the live
site:

```bash
permitnear check tx-tceq
```

```bash
permitnear scrape tx-tceq
```

## 5. Explainers

If the state uses permit names the classifier does not know (look at
`text/classify.py`), add a rule and a test. If a new permit kind is needed,
add English and Spanish text to `text/plain.py`.

Open a pull request with a sample of `permitnear scrape --json` output. Once
merged, the daily canary watches the new state too.
