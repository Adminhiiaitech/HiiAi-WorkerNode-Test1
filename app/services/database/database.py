# app/services/database.py
#
# Supabase PostgreSQL database connection.
#
# Backend 2 runs as a persistent Cloud Run service, so we use:
#
#   Supabase Session Pooler
#   PostgreSQL
#   psycopg 3
#   SQLAlchemy sync engine
#
# Database operations remain synchronous and are called
# through asyncio.to_thread() by the service layer.

import os
import threading

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker


# ============================================================
# Module-level singletons
# ============================================================

_engine = None
_SessionLocal = None

_lock = threading.Lock()


# ============================================================
# Database URL
# ============================================================

def _get_database_url() -> str:
    """
    Return the Supabase PostgreSQL connection string.

    Expected environment variable:

        SUPABASE_DB_URL

    Recommended value:
        Supabase Session Pooler connection string
        using port 5432.
    """

    raw_url = os.getenv("SUPABASE_DB_URL")

    if not raw_url:
        raise RuntimeError(
            "SUPABASE_DB_URL environment variable is not configured"
        )

    raw_url = raw_url.strip()

    # --------------------------------------------------------
    # SQLAlchemy should explicitly use psycopg v3.
    #
    # Supabase normally gives:
    #
    # postgresql://...
    #
    # We convert it to:
    #
    # postgresql+psycopg://...
    # --------------------------------------------------------

    if raw_url.startswith("postgresql://"):
        raw_url = raw_url.replace(
            "postgresql://",
            "postgresql+psycopg://",
            1,
        )

    elif raw_url.startswith("postgres://"):
        raw_url = raw_url.replace(
            "postgres://",
            "postgresql+psycopg://",
            1,
        )

    return raw_url


# ============================================================
# Initialise database
# ============================================================

def init_db():
    """
    Initialise the SQLAlchemy engine and session factory.

    Called once during FastAPI startup.
    """

    global _engine
    global _SessionLocal

    if _engine is not None:
        return

    with _lock:

        if _engine is not None:
            return

        database_url = _get_database_url()

        _engine = create_engine(
            database_url,
            
            # Check connection before using it.
            pool_pre_ping=True,

            # Periodically recycle connections.
            pool_recycle=1800,

            # Per Cloud Run instance.
            pool_size=5,

            # Temporary additional connections.
            max_overflow=2,

            # Wait before giving a pool timeout.
            pool_timeout=30,

            # Supabase PostgreSQL connection should
            # always use TLS.
            connect_args={
                "sslmode": "require",
                "options": "-csearch_path=hiiai_core,public",
            },
        )
        try:
            with _engine.connect() as connection:
                result = connection.execute(
                    text("""
                        SELECT
                            current_database() AS database_name,
                            current_user AS database_user,
                            current_schema() AS active_schema,
                            current_setting('search_path') AS search_path,
                            to_regclass('hiiai_core.application') AS application_table,
                            to_regclass('hiiai_core.batch') AS batch_table
                    """)
                ).mappings().one()

                print("Database:", result["database_name"])
                print("Database user:", result["database_user"])
                print("Active schema:", result["active_schema"])
                print("Search path:", result["search_path"])
                print("Application table:", result["application_table"])
                print("Batch table:", result["batch_table"])

                if result["application_table"] is None:
                    raise RuntimeError(
                        "hiiai_core.application table not accessible or missing"
                    )
                if result["batch_table"] is None:
                    raise RuntimeError(
                        "hiiai_core.batch table not accessible or missing"
                    )

            print("✅ Supabase PostgreSQL tables verified")

        except Exception as e:
            print("❌ Supabase PostgreSQL connection failed")
            print(type(e).__name__)
            print(str(e))
            raise

        _SessionLocal = sessionmaker(
            bind=_engine,

            autocommit=False,

            autoflush=False,

            # Avoid automatically expiring ORM objects
            # after commit.
            expire_on_commit=False,
        )

    print(
        "✅ Supabase PostgreSQL SQLAlchemy engine initialised"
    )


# ============================================================
# Close database
# ============================================================

def close_db():
    """
    Dispose the SQLAlchemy connection pool.

    Called during FastAPI shutdown.
    """

    global _engine
    global _SessionLocal

    if _engine is not None:
        _engine.dispose()
        _engine = None

    _SessionLocal = None

    print(
        "🛑 Supabase PostgreSQL engine closed"
    )


# ============================================================
# Session factory
# ============================================================

def get_session():
    """
    Return SQLAlchemy session factory.

    Usage:

        Session = get_session()
        db = Session()

    Existing repository/service code can continue
    using this pattern.
    """

    if _SessionLocal is None:
        raise RuntimeError(
            "Database is not initialised. "
            "Call init_db() during application startup."
        )

    return _SessionLocal