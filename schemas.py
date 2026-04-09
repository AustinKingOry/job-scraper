"""
Pydantic schemas — define the shape of API requests and responses.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel


# ── Requests ──────────────────────────────────────────────────────────────────

class ScrapeRequest(BaseModel):
    keywords: str
    location: str = "Nairobi"
    sources: list[str] = []   # empty = all sources


class JobActionRequest(BaseModel):
    is_saved: Optional[bool] = None
    is_applied: Optional[bool] = None
    is_dismissed: Optional[bool] = None


# ── Responses ─────────────────────────────────────────────────────────────────

class JobOut(BaseModel):
    id: int
    title: str
    company: str
    location: str
    url: str
    source: str
    description: str
    salary: Optional[str]
    job_type: Optional[str]
    posted_at: Optional[str]
    scraped_at: datetime
    match_score: Optional[float]
    match_reason: Optional[str]
    is_saved: bool
    is_applied: bool
    is_dismissed: bool

    model_config = {"from_attributes": True}


class ScrapeResponse(BaseModel):
    jobs_found: int
    jobs_new: int
    search_id: int
    message: str


class StatsOut(BaseModel):
    total_jobs: int
    scored_jobs: int
    saved_jobs: int
    applied_jobs: int
    sources: dict[str, int]   # {"LinkedIn": 42, "Indeed": 18, ...}
