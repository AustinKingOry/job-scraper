"""
Indeed scraper — uses requests + BeautifulSoup.
Indeed's public search page renders enough HTML server-side for basic scraping.

Usage:
    scraper = IndeedScraper()
    jobs = scraper.scrape("data analyst", "Nairobi")
"""

import time
import requests
from bs4 import BeautifulSoup
from .base import BaseScraper, Job


class IndeedScraper(BaseScraper):
    source_name = "Indeed"
    BASE_URL = "https://ke.indeed.com/jobs"  # Kenya subdomain

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    def scrape(self, keywords: str, location: str = "") -> list[Job]:
        jobs: list[Job] = []
        start = 0

        while start < 40:  # scrape up to 2 pages (10 jobs each)
            params = {
                "q": keywords,
                "l": location,
                "sort": "date",
                "start": start,
            }

            try:
                resp = requests.get(
                    self.BASE_URL, params=params, headers=self.HEADERS, timeout=15
                )
                resp.raise_for_status()
            except requests.RequestException as e:
                print(f"[Indeed] Request failed: {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select("div.job_seen_beacon")

            if not cards:
                # Indeed may have changed their HTML or blocked the request
                print(f"[Indeed] No cards found on page (start={start}). "
                      "Site may have updated its HTML or rate-limited this IP.")
                break

            for card in cards:
                try:
                    title_el   = card.select_one("h2.jobTitle span[title]")
                    company_el = card.select_one("[data-testid='company-name']")
                    loc_el     = card.select_one("[data-testid='text-location']")
                    salary_el  = card.select_one("[data-testid='attribute_snippet_testid']")
                    link_el    = card.select_one("h2.jobTitle a")
                    date_el    = card.select_one("span[data-testid='myJobsStateDate']")

                    title   = self._clean(title_el.get("title", "")) if title_el   else ""
                    company = self._clean(company_el.get_text())      if company_el else ""
                    loc     = self._clean(loc_el.get_text())          if loc_el     else ""
                    salary  = self._clean(salary_el.get_text())       if salary_el  else None
                    posted  = self._clean(date_el.get_text())         if date_el    else None

                    href = link_el.get("href", "") if link_el else ""
                    url = f"https://ke.indeed.com{href}" if href.startswith("/") else href

                    if title and url:
                        jobs.append(Job(
                            title=title,
                            company=company,
                            location=loc,
                            url=url,
                            source=self.source_name,
                            salary=salary,
                            posted_at=posted,
                        ))
                except Exception as e:
                    print(f"[Indeed] Error parsing card: {e}")
                    continue

            start += 10
            time.sleep(1.5)  # polite delay between pages

        print(f"[Indeed] Found {len(jobs)} jobs for '{keywords}' in '{location}'")
        return jobs
