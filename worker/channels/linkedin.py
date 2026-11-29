
"""LinkedIn Posts API. Env: <REF>_ACCESS_TOKEN (w_member_social).
settings.author_urn = urn:li:person:xxxx ; settings.version (or env LINKEDIN_VERSION) = YYYYMM"""
import os
import re

import httpx

from .base import ChannelError, PublishResult, secret, setting

RESERVED = re.compile(r"([\\|{}@\[\]()<>*_~])")
TAG = re.compile(r"#(\w+)")


def little_text(text: str) -> str:
    """LinkedIn 'little text' format: escape reserved chars, keep hashtags as hashtag templates."""
    escaped = RESERVED.sub(r"\\\1", text)
    return TAG.sub(lambda m: "{hashtag|\\#|" + m.group(1) + "}", escaped)


def publish(channel, post) -> PublishResult:
    version = (channel.get("settings") or {}).get("version") or os.environ.get("LINKEDIN_VERSION")
    if not version:
        raise ChannelError("set settings.version or LINKEDIN_VERSION (YYYYMM)")
    r = httpx.post(
        "https://api.linkedin.com/rest/posts",
        headers={
            "Authorization": f"Bearer {secret(channel, 'ACCESS_TOKEN')}",
            "LinkedIn-Version": str(version),
            "X-Restli-Protocol-Version": "2.0.0",
        },
        json={
            "author": setting(channel, "author_urn"),
            "commentary": little_text(post["body"]),
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
        },
        timeout=20,
    )
    r.raise_for_status()
    urn = r.headers.get("x-restli-id")
    return PublishResult(f"https://www.linkedin.com/feed/update/{urn}" if urn else None)