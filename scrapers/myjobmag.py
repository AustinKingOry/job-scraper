"""
MyJobMag scraper — popular Kenyan job board.
Uses requests + BeautifulSoup.

Usage:
    scraper = MyJobMagScraper()
    jobs = scraper.scrape("project manager", "Nairobi")
"""

import time
import requests
from bs4 import BeautifulSoup
from .base import BaseScraper, Job


class MyJobMagScraper(BaseScraper):
    source_name = "MyJobMag"
    BASE_URL = "https://www.myjobmag.co.ke/jobs"

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.myjobmag.co.ke/",
    }

    def scrape(self, keywords: str, location: str = "") -> list[Job]:
        jobs: list[Job] = []

        for page in range(1, 4):
            params = {"q": keywords, "page": page}
            if location:
                params["location"] = location

            try:
                resp = requests.get(
                    self.BASE_URL, params=params, headers=self.HEADERS, timeout=15
                )
                resp.raise_for_status()
            except requests.RequestException as e:
                print(f"[MyJobMag] Request failed (page {page}): {e}")
                break

            soup = BeautifulSoup(resp.text, "html.parser")

            # MyJobMag uses list items for job cards
            cards = soup.select("li.job-item, div.job-item, article.job-item")

            # Fallback: look for any list items with a job link
            if not cards:
                cards = [
                    el.find_parent("li") or el.find_parent("div")
                    for el in soup.select("a[href*='/job/']")
                    if el.find_parent("li") or el.find_parent("div")
                ]
                cards = list({id(c): c for c in cards if c}.values())

            if not cards:
                print(f"[MyJobMag] No cards found on page {page}.")
                break

            page_jobs = 0
            for card in cards:
                try:
                    title_el   = card.select_one("h2, h3, .job-title, a[href*='/job/']")
                    company_el = card.select_one(".company, [class*='company'], [class*='employer']")
                    loc_el     = card.select_one(".location, [class*='location']")
                    salary_el  = card.select_one(".salary, [class*='salary']")
                    date_el    = card.select_one("time, .date, [class*='date'], [class*='posted']")
                    link_el    = card.select_one("a[href*='/job/']")

                    title   = self._clean(title_el.get_text())   if title_el   else ""
                    company = self._clean(company_el.get_text()) if company_el else ""
                    loc     = self._clean(loc_el.get_text())     if loc_el     else location
                    salary  = self._clean(salary_el.get_text())  if salary_el  else None
                    posted  = self._clean(date_el.get_text())    if date_el    else None

                    href = link_el.get("href", "") if link_el else ""
                    if not href:
                        continue
                    url = (
                        f"https://www.myjobmag.co.ke{href}"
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
                            posted_at=posted,
                        ))
                        page_jobs += 1
                except Exception as e:
                    print(f"[MyJobMag] Error parsing card: {e}")
                    continue

            if page_jobs == 0:
                break

            time.sleep(1.5)

        print(f"[MyJobMag] Found {len(jobs)} jobs for '{keywords}'")
        return jobs
