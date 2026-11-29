"""Shared limits and validation for managed slideshow content."""

import re

from PIL import Image

MAX_MEDIA = 32 * 1024 * 1024
MAX_ITEMS = 100
MAX_PLAYLIST_BYTES = 1024 * 1024 * 1024


def is_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def positive_id(value):
    return type(value) is int and 0 < value < 2**63


def validate_image(path):
    with Image.open(path) as image:
        if image.format not in {"PNG", "JPEG", "GIF", "BMP", "WEBP"}:
            raise ValueError("Unsupported image format")
        if image.width * image.height > 20_000_000:
            raise ValueError("Image exceeds 20 megapixels")
        image.load()


def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("Invalid assignment manifest")
    if not positive_id(manifest.get("playlist_id")) or not positive_id(manifest.get("revision")):
        raise ValueError("Invalid playlist ID or revision")
    if not isinstance(manifest.get("name"), str) or not 1 <= len(manifest["name"]) <= 120:
        raise ValueError("Invalid playlist name")
    items = manifest.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
        raise ValueError("Invalid playlist length")
    total = 0
    for item in items:
        if (not isinstance(item, dict) or not is_digest(item.get("sha256"))
                or not positive_id(item.get("size")) or item["size"] > MAX_MEDIA
                or not positive_id(item.get("duration")) or item["duration"] > 86400):
            raise ValueError("Invalid playlist item")
        total += item["size"]
    if total > MAX_PLAYLIST_BYTES:
        raise ValueError("Playlist exceeds the storage limit")
