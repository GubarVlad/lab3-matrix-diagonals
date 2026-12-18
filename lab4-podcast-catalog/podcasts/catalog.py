from typing import Annotated
from uuid import UUID

from fastapi import Path, Query, Request
from psycopg.errors import ForeignKeyViolation, UniqueViolation

from . import models as m
from .accounts import DB
from .db import update
from .http import APIError, STAFF, endpoint

PodcastId = Annotated[UUID, Path(description="Идентификатор подкаста")]
EpisodeId = Annotated[UUID, Path(description="Идентификатор выпуска")]

PODCAST_FIELDS = '''
    p.id, p.title, p.description, p.host, c.name AS category, p.status_code AS status,
    p.created_at AS "createdAt",
    (SELECT count(*) FROM episodes e WHERE e.podcast_id = p.id
     AND e.status_code = 'PUBLISHED') AS "episodesCount"
'''
EPISODE_FIELDS = '''
    e.id, e.podcast_id AS "podcastId", e.number, e.title, e.description,
    e.duration_seconds AS "durationSeconds", e.audio_url AS "audioUrl",
    e.status_code AS status, e.published_at AS "publishedAt"
'''
PODCAST_FROM = " FROM podcasts p JOIN categories c ON c.id = p.category_id "
EPISODE_FROM = " FROM episodes e JOIN podcasts p ON e.podcast_id = p.id "
EPISODE_VISIBLE = "(%s OR (p.status_code <> 'HIDDEN' AND e.status_code = 'PUBLISHED'))"


def staff(request):
    account = request.state.account
    return bool(account and account["role"] in STAFF)


def category_id(db, name):
    row = db.execute(
        """INSERT INTO categories (name) VALUES (%s)
           ON CONFLICT (lower(name)) DO UPDATE SET name = categories.name RETURNING id""",
        (name,),
    ).fetchone()
    return row["id"]


def podcast_record(db, podcast_id):
    return db.execute(f"SELECT {PODCAST_FIELDS} {PODCAST_FROM} WHERE p.id = %s", (podcast_id,)).fetchone()


def episode_record(db, episode_id):
    return db.execute(f"SELECT {EPISODE_FIELDS} FROM episodes e WHERE id = %s", (episode_id,)).fetchone()


def require_podcast(db, podcast_id, visible_only=False):
    row = db.execute(
        """SELECT id FROM podcasts WHERE id = %s AND (NOT %s OR status_code <> 'HIDDEN')
           FOR SHARE""",
        (podcast_id, visible_only),
    ).fetchone()
    if row is None:
        raise APIError(404, "PODCAST_NOT_FOUND")


@endpoint("GET", "/podcasts", list[m.Podcast])
def podcasts(
    request: Request, db: DB,
    search: Annotated[str, Query(max_length=200, description="Часть названия без учёта регистра")] = "",
    category: Annotated[str | None, Query(description="Точное название категории без учёта регистра")] = None,
):
    rows = db.execute(
        f"""SELECT {PODCAST_FIELDS} {PODCAST_FROM}
            WHERE (%s OR p.status_code <> 'HIDDEN')
              AND strpos(lower(p.title), lower(%s)) > 0
              AND (%s::text IS NULL OR lower(c.name) = lower(%s))
            ORDER BY p.created_at DESC, p.id""",
        (staff(request), search, category, category),
    ).fetchall()
    return {"data": rows}


@endpoint("GET", "/podcasts/{podcastId}", m.PodcastDetail | m.Empty)
def podcast(podcastId: PodcastId, request: Request, db: DB):
    account = request.state.account
    account_id = account["id"] if account else None
    row = db.execute(
        f"""SELECT {PODCAST_FIELDS},
            CASE WHEN %s::uuid IS NULL THEN NULL ELSE EXISTS (
                SELECT FROM subscriptions s WHERE s.podcast_id = p.id AND s.account_id = %s
            ) END AS subscribed {PODCAST_FROM}
            WHERE p.id = %s AND (%s OR p.status_code <> 'HIDDEN')""",
        (account_id, account_id, podcastId, staff(request)),
    ).fetchone()
    return {"data": row or {}}


@endpoint("POST", "/podcasts", m.Podcast, 201)
def add_podcast(body: m.PodcastCreate, db: DB):
    row = db.execute(
        """INSERT INTO podcasts (title, description, host, category_id, status_code)
           VALUES (%s, %s, %s, %s, %s) RETURNING id""",
        (body.title, body.description, body.host, category_id(db, body.category), body.status),
    ).fetchone()
    return {"data": podcast_record(db, row["id"])}


@endpoint("PATCH", "/podcasts/{podcastId}", m.Podcast)
def change_podcast(podcastId: PodcastId, body: m.PodcastPatch, db: DB):
    values = body.model_dump(exclude_unset=True)
    if "category" in values:
        values["category_id"] = category_id(db, values.pop("category"))
    if "status" in values:
        values["status_code"] = values.pop("status")
    if update(db, "podcasts", podcastId, values) is None:
        raise APIError(404, "PODCAST_NOT_FOUND")
    return {"data": podcast_record(db, podcastId)}


def delete(db, query, item_id, code):
    if db.execute(query, (item_id,)).rowcount == 0:
        raise APIError(404, code)
    return {"data": {"deleted": True}}


