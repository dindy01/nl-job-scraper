# nl-job-scraper

A job scraper for Dutch employers that uses no LLM tokens. Every weekday at 05:30 UTC a GitHub
Action pulls the job lists of ~35 employers straight from their applicant-tracking systems,
keeps only Netherlands roles that aren't obviously senior, and commits the jobs it hasn't
seen before to [`data/new_jobs.json`](data/new_jobs.json). A cheap Claude task reads that file
later and does the real matching, so the expensive "go and look at 35 career sites" step
costs nothing.

## How it works

```
companies.yaml ──► one source module per ATS ──► prefilter ──► diff vs seen_ids ──► data/
                   (greenhouse, lever, workday…)  (NL, not     (+ seed from the
                                                   senior)      manual job log)
```

1. **Fetch** – `nl_job_scraper/sources/` has one module per ATS type. Each returns the same dict:
   `{id, company, title, url, location, posted, source}`, where `id = "<source>:<company>:<job id>"`.
   Where a site has a hidden JSON endpoint (the one its own search page calls), that is used
   instead of HTML.

   | type | used for | endpoint |
   |---|---|---|
   | `greenhouse` | Adyen, Databricks, IMC, Catawiki, Elastic, Bloomreach | `boards-api.greenhouse.io/v1/boards/<slug>/jobs` |
   | `lever` | TomTom (EU), Mendix | `api(.eu).lever.co/v0/postings/<slug>?mode=json` |
   | `ashby` | Prosus | `api.ashbyhq.com/posting-api/job-board/<slug>` |
   | `recruitee` | MIcompany, Itility, bunq, DeepHealth, Sqills, Vesper, Wolfpack, Infomedics, BIMcollab | `<slug>.recruitee.com/api/offers/` |
   | `smartrecruiters` | KPN, Bosch | `api.smartrecruiters.com/v1/companies/<slug>/postings` |
   | `workday` | NXP, Philips, Signify, Thales, Rabobank | `POST <host>/wday/cxs/<tenant>/<site>/jobs`, Netherlands facet, paginated by 20 |
   | `phenom` (fallback) | Philips, Signify, Thales | `POST <careers site>/widgets` (refineSearch, country = Netherlands) – used only when Workday fails |
   | `jibe` | Booking.com | `jobs.booking.com/api/jobs?location=Netherlands` |
   | `sitecore` | ASML | anonymous token from `asml.com/api/search-token` → Sitecore Search, country = Netherlands |
   | `getnoticed` | VDL | `werkenbijvdl.nl/en/api/vacancy/` (English posts only) |
   | `sitemap` | Optiver | job URLs in `optiver.com/sitemap.xml` (city is in the URL) |
   | `html` | Prodrive, DAF, Sioux, ING, Allseas, Ridder | requests + BeautifulSoup, one small parser per site |

2. **Prefilter** (`filters.py`, deliberately loose) – keeps a job if its location is in the
   Netherlands (country name/code, or a known Dutch city) and its title has none of:
   *senior, sr, lead, principal, staff, manager, director, head of*. Sources that are already
   limited to the Netherlands (`nl_only: true`) skip the location check.
