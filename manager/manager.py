"""Central playlist management and display check-in API."""

import hashlib
import hmac
import json
import os
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
from tempfile import NamedTemporaryFile

from flask import Flask, abort, jsonify, redirect, render_template, request, send_from_directory, session
from PIL import Image

from content import MAX_MEDIA, is_digest, positive_id, validate_image, validate_manifest


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_app(data, staff_user, staff_password, session_key):
    if not staff_user or len(staff_password) < 16 or len(session_key) < 32:
        raise ValueError("Set a staff username, a password of at least 16 characters and a session key of at least 32 characters")
    app = Flask(__name__)
    app.config.update(SECRET_KEY=session_key, SESSION_COOKIE_SECURE=True,
                      SESSION_COOKIE_SAMESITE="Strict", MAX_CONTENT_LENGTH=MAX_MEDIA + 65536)
    data = Path(data)
    media_dir = data / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    def db():
        conn = sqlite3.connect(data / "manager.db", timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return closing(conn)

    with db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS media (sha256 TEXT PRIMARY KEY, name TEXT NOT NULL, size INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS playlists (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
            CREATE TABLE IF NOT EXISTS revisions (
                id INTEGER PRIMARY KEY, playlist_id INTEGER NOT NULL REFERENCES playlists(id), manifest TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS displays (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, credential TEXT NOT NULL UNIQUE,
                revoked INTEGER NOT NULL DEFAULT 0, assigned INTEGER REFERENCES revisions(id),
                applied INTEGER REFERENCES revisions(id), last_seen TEXT, error TEXT
            );
            CREATE TABLE IF NOT EXISTS assignment_tokens (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, credential TEXT NOT NULL UNIQUE,
                revoked INTEGER NOT NULL DEFAULT 0
            );
        """)

    def bearer():
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            abort(401)
        return digest(token)

    def display(conn):
        row = conn.execute("SELECT * FROM displays WHERE credential=? AND revoked=0", (bearer(),)).fetchone()
        if row is None:
            abort(401)
        return row

    def name_field(form):
        name = form.get("name", "").strip()
        if not 1 <= len(name) <= 120:
            raise ValueError("Name must contain 1–120 characters")
        return name

    def assign(conn, playlist_id, display_ids):
        if (not positive_id(playlist_id) or not isinstance(display_ids, list)
                or not 1 <= len(display_ids) <= 500 or not all(map(positive_id, display_ids))):
            raise ValueError("Supply a playlist ID and 1–500 explicit display IDs")
        ids = sorted(set(display_ids))
        revision = conn.execute("SELECT MAX(id) FROM revisions WHERE playlist_id=?", (playlist_id,)).fetchone()[0]
        if revision is None:
            raise ValueError("Unknown playlist")
        placeholders = ",".join("?" for _ in ids)
        count = conn.execute(f"SELECT count(*) FROM displays WHERE id IN ({placeholders}) AND revoked=0", ids).fetchone()[0]
        if count != len(ids):
            raise ValueError("Unknown or revoked display ID")
        conn.execute(f"UPDATE displays SET assigned=? WHERE id IN ({placeholders}) AND assigned IS NOT ?",
                     [revision, *ids, revision])
        return dict(playlist_id=playlist_id, revision=revision, display_ids=ids)

    @app.after_request
    def prevent_caching(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/healthz")
    def health():
        with db() as conn:
            conn.execute("SELECT count(*) FROM displays").fetchone()
        return {"ok": True}

    @app.post("/api/v1/assignments")
    def assign_api():
        with db() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            if not conn.execute("SELECT 1 FROM assignment_tokens WHERE credential=? AND revoked=0", (bearer(),)).fetchone():
                abort(401)
            payload = request.get_json(silent=True)
            try:
                if not isinstance(payload, dict):
                    raise ValueError("Expected a JSON object")
                return jsonify(saved=True, **assign(conn, payload.get("playlist_id"), payload.get("display_ids")))
            except ValueError as exc:
                return jsonify(error=str(exc)), 400

    @app.post("/api/v1/display/check-in")
    def check_in():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            abort(400)
        applied = payload.get("applied_revision")
        error = payload.get("error")
        if (applied is not None and not positive_id(applied)) or (error is not None and not isinstance(error, str)):
            abort(400)
        with db() as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            row = display(conn)
            if applied is not None and not conn.execute("SELECT 1 FROM revisions WHERE id=?", (applied,)).fetchone():
                applied = None
            conn.execute("UPDATE displays SET last_seen=CURRENT_TIMESTAMP, applied=COALESCE(?, applied), error=? WHERE id=?",
                         (applied, error[:250] if error else None, row["id"]))
            revision = conn.execute("SELECT manifest FROM revisions WHERE id=?", (row["assigned"],)).fetchone()
            return jsonify(assignment=json.loads(revision["manifest"]) if revision else None)

    @app.get("/api/v1/display/media/<sha256>")
    def get_media(sha256):
        with db() as conn:
            row = display(conn)
            revision = conn.execute("SELECT manifest FROM revisions WHERE id=?", (row["assigned"],)).fetchone()
        if not is_digest(sha256) or not revision or not any(
                item["sha256"] == sha256 for item in json.loads(revision["manifest"])["items"]):
            abort(404)
        return send_from_directory(media_dir, sha256, mimetype="application/octet-stream")

    def upload(conn):
        file = request.files.get("image")
        if not file or not file.filename:
            raise ValueError("Select an image")
        with NamedTemporaryFile(dir=media_dir) as tmp:
            file.save(tmp)
            tmp.flush()
            size = os.stat(tmp.name).st_size
            if not 0 < size <= MAX_MEDIA:
                raise ValueError("Image must be at most 32 MiB")
            try:
                validate_image(tmp.name)
            except (OSError, Image.DecompressionBombError) as exc:
                raise ValueError("Invalid image") from exc
            tmp.seek(0)
            sha256 = hashlib.sha256(tmp.read()).hexdigest()
            target = media_dir / sha256
            if not target.exists():
                os.fsync(tmp.fileno())
                os.link(tmp.name, target)
            conn.execute("INSERT OR IGNORE INTO media VALUES (?, ?, ?)", (sha256, file.filename[:180], size))

    def publish(conn, form):
        playlist_id = int(form.get("playlist_id") or 0)
        if playlist_id:
            if not positive_id(playlist_id):
                raise ValueError("Invalid playlist ID")
            row = conn.execute("SELECT name FROM playlists WHERE id=?", (playlist_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown playlist")
            name = row["name"]
        else:
            name = name_field(form)
            playlist_id = conn.execute("INSERT INTO playlists(name) VALUES (?)", (name,)).lastrowid
        items = []
        for line in form.get("items", "").splitlines():
            if not line.strip():
                continue
            parts = line.split()
            if len(parts) != 2:
                raise ValueError("Enter one media ID and duration per line")
            row = conn.execute("SELECT sha256, size FROM media WHERE sha256=?", (parts[0],)).fetchall()
            if len(row) != 1:
                raise ValueError("Unknown or ambiguous media ID")
            items.append(dict(row[0], duration=int(parts[1])))
        revision = conn.execute("INSERT INTO revisions(playlist_id, manifest) VALUES (?, '')", (playlist_id,)).lastrowid
        manifest = dict(playlist_id=playlist_id, name=name, revision=revision, items=items)
        validate_manifest(manifest)
        conn.execute("UPDATE revisions SET manifest=? WHERE id=?", (json.dumps(manifest), revision))

    @app.route("/", methods=["GET", "POST"])
    def dashboard():
        auth = request.authorization
        if (not auth or auth.type != "basic"
                or not hmac.compare_digest(digest(auth.username or ""), digest(staff_user))
                or not hmac.compare_digest(digest(auth.password or ""), digest(staff_password))):
            return "Staff sign-in required", 401, {"WWW-Authenticate": 'Basic realm="Lobby Display staff", charset="UTF-8"'}
        csrf = session.setdefault("csrf", secrets.token_urlsafe(32))
        issued = None
        error = None
        status = 200
        if request.method == "POST":
            if not hmac.compare_digest(digest(request.form.get("csrf", "")), digest(csrf)):
                abort(403)
            form = request.form
            action = form.get("action")
            try:
                with db() as conn, conn:
                    conn.execute("BEGIN IMMEDIATE")
                    if action == "upload":
                        upload(conn)
                    elif action == "publish":
                        publish(conn, form)
                    elif action == "assign":
                        assign(conn, int(form["playlist_id"]), [int(value) for value in form.getlist("display_ids")])
                    elif action in {"enroll", "token"}:
                        table = "displays" if action == "enroll" else "assignment_tokens"
                        token = secrets.token_urlsafe(32)
                        identifier = conn.execute(f"INSERT INTO {table}(name, credential) VALUES (?, ?)",
                                                  (name_field(form), digest(token))).lastrowid
                        issued = (identifier, token)
                    elif action in {"revoke_display", "revoke_token"}:
                        table = "displays" if action == "revoke_display" else "assignment_tokens"
                        identifier = int(form["id"])
                        if not positive_id(identifier):
                            raise ValueError("Invalid credential ID")
                        conn.execute(f"UPDATE {table} SET revoked=1 WHERE id=?", (identifier,))
                    else:
                        raise ValueError("Unknown dashboard action")
            except (ValueError, sqlite3.IntegrityError) as exc:
                error, status = str(exc), 400
            else:
                if issued is None:
                    return redirect("/", code=303)
        with db() as conn:
            displays = conn.execute("""
                SELECT d.*, ap.name AS assigned_name, pp.name AS applied_name FROM displays d
                LEFT JOIN revisions a ON d.assigned=a.id LEFT JOIN playlists ap ON a.playlist_id=ap.id
                LEFT JOIN revisions p ON d.applied=p.id LEFT JOIN playlists pp ON p.playlist_id=pp.id
                ORDER BY d.id
            """).fetchall()
            playlists = conn.execute("""
                SELECT p.*, MAX(r.id) AS revision FROM playlists p
                JOIN revisions r ON r.playlist_id=p.id GROUP BY p.id ORDER BY p.id
            """).fetchall()
            return render_template("dashboard.html", csrf=csrf, displays=displays, playlists=playlists,
                                   media=conn.execute("SELECT * FROM media ORDER BY name").fetchall(),
                                   tokens=conn.execute("SELECT id, name, revoked FROM assignment_tokens ORDER BY id").fetchall(),
                                   issued=issued, error=error), status

    return app


def production_app():
    return create_app(os.environ.get("LOBBY_MANAGER_DATA", "/data"), os.environ["LOBBY_STAFF_USER"],
                      os.environ["LOBBY_STAFF_PASSWORD"], os.environ["LOBBY_SESSION_KEY"])