@endpoint("DELETE", "/podcasts/{podcastId}", m.Deleted)
def remove_podcast(podcastId: PodcastId, db: DB):
    return delete(db, "DELETE FROM podcasts WHERE id = %s", podcastId, "PODCAST_NOT_FOUND")


@endpoint("GET", "/podcasts/{podcastId}/episodes", list[m.Episode])
def episodes(podcastId: PodcastId, request: Request, db: DB):
    rows = db.execute(
        f"""SELECT {EPISODE_FIELDS} {EPISODE_FROM}
            WHERE p.id = %s AND {EPISODE_VISIBLE} ORDER BY e.number DESC""",
        (podcastId, staff(request)),
    ).fetchall()
    return {"data": rows}


@endpoint("GET", "/episodes/{episodeId}", m.Episode | m.Empty)
def episode(episodeId: EpisodeId, request: Request, db: DB):
    row = db.execute(
        f"SELECT {EPISODE_FIELDS} {EPISODE_FROM} WHERE e.id = %s AND {EPISODE_VISIBLE}",
        (episodeId, staff(request)),
    ).fetchone()
    return {"data": row or {}}


@endpoint("POST", "/podcasts/{podcastId}/episodes", m.Episode, 201)
def add_episode(podcastId: PodcastId, body: m.EpisodeCreate, db: DB):
    try:
        row = db.execute(
            """INSERT INTO episodes
               (podcast_id, number, title, description, duration_seconds, audio_url, status_code, published_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, CASE WHEN %s = 'PUBLISHED' THEN now() END)
               RETURNING id""",
            (podcastId, body.number, body.title, body.description, body.durationSeconds,
             body.audioUrl, body.status, body.status),
        ).fetchone()
    except ForeignKeyViolation:
        raise APIError(404, "PODCAST_NOT_FOUND") from None
    except UniqueViolation:
        raise APIError(409, "EPISODE_NUMBER_EXISTS") from None
    return {"data": episode_record(db, row["id"])}


@endpoint("PATCH", "/episodes/{episodeId}", m.Episode)
def change_episode(episodeId: EpisodeId, body: m.EpisodePatch, db: DB):
    current = db.execute(
        "SELECT published_at, now() AS current_time FROM episodes WHERE id = %s FOR UPDATE", (episodeId,)
    ).fetchone()
    if current is None:
        raise APIError(404, "EPISODE_NOT_FOUND")
    values = body.model_dump(exclude_unset=True)
    for field, column in {"audioUrl": "audio_url", "durationSeconds": "duration_seconds"}.items():
        if field in values:
            values[column] = values.pop(field)
    if "status" in values:
        status = values.pop("status")
        values["status_code"] = status
        values["published_at"] = (
            current["published_at"] or current["current_time"] if status == "PUBLISHED" else None
        )
    try:
        update(db, "episodes", episodeId, values)
    except UniqueViolation:
        raise APIError(409, "EPISODE_NUMBER_EXISTS") from None
    return {"data": episode_record(db, episodeId)}


@endpoint("DELETE", "/episodes/{episodeId}", m.Deleted)
def remove_episode(episodeId: EpisodeId, db: DB):
    return delete(db, "DELETE FROM episodes WHERE id = %s", episodeId, "EPISODE_NOT_FOUND")


@endpoint("POST", "/podcasts/{podcastId}/subscription", m.Subscribed, 201)
def subscribe(podcastId: PodcastId, request: Request, db: DB):
    require_podcast(db, podcastId, visible_only=True)
    row = db.execute(
        """INSERT INTO subscriptions (account_id, podcast_id) VALUES (%s, %s)
           ON CONFLICT DO NOTHING RETURNING podcast_id AS "podcastId", created_at AS "subscribedAt" """,
        (request.state.account["id"], podcastId),
    ).fetchone()
    if row is None:
        raise APIError(409, "ALREADY_SUBSCRIBED")
    return {"data": row}


@endpoint("DELETE", "/podcasts/{podcastId}/subscription", m.Unsubscribed)
def unsubscribe(podcastId: PodcastId, request: Request, db: DB):
    result = db.execute(
        "DELETE FROM subscriptions WHERE account_id = %s AND podcast_id = %s",
        (request.state.account["id"], podcastId),
    )
    if result.rowcount == 0:
        raise APIError(404, "SUBSCRIPTION_NOT_FOUND")
    return {"data": {"unsubscribed": True}}


@endpoint("GET", "/feed", list[m.FeedItem])
def feed(
    request: Request, db: DB,
    limit: Annotated[int, Query(ge=1, le=100, description="Максимальное количество выпусков")] = 20,
    offset: Annotated[int, Query(ge=0, description="Количество пропущенных выпусков")] = 0,
):
    rows = db.execute(
        f"""SELECT {EPISODE_FIELDS}, p.title AS "podcastTitle" {EPISODE_FROM}
            JOIN subscriptions s ON s.podcast_id = p.id
            WHERE s.account_id = %s AND p.status_code <> 'HIDDEN' AND e.status_code = 'PUBLISHED'
            ORDER BY e.published_at DESC, e.number DESC, e.id LIMIT %s OFFSET %s""",
        (request.state.account["id"], limit, min(offset, 9223372036854775807)),
    ).fetchall()
    return {"data": rows}
