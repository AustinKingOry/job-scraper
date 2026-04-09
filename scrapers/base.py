from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Job:
    title: str
    company: str
    location: str
    url: str
    source: str
    description: str = ""
    salary: Optional[str] = None
    job_type: Optional[str] = None  # full-time, contract, remote, etc.
    posted_at: Optional[str] = None
    scraped_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self):
        return self.__dict__


class BaseScraper:
    """All scrapers inherit from this. Implement `scrape(keywords, location)`."""

    source_name: str = "unknown"

    def scrape(self, keywords: str, location: str = "") -> list[Job]:
        raise NotImplementedError

    def _clean(self, text: str) -> str:
        """Strip extra whitespace from scraped text."""
        return " ".join(text.split()) if text else ""