3. **Diff** – `data/seen_ids.json` holds every id ever kept. Only ids not in it are written to
   `data/new_jobs.json` (overwritten on every run, so it only ever holds that day's new jobs).
   `data/seed_seen.json` silences jobs that were already handled by hand (matched by URL,
   company + title, or a requisition id), so the old backlog isn't reported again.
4. **Health and stats** – `data/health.json` and one new row in `data/stats.csv` (see below).

**Workday and GitHub runners.** Workday's `wd3` cluster sometimes answers GitHub's runner IPs
with HTTP 429. The scraper then waits (Retry-After, or 20 s / 40 s) and, for companies with a
`phenom:` block, switches to the company's Phenom careers site, which serves the same
Workday jobs with the same requisition ids and URLs. `health.json` then shows `ok` with the
message `via Phenom fallback (...)`. Phenom lags Workday by a few days for brand-new postings.
Rabobank has no usable front end (rabobank.jobs refuses scripts), so it shows `error` on
days when Workday refuses the runner.

Politeness: one request per page, a 1 s pause before every request, a clear User-Agent,
30 s timeouts and 2 retries. A full run is ~70 requests and takes about 2 minutes.
LinkedIn and Indeed are not scraped (their terms forbid it); nothing here logs in or gets
around a CAPTCHA.

## Files in `data/`

| file | what |
|---|---|
| `new_jobs.json` | jobs first seen in the latest run – the only thing the Claude task needs to read |
| `health.json` | per-company status of the latest run |
| `stats.csv` | one row per run: `date, companies_ok, companies_failed, jobs_fetched, new_jobs, new_jobs_json_chars, est_tokens` |
| `seen_ids.json` | every job id kept so far |
| `seed_seen.json` | URLs / titles / ids from the manual job log, built by `scripts/build_seed.py` |

`est_tokens = new_jobs_json_chars / 4` – roughly what the Claude task pays to read
`new_jobs.json`.

## Reading `health.json`

```json
{
  "generated": "2026-12-04T05:31:12+00:00",
  "summary": {"companies_ok": 35, "companies_failed": 0, "jobs_fetched": 2860, "jobs_kept": 720,
              "new_jobs": 12, "silenced_by_seed": 0, "requests": 71},
  "alerts": [],
  "companies": {
    "ASML": {"status": "ok", "count": 103, "kept_nl_non_senior": 71, "previous_count": 101,
             "message": "", "last_ok": "2026-12-04T05:31:12+00:00", ...}
  },
  "manual": {"LinkedIn": "Not scraped on purpose (ToS)..."}
}
```

* `status: ok` – the company returned jobs.
* `status: zero_results` – the company returned **0** jobs. If `previous_count` was > 0 the
  message says so: the site probably changed and the scraper needs fixing.
* `status: error` – the request or parsing failed; `message` has the exception. One broken
  company never stops the others.
* `count` is the raw number of jobs fetched; `kept_nl_non_senior` is what's left after the prefilter.
* `alerts` lists every company that isn't `ok` – the first thing to look at.
* `last_ok` tells you how long a broken company has been broken.

## Adding a company

1. Find what the careers page really calls. Open it with the browser dev tools → Network →
   Fetch/XHR and search for a job title. Typical giveaways: `boards-api.greenhouse.io`,
   `api.lever.co`, `myworkdayjobs.com/wday/cxs/...`, `recruitee.com/api/offers`,
   `api.smartrecruiters.com`, `api.ashbyhq.com`.
2. Add an entry to `companies.yaml`:

   ```yaml
   - name: Example BV
     type: greenhouse          # or lever / ashby / recruitee / smartrecruiters / workday / ...
     slug: examplebv
     verified: 2026-12-04
   ```

   Per-type keys:
   * `lever`: `slug`, `region: eu` for `jobs.eu.lever.co` boards.
   * `recruitee`: `slug`, or `base_url` for a custom domain (`https://careers.itility.nl`).
   * `smartrecruiters`: `slug`, optional `country: nl`.
   * `workday`: `host`, `tenant`, `site` (all from the `/wday/cxs/<tenant>/<site>/jobs` URL),
     optional `facets` (copy `appliedFacets` from a filtered search in the browser) and
     `location_hint: Netherlands` + `nl_only: true` when the facet is a Netherlands filter.
   * `jibe`: `base_url`, `location`.
   * `html`: `parser` (add a function to `sources/html.py`), `list_url` with `{page}` or
     `{offset}`, `max_pages`, `page_step`.
   * Can't be done without logging in or solving a CAPTCHA? Add `manual: true` and a `reason:`.
3. Test it live: `python -m nl_job_scraper --only "Example BV" --dry-run`
4. Save a trimmed response in `tests/fixtures/` and add a parser test if it's a new type.

## Running locally

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m pytest -q                 # offline tests on saved responses
.venv\Scripts\python -m nl_job_scraper --dry-run  # live fetch, writes nothing
.venv\Scripts\python -m nl_job_scraper --only ASML NXP --dry-run --debug
```

Rebuild the seed after updating the private job log (kept out of git):

```powershell
.venv\Scripts\python scripts\build_seed.py job-log.md
```
