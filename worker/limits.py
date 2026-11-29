"""Per-channel length limits. Mirrored in admin/src/app/islands/vue/post-preview.ts."""
LIMITS: dict[str, int] = {
    "bluesky": 300,
    "mastodon": 500,
    "linkedin": 3000,
    "webhook": 2000,   # Discord content limit
    "manual": 3000,
    "devto": 100_000,
}
DEFAULT_HASHTAGS: dict[str, int] = {"bluesky": 2, "mastodon": 3, "linkedin": 3, "devto": 4}


def limit_for(kind: str) -> int:
    return LIMITS.get(kind, 500)
