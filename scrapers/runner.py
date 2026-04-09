"""
Scraper runner — orchestrates all scrapers in parallel threads.

Usage:
    from scrapers.runner import run_all

    jobs = run_all(keywords="software engineer", location="Nairobi")
    for job in jobs:
        print(job.title, job.company, job.source)
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from .base import Job
from .linkedin import LinkedInScraper
from .indeed import IndeedScraper
from .brightermonday import BrighterMondayScraper
from .myjobmag import MyJobMagScraper

ALL_SCRAPERS = [
    LinkedInScraper,
    IndeedScraper,
    BrighterMondayScraper,
    MyJobMagScraper,
]


def run_all(keywords: str, location: str = "Nairobi") -> list[Job]:
    """Run all scrapers concurrently and return deduplicated results."""
    all_jobs: list[Job] = []

    def _run(scraper_cls):
        try:
            return scraper_cls().scrape(keywords, location)
        except Exception as e:
            print(f"[Runner] {scraper_cls.__name__} failed: {e}")
            return []

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(_run, cls): cls for cls in ALL_SCRAPERS}
        for future in as_completed(futures):
            all_jobs.extend(future.result())

    # Deduplicate by URL
    seen = set()
    unique_jobs = []
    for job in all_jobs:
        if job.url not in seen:
            seen.add(job.url)
            unique_jobs.append(job)

    print(f"\n[Runner] Total unique jobs found: {len(unique_jobs)}")
    return unique_jobs


def run_selected(
    keywords: str,
    location: str = "Nairobi",
    sources: list[str] | None = None,
) -> list[Job]:
    """Run only specified scrapers by source name."""
    selected = (
        ALL_SCRAPERS
        if not sources
        else [s for s in ALL_SCRAPERS if s.source_name in sources]
    )

    all_jobs: list[Job] = []
    for cls in selected:
        try:
            all_jobs.extend(cls().scrape(keywords, location))
        except Exception as e:
            print(f"[Runner] {cls.__name__} failed: {e}")

    seen = set()
    unique = []
    for job in all_jobs:
        if job.url not in seen:
            seen.add(job.url)
            unique.append(job)

    return unique
