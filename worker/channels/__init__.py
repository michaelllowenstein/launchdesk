
from . import bluesky, devto, linkedin, mastodon, webhook
from .base import ChannelError, Publisher, PublishResult

# 'manual' has no publisher on purpose: those posts wait in the queue for you to copy and post by hand.
PUBLISHERS: dict[str, Publisher] = {
    "bluesky": bluesky.publish,
    "mastodon": mastodon.publish,
    "devto": devto.publish,
    "linkedin": linkedin.publish,
    "webhook": webhook.publish,
}

__all__ = ["PUBLISHERS", "ChannelError", "PublishResult"]