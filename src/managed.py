"""Opt-in display enrollment and persistent, atomic playlist synchronization."""

import argparse
from datetime import datetime, timezone
import getpass
import hashlib
import json
import os
from pathlib import Path
import secrets
from tempfile import NamedTemporaryFile
import time
from urllib.parse import urlsplit

import requests
from PIL import Image

from content import validate_image, validate_manifest


def managed_dir(data_dir):
    return Path(data_dir) / "managed"


def read_json(path):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return None


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_json(path, value):
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            json.dump(value, tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
            temporary.replace(path)
            sync_directory(path.parent)
        finally:
            temporary.unlink(missing_ok=True)


def enrollment(root):
    return read_json(root / "enrollment.json")


def matching_state(root, config, name):
    if config:
        state = read_json(root / (name + ".json"))
        if state and state["generation"] == config["generation"]:
            return state
    return {}


def playback(root, config):
    state = matching_state(root, config, "active")
    return state.get("manifest")


def acknowledge(root, generation, revision):
    config = enrollment(root)
    active = playback(root, config)
    if not active or generation != config["generation"] or revision != active["revision"]:
        return False
    applied = {"generation": generation, "revision": revision}
    if matching_state(root, config, "applied") != applied:
        atomic_json(root / "applied.json", applied)
    return True


def enroll(root, url, token):
    url = url.rstrip("/")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path or any(c.isspace() for c in url)
            or parsed.port == 0):
        raise ValueError("Use an HTTPS origin such as https://lobby-manager.example.com")
    if not token or any(c.isspace() for c in token):
        raise ValueError("Enter the enrollment credential from the manager")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    atomic_json(root / "enrollment.json", dict(url=url, token=token, generation=secrets.token_hex(16)))


class SyncError(Exception):
    pass


def manager_request(session, config, method, path, **kwargs):
    response = session.request(method, config["url"] + "/api/v1/display/" + path,
                               headers={"Authorization": "Bearer " + config["token"]},
                               timeout=(5, 15), allow_redirects=False, stream=True, **kwargs)
    if response.status_code != 200:
        response.close()
        raise SyncError(f"Manager returned HTTP {response.status_code}")
    return response


def bounded_chunks(response, limit):
    total = 0
    deadline = time.monotonic() + 120
    for chunk in response.iter_content(65536):
        total += len(chunk)
        if total > limit or time.monotonic() > deadline:
            raise SyncError("Manager response exceeds transfer limits")
        yield chunk


def ensure_media(session, config, cache, item):
    target = cache / item["sha256"]
    if target.is_file():
        hasher = hashlib.sha256()
        with target.open("rb") as existing:
            for chunk in iter(lambda: existing.read(65536), b""):
                hasher.update(chunk)
        if target.stat().st_size == item["size"] and hasher.hexdigest() == item["sha256"]:
            return
    with NamedTemporaryFile(dir=cache, prefix=".download-", delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            hasher = hashlib.sha256()
            with manager_request(session, config, "GET", "media/" + item["sha256"]) as response:
                for chunk in bounded_chunks(response, item["size"]):
                    hasher.update(chunk)
                    tmp.write(chunk)
            if tmp.tell() != item["size"] or hasher.hexdigest() != item["sha256"]:
                raise SyncError("Downloaded media failed size or SHA-256 validation")
            tmp.flush()
            validate_image(temporary)
            os.fsync(tmp.fileno())
            temporary.replace(target)
            sync_directory(cache)
        finally:
            temporary.unlink(missing_ok=True)


def sync_once(root, session):
    config = enrollment(root)
    if not config:
        return
    previous = matching_state(root, config, "status")
    status = dict(generation=config["generation"], last_check_in=previous.get("last_check_in"),
                  assigned=previous.get("assigned"), error=None)
    try:
        applied = matching_state(root, config, "applied")
        with manager_request(session, config, "POST", "check-in",
                             json=dict(applied_revision=applied.get("revision"), error=previous.get("error"))) as response:
            manifest = json.loads(b"".join(bounded_chunks(response, 128 * 1024)))["assignment"]
        status["last_check_in"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if manifest is None:
            status["assigned"] = None
        else:
            validate_manifest(manifest)
            status["assigned"] = {key: manifest[key] for key in ("name", "revision")}
            if manifest != playback(root, config):
                cache = root / "media"
                cache.mkdir(mode=0o700, exist_ok=True)
                sync_directory(root)
                # The worker is the only downloader. Remove partial files from a power loss.
                for partial in cache.glob(".download-*"):
                    partial.unlink()
                for item in manifest["items"]:
                    if enrollment(root) != config:
                        return
                    ensure_media(session, config, cache, item)
                if enrollment(root) == config:
                    atomic_json(root / "active.json", dict(generation=config["generation"], manifest=manifest))
    except SyncError as exc:
        status["error"] = str(exc)
    except requests.RequestException as exc:
        status["error"] = f"Manager connection or transfer failed ({type(exc).__name__})"
    except (OSError, ValueError, KeyError, TypeError, Image.DecompressionBombError) as exc:
        status["error"] = f"Could not validate or store update ({type(exc).__name__})"
    if enrollment(root) == config:
        atomic_json(root / "status.json", status)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["enroll", "unenroll", "status", "run"])
    parser.add_argument("url", nargs="?")
    args = parser.parse_args()
    root = managed_dir(os.environ.get("LOBBY_DATA_DIR", "/opt/lobby-display"))
    if args.action == "enroll":
        if not args.url:
            parser.error("enroll requires an HTTPS manager URL")
        try:
            enroll(root, args.url, getpass.getpass("Display enrollment credential: "))
        except ValueError as exc:
            parser.error(str(exc))
        print("Enrolled. Check the local web dashboard for sync progress.")
    elif args.action == "unenroll":
        (root / "enrollment.json").unlink(missing_ok=True)
        if root.exists():
            sync_directory(root)
        print("Standalone mode. The player will resume the local playlist.")
    elif args.action == "status":
        config = enrollment(root)
        if config:
            print(json.dumps({"manager": config["url"], **matching_state(root, config, "status"),
                              "applied_revision": matching_state(root, config, "applied").get("revision")}, indent=2))
        else:
            print("Standalone mode")
    else:
        with requests.Session() as session:
            while True:
                sync_once(root, session)
                time.sleep(15)


if __name__ == "__main__":
    main()
