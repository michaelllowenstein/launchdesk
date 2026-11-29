from ..limits import limit_for
from .base import Draft, Skill, render


def disclosure(d: Draft, cfg) -> Draft:
    return d.with_(footer=cfg.get("text", "(Disclosure: I built this.)"))


def channel_fitter(d: Draft, cfg) -> Draft:
    limit = int(cfg.get("limit", limit_for(d.kind)))
    if len(render(d)) <= limit:
        return d
    if d.hashtags:  # drop hashtags before cutting words
        d = d.with_(hashtags=())
        if len(render(d)) <= limit:
            return d.note(fitted="dropped hashtags")
    overflow = len(render(d)) - limit
    room = max(len(d.body) - overflow - 1, 0)
    cut = d.body[:room].rsplit(" ", 1)[0].rstrip(",;:. ")
    return d.with_(body=cut + "…").note(fitted=f"trimmed to {limit}")

SKILLS = [
    Skill("disclosure", "Disclosure", "format", 'Adds a short "I built this" note.', disclosure, {"text": "string"}), # pyright: ignore[reportCallIssue]
    Skill("channel_fitter", "Channel fitter", "format", "Trims copy to the channel's length limit, keeping the link.",
          channel_fitter, {"limit": "int, defaults per channel"}),
]