# Job Scraper — Scraper Core

Scrapes jobs from LinkedIn, Indeed, Brighter Monday, and MyJobMag.

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Install Playwright browsers (one-time)
playwright install chromium

# 3. Run the test script
python test_scrapers.py
```

## Project structure

```
job_scraper/
├── scrapers/
│   ├── __init__.py         # Public API
│   ├── base.py             # Job dataclass + BaseScraper
│   ├── linkedin.py         # LinkedIn (Playwright)
│   ├── indeed.py           # Indeed (requests + BS4)
│   ├── brightermonday.py   # Brighter Monday (requests + BS4)
│   ├── myjobmag.py         # MyJobMag (requests + BS4)
│   └── runner.py           # Runs all scrapers concurrently
├── test_scrapers.py        # Quick demo / sanity check
└── requirements.txt
```

## Usage in code

```python
from scrapers import run_all, run_selected

# Run all 4 scrapers
jobs = run_all(keywords="data analyst", location="Nairobi")

# Run only specific sources
jobs = run_selected(
    keywords="product manager",
    location="Nairobi",
    sources=["Brighter Monday", "MyJobMag"]
)

# Each job has:
# job.title, job.company, job.location, job.url,
# job.source, job.salary, job.job_type, job.posted_at
```

## Notes

- **LinkedIn** uses Playwright (headless Chromium) — slower but handles JS rendering.
- **Indeed, Brighter Monday, MyJobMag** use lightweight `requests` + BeautifulSoup.
- All scrapers include polite delays between requests.
- Results are deduplicated by URL before being returned.
- If a site changes its HTML structure, update the CSS selectors in the relevant scraper file.

## Next steps

- **Phase 2**: Add FastAPI backend to expose `/scrape` and `/jobs` endpoints.
- **Phase 3**: Add Claude API AI matching to score each job against your CV.
- **Phase 4**: Add a React frontend dashboard.
- **Phase 5**: Add APScheduler for automatic scheduled scraping.


# Restart uvicorn to pick up the change
uvicorn main:app --reload