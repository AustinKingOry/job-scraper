# Job Scrapers for the Personal Job Scraper API
# This package contains the core scraping logic for LinkedIn, Indeed, Brighter Monday, and MyJobMag.
# Each scraper is designed to run independently, allowing for flexible scheduling and error handling.

from .linkedin import LinkedInScraper
from .indeed import IndeedScraper
from .brightermonday import BrighterMondayScraper
from .myjobmag import MyJobMagScraper
from .base import BaseScraper, Job
from .runner import run_all, run_selected