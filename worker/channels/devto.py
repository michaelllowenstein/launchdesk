
"""Dev.to (Forem). Env: <REF>_API_KEY. Creates an unpublished draft unless settings.publish is true."""
import httpx

from .base import PublishResult, secret, setting


def publish(channel, post) -> PublishResult:
    article = {
        "title": post.get("title") or "Untitled",
        "body_markdown": post["body"],
        "published": bool(setting(channel, "publish", False)),
        "tags": (post.get("meta") or {}).get("tags", [])[:4],
    }
    r = httpx.post("https://dev.to/api/articles", headers={"api-key": secret(channel, "API_KEY")},
                   json={"article": article}, timeout=30)
    r.raise_for_status()
    return PublishResult(r.json().get("url"))