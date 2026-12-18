import os
from collections.abc import Iterator

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

DATABASE_URL = os.getenv("DATABASE_URL", "dbname=podcast_catalog")


def connect():
    return psycopg.connect(
        DATABASE_URL, options="-c search_path=podcasts,public -c timezone=UTC", row_factory=dict_row,
    )


def database() -> Iterator:
    with connect() as connection:
        yield connection


def update(db, table, record_id, values, role=None):
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = {}").format(sql.Identifier(column), sql.Placeholder()) for column in values
    )
    query = sql.SQL("UPDATE {} SET {} WHERE id = %s").format(sql.Identifier(table), assignments)
    parameters = [*values.values(), record_id]
    if role:
        query += sql.SQL(" AND role = %s")
        parameters.append(role)
    return db.execute(query + sql.SQL(" RETURNING *"), parameters).fetchone()
