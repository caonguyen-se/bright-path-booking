import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()  # reads .env when there is one; a variable already set wins
DATABASE_URL = os.environ.get("DATABASE_URL")


def connect(**options):
    """Use as `with connect() as conn:`. Commits at the end, rolls back on any error."""
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, **options)
