from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

POSTGRES_DATABASE_URL = "postgresql://postgres:root@localhost/akshat_db"
DATABASE_URL = 'postgresql://neondb_owner:npg_WH5VaATfsm0F@ep-polished-moon-ahj1g77f-pooler.c-3.us-east-1.aws.neon.tech/hms_v2?sslmode=require'
# DATABASE_URL = 'postgresql://postgres:KPuntzCIYHOT8jQNMtzj@hms.cdyeco2y8l1g.ap-south-2.rds.amazonaws.com:5432/hms?sslmode=verify-full'
# DATABASE_URL = 'postgresql://postgres:KPuntzCIYHOT8jQNMtzj@hms.cdyeco2y8l1g.ap-south-2.rds.amazonaws.com:5432/hms?sslmode="verify-full"'
engine = create_engine(DATABASE_URL)
# SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
# import os
# from sqlalchemy import create_engine
# from sqlalchemy.orm import sessionmaker

# BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# SSL_CERT = os.path.join(BASE_DIR, "global-bundle.pem")

# DATABASE_URL = (
#     "postgresql://postgres:KPuntzCIYHOT8jQNMtzj"
#     "@hms.cdyeco2y8l1g.ap-south-2.rds.amazonaws.com:5432/hms"
#     f"?sslmode=verify-full&sslrootcert={SSL_CERT}"
# )

# engine = create_engine(
#     DATABASE_URL,
#     connect_args={
#         "sslmode": "verify-full",
#         "sslrootcert": SSL_CERT
#     }
# )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# # database/database.py
# from sqlalchemy import create_engine
# from sqlalchemy.orm import sessionmaker

# from config.config import settings

# engine       = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
# SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# def get_db():
#     db = SessionLocal()
#     try:
#         yield db
#     finally:
#         db.close()
