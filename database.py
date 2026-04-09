"""
Database setup — SQLite via SQLAlchemy.
Creates all tables on first run automatically.
"""

from datetime import datetime
from sqlalchemy import (
    create_engine, Column, String, Integer, Float,
    Text, DateTime, Boolean, UniqueConstraint
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session

DATABASE_URL = "sqlite:///./jobs.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


class JobModel(Base):
    __tablename__ = "jobs"

    id          = Column(Integer, primary_key=True, index=True)
    title       = Column(String, nullable=False)
    company     = Column(String, default="")
    location    = Column(String, default="")
    url         = Column(String, nullable=False)
    source      = Column(String, nullable=False)
    description = Column(Text, default="")
    salary      = Column(String, nullable=True)
    job_type    = Column(String, nullable=True)
    posted_at   = Column(String, nullable=True)
    scraped_at  = Column(DateTime, default=datetime.utcnow)

    # AI matching fields (populated in Phase 3)
    match_score   = Column(Float, nullable=True)
    match_reason  = Column(Text, nullable=True)
    scored_at     = Column(DateTime, nullable=True)

    # User actions
    is_saved      = Column(Boolean, default=False)
    is_applied    = Column(Boolean, default=False)
    is_dismissed  = Column(Boolean, default=False)

    __table_args__ = (
        UniqueConstraint("url", name="uq_job_url"),  # no duplicates
    )


class SearchModel(Base):
    __tablename__ = "searches"

    id         = Column(Integer, primary_key=True, index=True)
    keywords   = Column(String, nullable=False)
    location   = Column(String, default="Nairobi")
    sources    = Column(String, default="all")   # comma-separated or "all"
    jobs_found = Column(Integer, default=0)
    ran_at     = Column(DateTime, default=datetime.utcnow)


def get_db():
    """FastAPI dependency — yields a DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    Base.metadata.create_all(bind=engine)
