
"""Your own Discord or Slack server. Env: <REF>_URL (the incoming-webhook URL). settings.format = discord | slack"""
import httpx

from .base import PublishResult, secret, setting


def publish(channel, post) -> PublishResult:
    fmt = setting(channel, "format", "discord")
    text = post["body"] if not post.get("title") else f"**{post['title']}**\n{post['body']}"
    payload = {"content": text[:2000]} if fmt == "discord" else {"text": text}
    httpx.post(secret(channel, "URL"), json=payload, timeout=15).raise_for_status()
    return PublishResult(None)
