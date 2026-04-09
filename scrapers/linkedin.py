"""
LinkedIn scraper — uses Playwright (headless browser) because LinkedIn
renders job listings via JavaScript.

Usage:
    scraper = LinkedInScraper()
    jobs = scraper.scrape("python developer", "Nairobi")
"""

import asyncio
from playwright.async_api import async_playwright, TimeoutError as PWTimeout
from .base import BaseScraper, Job


class LinkedInScraper(BaseScraper):
    source_name = "LinkedIn"
    BASE_URL = "https://www.linkedin.com/jobs/search"

    def scrape(self, keywords: str, location: str = "") -> list[Job]:
        return asyncio.run(self._async_scrape(keywords, location))

    async def _async_scrape(self, keywords: str, location: str) -> list[Job]:
        jobs: list[Job] = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()

            url = (
                f"{self.BASE_URL}?keywords={keywords.replace(' ', '%20')}"
                f"&location={location.replace(' ', '%20')}"
                f"&f_TPR=r86400"  # last 24 hours
            )

            try:
                await page.goto(url, timeout=20000)
                await page.wait_for_selector(".job-search-card", timeout=10000)
            except PWTimeout:
                print(f"[LinkedIn] Timed out loading page: {url}")
                await browser.close()
                return jobs

            # Scroll to load more listings (LinkedIn lazy-loads)
            for _ in range(3):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(1500)

            cards = await page.query_selector_all(".job-search-card")

            for card in cards[:25]:  # cap at 25 per run
                try:
                    title_el   = await card.query_selector(".base-search-card__title")
                    company_el = await card.query_selector(".base-search-card__subtitle")
                    location_el = await card.query_selector(".job-search-card__location")
                    link_el    = await card.query_selector("a.base-card__full-link")
                    date_el    = await card.query_selector("time")

                    title    = self._clean(await title_el.inner_text())    if title_el    else ""
                    company  = self._clean(await company_el.inner_text())  if company_el  else ""
                    loc      = self._clean(await location_el.inner_text()) if location_el else ""
                    link     = await link_el.get_attribute("href")         if link_el     else ""
                    posted   = await date_el.get_attribute("datetime")     if date_el     else ""

                    if title and link:
                        jobs.append(Job(
                            title=title,
                            company=company,
                            location=loc,
                            url=link.split("?")[0],  # strip tracking params
                            source=self.source_name,
                            posted_at=posted,
                        ))
                except Exception as e:
                    print(f"[LinkedIn] Error parsing card: {e}")
                    continue

            await browser.close()

        print(f"[LinkedIn] Found {len(jobs)} jobs for '{keywords}' in '{location}'")
        return jobs
