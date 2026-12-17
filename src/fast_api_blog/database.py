from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

SQLALCHEMY_DATABASE_URL = "sqlite:///./blog.db"  # for postgress sql setup -> just change the connection string / database url

# connection to the database
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={
        "check_same_thread": False
    },  # "check_same_thread": False -> sql lite only supports 1 thread that's why disabled this, but fasdtapi supports multi thread, so for other supported db we don't need this config
)

# a factory that create database session
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
