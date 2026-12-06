import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# CHAQUE worker uvicorn est un processus séparé avec SON PROPRE pool :
# le total réellement ouvert vers PostgreSQL est
# workers × (pool_size + max_overflow), et il doit rester sous
# max_connections (100 ici, vérifié le 2026-12-06) moins les ~3 places
# réservées au superuser, les ~5 connexions système, et une marge pour
# les migrations Alembic / une session psql / le monitoring.
#
# Calibrage actuel : 2 workers (--workers 2, unité systemd
# xepay-backend) × 40 = 80 connexions sur les ~85 disponibles.
# 40 par worker aligne le pool sur les 40 threads du pool par défaut
# d'anyio : un thread ne fait jamais la queue derrière une connexion
# manquante, et inversement.
#
# À RECALCULER si --workers change : doubler les workers sans diviser
# ces valeurs provoque des "FATAL: too many connections" en prod.
DB_POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "20"))
DB_MAX_OVERFLOW = int(os.getenv("DB_MAX_OVERFLOW", "20"))

engine = create_engine(
    DATABASE_URL,
    pool_size=DB_POOL_SIZE,
    max_overflow=DB_MAX_OVERFLOW,
    pool_pre_ping=True
)

print("✅ ENGINE CONFIG LOADED")

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    from backend.models import UserDB, Payment, Link

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()