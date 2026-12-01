"""SQLAlchemy database setup for Phase 1."""
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text, CheckConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timezone

engine = create_engine("sqlite:///./app.db", echo=False, )
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, )
Base = declarative_base()


# --- Models ---


class Document(Base):
    __tablename__ = "document"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(256), nullable=False, index=True)
    department = Column(String(20), nullable=False)
    chunk_count = Column(Integer, default=0, nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        CheckConstraint(department.in_(["it", "hr", "finance", "legal"]), "valid_department"),
    )


class Ticket(Base):
    __tablename__ = "ticket"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(String(32), unique=True, nullable=False)
    department = Column(String(20), nullable=False)
    user_query = Column(Text, nullable=False)
    summary = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="OPEN")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        CheckConstraint(department.in_(["it", "hr", "finance", "legal"]), "valid_department"),
    )


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    thread_id = Column(String(128), nullable=False, index=True)
    user_query = Column(Text, nullable=False)
    department = Column(String(20), nullable=False)
    rating = Column(String(10), nullable=False)  # "up" or "down"
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        CheckConstraint(department.in_(["it", "hr", "finance", "legal"]), "valid_department"),
    )
