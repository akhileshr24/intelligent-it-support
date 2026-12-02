"""SQLAlchemy database setup for Phase 1."""
from sqlalchemy import create_engine, event, inspect, text, Column, Integer, String, DateTime, Text, CheckConstraint
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime, timezone

engine = create_engine(
    "sqlite:///./app.db",
    echo=False,
    connect_args={"check_same_thread": False, "timeout": 30},
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragmas(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, )
Base = declarative_base()


def get_session():
    """FastAPI dependency that yields a session with guaranteed cleanup."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# FastAPI dependency alias (used by API routers and test overrides)
get_db = get_session


def init_db() -> None:
    """Create all SQLite tables and add new ticket columns if upgrading an existing DB."""
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    if "ticket" in inspector.get_table_names():
        existing_cols = {col["name"] for col in inspector.get_columns("ticket")}
        with engine.begin() as conn:
            if "resolved_at" not in existing_cols:
                conn.execute(text("ALTER TABLE ticket ADD COLUMN resolved_at DATETIME"))
            if "resolution_note" not in existing_cols:
                conn.execute(text("ALTER TABLE ticket ADD COLUMN resolution_note TEXT"))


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
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolution_note = Column(Text, nullable=True)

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