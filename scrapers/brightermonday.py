"""
Brighter Monday scraper — Kenya's largest job board.
Uses requests + BeautifulSoup (mostly server-side rendered).

Usage:
    scraper = BrighterMondayScraper()
    jobs = scraper.scrape("software engineer", "Nairobi")
"""

import time
import requests
from bs4 import BeautifulSoup
from .base import BaseScraper, Job


class BrighterMondayScraper(BaseScraper):
    source_name = "Brighter Monday"
    BASE_URL = "https://www.brightermonday.co.ke/jobs"

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    def scrape(self, keywords: str, location: str = "") -> list[Job]:
        jobs: list[Job] = []

        for page in range(1, 4):  # up to 3 pages
            params = {
                "q": keywords,
                "page": page,
            }
            if location:
                params["l"] = location

            try:
                resp = requests.get(
                    self.BASE_URL, params=params, headers=self.HEADERS, timeout=15
                )
                resp.raise_for_status()
            except requests.RequestException as e:
                print(f"[BrighterMonday] Request failed (page {page}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # Job cards are inside article tags with class containing 'job'
            cards = soup.select("article.job-item, div[data-testid='job-item'], li.job-listing")

            # Fallback: broader selector
            if not cards:
                cards = soup.select("article")

            if not cards:
                print(f"[BrighterMonday] No cards found on page {page}. "
                      "Site may have updated its HTML structure.")
                break

            page_jobs = 0
            for card in cards:
                try:
                    title_el   = card.select_one("h2, h3, .job-title, [class*='title']")
                    company_el = card.select_one(".company-name, [class*='company'], [class*='employer']")
                    loc_el     = card.select_one(".location, [class*='location'], [class*='place']")
                    salary_el  = card.select_one(".salary, [class*='salary'], [class*='pay']")
                    type_el    = card.select_one(".job-type, [class*='type'], [class*='contract']")
                    link_el    = card.select_one("a[href*='/jobs/']")

                    title   = self._clean(title_el.get_text())   if title_el   else ""
                    company = self._clean(company_el.get_text()) if company_el else ""
                    loc     = self._clean(loc_el.get_text())     if loc_el     else location
                    salary  = self._clean(salary_el.get_text())  if salary_el  else None
                    jtype   = self._clean(type_el.get_text())    if type_el    else None

                    href = link_el.get("href", "") if link_el else ""
                    if not href:
                        continue
                    url = (
                        f"https://www.brightermonday.co.ke{href}"
                        if href.startswith("/")
                        else href
                    )

                    if title:
                        jobs.append(Job(
                            title=title,
                            company=company,
                            location=loc,
                            url=url,
                            source=self.source_name,
                            salary=salary,
                            job_type=jtype,
                        ))
                        page_jobs += 1
                except Exception as e:
                    print(f"[BrighterMonday] Error parsing card: {e}")
                    continue

            if page_jobs == 0:
                break  # no new jobs, stop paginating

            time.sleep(1.5)

        print(f"[BrighterMonday] Found {len(jobs)} jobs for '{keywords}'")
        return jobs
