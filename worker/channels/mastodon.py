
"""Mastodon. Env: <REF>_ACCESS_TOKEN (write:statuses scope). settings.instance = https://your.instance"""
import httpx

from .base import PublishResult, secret, setting


def publish(channel, post) -> PublishResult:
    r = httpx.post(
        f"{setting(channel, 'instance')}/api/v1/statuses",
        headers={"Authorization": f"Bearer {secret(channel, 'ACCESS_TOKEN')}", "Idempotency-Key": str(post["id"])},
        data={"status": post["body"], "visibility": setting(channel, "visibility", "public")},
        timeout=20,
    )
    r.raise_for_status()
    return PublishResult(r.json().get("url"))