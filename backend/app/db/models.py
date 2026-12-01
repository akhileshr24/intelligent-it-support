"""SQLAlchemy model definitions for Phase 1."""
from .database import Base, Document, Ticket, Feedback
from .database import engine, SessionLocal
from sqlalchemy.orm import declarative_base
