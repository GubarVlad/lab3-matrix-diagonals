from hashlib import sha256
from typing import Annotated
from uuid import UUID

import bcrypt
from fastapi import Depends, Path, Request
from psycopg.errors import UniqueViolation

from . import models as m
from .db import database, update
from .http import APIError, endpoint

DB = Annotated[object, Depends(database)]
AccountId = Annotated[UUID, Path(description="Идентификатор учётной записи")]

ACCOUNT_FIELDS = '''
    id, email, full_name AS "fullName", role, email_confirmed AS "emailConfirmed",
    is_blocked AS "isBlocked", created_at AS "createdAt"
'''


def hash_password(password):
    # Предварительный SHA-256 сохраняет все 128 символов до обработки bcrypt.
    digest = sha256(password.encode("utf-8")).hexdigest().encode("ascii")
    return "bcrypt-sha256:" + bcrypt.hashpw(digest, bcrypt.gensalt()).decode()


def verify_password(password, stored):
    if stored.startswith("bcrypt-sha256:"):
        digest = sha256(password.encode("utf-8")).hexdigest().encode("ascii")
        return bcrypt.checkpw(digest, stored.partition(":")[2].encode())
    # Учебные записи используют обычный bcrypt.
    encoded = password.encode("utf-8")
    return len(encoded) <= 72 and bcrypt.checkpw(encoded, stored.encode())


def create_account(db, body, role):
    password_hash = hash_password(body.password)
    try:
        return db.execute(
            f"""INSERT INTO accounts (email, password_hash, full_name, role, email_confirmed)
                VALUES (%s, %s, %s, %s, %s) RETURNING {ACCOUNT_FIELDS}""",
            (body.email, password_hash, body.fullName, role, role == "OPERATOR"),
        ).fetchone()
    except UniqueViolation:
        raise APIError(409, "EMAIL_ALREADY_EXISTS") from None


def by_email(db, email):
    row = db.execute("SELECT * FROM accounts WHERE email = %s FOR UPDATE", (email,)).fetchone()
    if row is None:
        raise APIError(404, "ACCOUNT_NOT_FOUND")
    return row


def view_account(db, account_id, role=None):
    return db.execute(
        f"SELECT {ACCOUNT_FIELDS} FROM accounts WHERE id = %s AND (%s::varchar IS NULL OR role = %s)",
        (account_id, role, role),
    ).fetchone()


@endpoint("POST", "/auth/register", m.Registered, 201)
def register(body: m.CreateAccount, db: DB):
    row = create_account(db, body, "USER")
    return {"data": {"accountId": row["id"], "email": row["email"]}}


@endpoint("POST", "/auth/confirm-email", m.Confirmed)
def confirm(body: m.EmailBody, db: DB):
    row = by_email(db, body.email)
    if row["email_confirmed"]:
        raise APIError(409, "EMAIL_ALREADY_CONFIRMED")
    update(db, "accounts", row["id"], {"email_confirmed": True})
    return {"data": {"emailConfirmed": True}}


@endpoint("POST", "/auth/login", m.Identity)
def login(body: m.LoginBody, db: DB):
    row = db.execute("SELECT * FROM accounts WHERE email = %s FOR UPDATE", (body.email,)).fetchone()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise APIError(401, "INVALID_CREDENTIALS")
    if not row["email_confirmed"]:
        raise APIError(403, "EMAIL_NOT_CONFIRMED")
    if row["is_blocked"]:
        raise APIError(403, "ACCOUNT_BLOCKED")
    update(db, "accounts", row["id"], {"is_logged_in": True})
    return {"data": view_account(db, row["id"])}


@endpoint("POST", "/auth/password-reset", m.Changed)
def reset(body: m.ResetPassword, db: DB):
    row = by_email(db, body.email)
    if not row["email_confirmed"]:
        raise APIError(403, "EMAIL_NOT_CONFIRMED")
    update(db, "accounts", row["id"], {
        "password_hash": hash_password(body.newPassword), "is_logged_in": False,
    })
    return {"data": {"passwordChanged": True}}


@endpoint("POST", "/auth/logout", m.Logout)
def logout(request: Request, db: DB):
    row = db.execute(
        "UPDATE accounts SET is_logged_in = false WHERE id = %s AND is_logged_in RETURNING id",
        (request.state.account["id"],),
    ).fetchone()
    if row is None:
        raise APIError(401, "UNAUTHORIZED")
    return {"data": {"loggedOut": True}}


@endpoint("GET", "/account", m.Profile)
def profile(request: Request, db: DB):
    return {"data": view_account(db, request.state.account["id"])}


def account_list(db, role):
    return db.execute(
        f"SELECT {ACCOUNT_FIELDS} FROM accounts WHERE role = %s ORDER BY full_name, id", (role,)
    ).fetchall()


def edit_account(db, account_id, body, role):
    values = body.model_dump(exclude_unset=True)
    changes = {}
    if "fullName" in values:
        changes["full_name"] = values["fullName"]
    if "isBlocked" in values:
        changes["is_blocked"] = values["isBlocked"]
        if values["isBlocked"]:
            changes["is_logged_in"] = False
    if "password" in values:
        changes["password_hash"] = hash_password(values["password"])
        changes["is_logged_in"] = False
    if update(db, "accounts", account_id, changes, role) is None:
        raise APIError(404, "ACCOUNT_NOT_FOUND")
    return {"data": view_account(db, account_id, role)}


@endpoint("GET", "/users", list[m.Account])
def users(db: DB):
    return {"data": account_list(db, "USER")}


@endpoint("PATCH", "/users/{accountId}", m.Account)
def edit_user(accountId: AccountId, body: m.UserPatch, db: DB):
    return edit_account(db, accountId, body, "USER")


@endpoint("GET", "/operators", list[m.Account])
def operators(db: DB):
    return {"data": account_list(db, "OPERATOR")}


@endpoint("GET", "/operators/{accountId}", m.Account | m.Empty)
def operator(accountId: AccountId, db: DB):
    return {"data": view_account(db, accountId, "OPERATOR") or {}}


@endpoint("POST", "/operators", m.Account, 201)
def new_operator(body: m.CreateAccount, db: DB):
    return {"data": create_account(db, body, "OPERATOR")}


@endpoint("PATCH", "/operators/{accountId}", m.Account)
def edit_operator(accountId: AccountId, body: m.OperatorPatch, db: DB):
    return edit_account(db, accountId, body, "OPERATOR")
