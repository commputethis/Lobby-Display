"""Seed or verify the running manager. Execute inside the manager container."""

import base64
import hashlib
from io import BytesIO
from http.client import HTTPConnection
import json
import os
import re
import sys
from urllib.parse import urlencode

from PIL import Image


AUTH = base64.b64encode(
    f"{os.environ['LOBBY_STAFF_USER']}:{os.environ['LOBBY_STAFF_PASSWORD']}".encode()
).decode()


def request(method, path, body=None, **headers):
    conn = HTTPConnection("127.0.0.1", 8000, timeout=5)
    try:
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        return response.status, response.getheader("Set-Cookie"), response.read()
    finally:
        conn.close()


status, cookie, page = request("GET", "/", Authorization="Basic " + AUTH)
assert status == 200 and b"Lobby Display Manager" in page
assert request("GET", "/healthz")[0] == 200
if sys.argv[1] == "verify":
    assert b"Smoke Playlist" in page and b"Smoke Display" in page and b"smoke.png" in page
    print("Manager dashboard, playlist, enrollment, and media survived recreation.")
else:
    csrf = re.search(rb'name="csrf" value="([^"]+)"', page)[1].decode()
    headers = {"Authorization": "Basic " + AUTH, "Cookie": cookie.split(";", 1)[0]}

    def submit(**fields):
        return request("POST", "/", urlencode(dict(csrf=csrf, **fields)),
                       **headers, **{"Content-Type": "application/x-www-form-urlencoded"})

    buffer = BytesIO()
    Image.new("RGB", (16, 16), "green").save(buffer, format="PNG")
    image = buffer.getvalue()
    multipart = (f'--smoke\r\nContent-Disposition: form-data; name="csrf"\r\n\r\n{csrf}\r\n'
                 '--smoke\r\nContent-Disposition: form-data; name="action"\r\n\r\nupload\r\n'
                 '--smoke\r\nContent-Disposition: form-data; name="image"; filename="smoke.png"\r\n'
                 'Content-Type: image/png\r\n\r\n').encode() + image + b"\r\n--smoke--\r\n"
    assert request("POST", "/", multipart, **headers, **{"Content-Type": "multipart/form-data; boundary=smoke"})[0] == 303
    assert submit(action="publish", name="Smoke Playlist", items=hashlib.sha256(image).hexdigest() + " 5")[0] == 303
    status, _, page = submit(action="enroll", name="Smoke Display")
    assert status == 200
    token = re.search(rb"Copy it now\. <code>([^<]+)", page)[1].decode()
    assert submit(action="assign", playlist_id=1, display_ids=1)[0] == 303
    status, _, body = request("POST", "/api/v1/display/check-in", "{}",
                              Authorization="Bearer " + token, **{"Content-Type": "application/json"})
    assert status == 200 and json.loads(body)["assignment"]["revision"] == 1
    print("Manager dashboard, upload, publication, enrollment, assignment, and check-in passed.")
