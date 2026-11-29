"""Central management integration tests using two simulated displays."""

import hashlib
import importlib
import io
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import unittest
from contextlib import contextmanager
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame
import requests
from PIL import Image
from werkzeug.serving import make_server

import display
import managed
from manager import create_app


def image_bytes(color):
    stream = io.BytesIO()
    Image.new("RGB", (32, 32), color).save(stream, format="PNG")
    return stream.getvalue()


@contextmanager
def serve(app, port=0, tls=None):
    server = make_server("127.0.0.1", port, app, ssl_context=tls)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


class CentralManagement(unittest.TestCase):
    def test_assignment_sync_and_offline_player(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-keyout", str(key), "-out", str(cert), "-days", "1",
                            "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"],
                           check=True, capture_output=True)
            manager = create_app(root / "manager", "staff", "test-password-for-staff", "a" * 32)
            interrupt = False
            invalid_manifest = False

            @manager.after_request
            def interrupt_download(response):
                if interrupt and response.status_code == 200 and response.direct_passthrough:
                    response.direct_passthrough = False
                    response.set_data(response.get_data()[:15])
                elif invalid_manifest and response.is_json and response.json.get("assignment"):
                    data = response.json
                    data["assignment"]["items"][0]["sha256"] = "../invalid"
                    response.set_data(manager.json.dumps(data))
                return response

            staff = manager.test_client()
            self.assertEqual(staff.get("/").status_code, 401)
            auth = ("staff", "test-password-for-staff")
            page = staff.get("/", auth=auth, base_url="https://localhost").text
            csrf = re.search(r'name="csrf" value="([^"]+)"', page)[1]

            def action(action_name, expected, **data):
                response = staff.post("/", auth=auth, base_url="https://localhost",
                                      data=dict(action=action_name, csrf=csrf, **data))
                self.assertEqual(response.status_code, expected)
                return response.text

            def issue(action_name, name):
                return re.search(r"Copy it now\. <code>([^<]+)", action(action_name, 200, name=name))[1]

            def publish(color):
                image = image_bytes(color)
                action("upload", 303, image=(io.BytesIO(image), color + ".png"))
                action("publish", 303, name=color, items=hashlib.sha256(image).hexdigest() + " 1")

            def api(token, playlist, ids):
                headers = {"Authorization": "Bearer " + token} if token else {}
                return staff.post("/api/v1/assignments", headers=headers,
                                  json={"playlist_id": playlist, "display_ids": ids})

            publish("red")
            publish("blue")
            first, second = issue("enroll", "First"), issue("enroll", "Second")
            token = issue("token", "Companion")
            self.assertEqual(api(None, 1, [1]).status_code, 401)
            self.assertEqual(api(first, 1, [1]).status_code, 401)
            action("assign", 303, playlist_id="1", display_ids=["1"])
            action("assign", 303, playlist_id="2", display_ids=["2"])
            self.assertEqual(api(token, 2, [1, 999]).status_code, 400)
            pi1, pi2 = root / "pi1", root / "pi2"
            files1, files2 = managed.managed_dir(pi1), managed.managed_dir(pi2)
            tls = (str(cert), str(key))
            with requests.Session() as session, patch.dict(os.environ, {"LOBBY_DATA_DIR": str(pi1)}):
                session.verify = str(cert)
                local = importlib.import_module("app")
                local.init_db()
                client = local.app.test_client()
                uploaded = client.post("/upload", data={"files": (io.BytesIO(image_bytes("green")), "local.png"),
                                                        "playlist_id": "1"})
                self.assertTrue(uploaded.json["success"])
                self.assertTrue(client.post("/playlists", json={"action": "set_active", "id": 1}).json["success"])
                original = client.get("/api/slideshow-data").json
                self.assertTrue(original["images"][0]["url"].startswith("/uploads/"))

                def revision(path):
                    return managed.playback(path, managed.enrollment(path))["revision"]

                def play(expected):
                    # A freshly started player reads the on-disk state through a fresh local web server.
                    with serve(local.app) as port, patch.object(display, "WEB_URL", f"http://127.0.0.1:{port}"):
                        player = display.SlideshowDisplay()
                        with patch.object(pygame.event, "get", side_effect=[[pygame.event.Event(pygame.QUIT)]]):
                            player.run()
                        self.assertEqual(player.managed_revision["revision"], expected)
                        self.assertEqual(managed.matching_state(files1, managed.enrollment(files1), "applied")["revision"],
                                         expected)

                with serve(manager, tls=tls) as port:
                    origin = f"https://127.0.0.1:{port}"
                    managed.enroll(files1, origin, first)
                    managed.enroll(files2, origin, second)
                    managed.sync_once(files1, session)
                    managed.sync_once(files2, session)
                    self.assertEqual((revision(files1), revision(files2)), (1, 2))
                    self.assertEqual(client.post("/playlists", json={"action": "set_active", "id": 1}).status_code, 409)
                    identifier = client.get("/api/slideshow-data").json["managed"]
                    self.assertEqual(client.post("/api/player-applied", json=identifier,
                                                 environ_overrides={"REMOTE_ADDR": "192.0.2.2"}).status_code, 403)
                    self.assertFalse((files1 / "applied.json").exists())
                    play(1)
                    managed.sync_once(files1, session)
                    self.assertRegex(staff.get("/", auth=auth).text,
                                     r"<td>red · 1</td>\s+<td>red · 1</td>")
                    saved = api(token, 2, [1, 2]).json
                    self.assertEqual(saved, {"saved": True, "playlist_id": 2, "revision": 2, "display_ids": [1, 2]})
                    self.assertEqual(api(token, 2, [2, 1]).json, saved)
                    invalid_manifest = True
                    managed.sync_once(files1, session)
                    self.assertEqual(revision(files1), 1)
                    self.assertIn("validate", managed.read_json(files1 / "status.json")["error"])
                    invalid_manifest = False
                    interrupt = True
                    managed.sync_once(files1, session)
                    self.assertEqual(revision(files1), 1)
                    self.assertIn("validation", managed.read_json(files1 / "status.json")["error"])
                    self.assertFalse(list((files1 / "media").glob(".download-*")))
                # Simulate a reboot while the manager is offline.
                managed.sync_once(files1, session)
                self.assertIn("connection", managed.read_json(files1 / "status.json")["error"])
                local = importlib.reload(local)
                play(1)
                interrupt = False
                with serve(manager, port=port, tls=tls):
                    managed.sync_once(files1, session)
                    self.assertEqual(revision(files1), 2)
                    self.assertEqual(managed.read_json(files1 / "applied.json")["revision"], 1)
                    play(2)
                    managed.sync_once(files1, session)
                    action("revoke_display", 303, id="1")
                    managed.sync_once(files1, session)
                    self.assertIn("401", managed.read_json(files1 / "status.json")["error"])
                    self.assertEqual(revision(files1), 2)
                    action("revoke_token", 303, id="1")
                    self.assertEqual(api(token, 1, [2]).status_code, 401)
                (files1 / "enrollment.json").unlink()
                self.assertEqual(local.app.test_client().get("/api/slideshow-data").json, original)


if __name__ == "__main__":
    unittest.main()
