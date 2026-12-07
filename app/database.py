import os
from dotenv import load_dotenv

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL environment variable is not set")

engine = create_engine(DATABASE_URL)   #it manages the communication between python and postgresql

SessionLocal = sessionmaker(
    autocommit = False,
    autoflush= False,
    bind = engine      #connects session to db engine
)

Base = declarative_base()

def create_tables():
    from app import models
    Base.metadata.create_all(bind=engine)

#Base.metadata holds the registered table definitions when imported
# create_all() just creates missing tables in postgresql but not modify existing ones

def get_db():
    db = SessionLocal()    #creates new session
    try:
        yield db    #provides session to the api endpoint
    finally:
        db.close()


if __name__ == "__main__":
    try:
        with engine.connect() as connection:
            print("Database connected successfully!")
    except Exception as e:
        print("Database connection failed:", e)

