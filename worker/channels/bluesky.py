
"""Bluesky via AT Protocol. Env: <REF>_APP_PASSWORD (an app password, not your login)."""
import re
from datetime import datetime, timezone

import httpx

from .base import PublishResult, secret, setting

URL_RE = re.compile(r"https?://\S+")
TAG_RE = re.compile(r"(?<![\w#])#([A-Za-z][A-Za-z0-9_]*)")


def _span(text: str, start: int, end: int) -> dict:
    b0 = len(text[:start].encode())
    return {"byteStart": b0, "byteEnd": b0 + len(text[start:end].encode())}


def facets(text: str) -> list[dict]:
    out = []
    for m in URL_RE.finditer(text):
        url = m.group().rstrip(".,!?)")
        out.append({"index": _span(text, m.start(), m.start() + len(url)),
                    "features": [{"$type": "app.bsky.richtext.facet#link", "uri": url}]})
    for m in TAG_RE.finditer(text):
        out.append({"index": _span(text, m.start(), m.end()),
                    "features": [{"$type": "app.bsky.richtext.facet#tag", "tag": m.group(1)}]})
    return out


def publish(channel, post) -> PublishResult:
    pds = setting(channel, "pds", "https://bsky.social")
    handle = channel["handle"]
    with httpx.Client(base_url=f"{pds}/xrpc", timeout=20) as c:
        s = c.post("/com.atproto.server.createSession",
                   json={"identifier": handle, "password": secret(channel, "APP_PASSWORD")})
        s.raise_for_status()
        session = s.json()
        record = {
            "$type": "app.bsky.feed.post",
            "text": post["body"],
            "createdAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "facets": facets(post["body"]),
        }
        r = c.post("/com.atproto.repo.createRecord",
                   headers={"Authorization": f"Bearer {session['accessJwt']}"},
                   json={"repo": session["did"], "collection": "app.bsky.feed.post", "record": record})
        r.raise_for_status()
        rkey = r.json()["uri"].rsplit("/", 1)[-1]
        return PublishResult(f"https://bsky.app/profile/{handle}/post/{rkey}")