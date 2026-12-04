from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.core.config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {"connect_timeout": 10}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args,
                       hide_parameters=True, **({} if settings.database_url.startswith("sqlite") else {"pool_size": settings.monitor_concurrency + 2, "max_overflow": 2}))
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
