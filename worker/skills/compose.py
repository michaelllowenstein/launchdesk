import os

import httpx

from .base import Draft, Skill


class _Safe(dict):
    def __missing__(self, key):
        return ""


TEMPLATES = {
    "friendly": [
        "I just shipped {name}: {tagline}. {angle}",
        "Been building {name} on nights and weekends. {angle} I'd love your feedback.",
        "{name} is live! {tagline}. {angle}",
    ],
    "technical": [
        "{name}: {tagline}. {angle}",
        "New release: {name}. {angle} Built with {stack}.",
        "Show and tell: {name}. {angle} Feedback on the approach is welcome.",
    ],
    "punchy": [
        "{name}. {tagline}. {angle}",
        "Meet {name}. {angle}",
        "{angle} That's why I built {name}.",
    ],
}


def _vars(d: Draft) -> _Safe:
    return _Safe(
        name=d.app.get("name", ""),
        tagline=(d.app.get("tagline") or "").rstrip("."),
        angle=d.angle,
        stack=", ".join(d.app.get("tags") or []),
    )


def angle_picker(d: Draft, cfg) -> Draft:
    angles = list(d.app.get("key_messages") or []) or [d.app.get("tagline") or ""]
    i = int(d.campaign.get("run_count", 0)) % len(angles)
    return d.with_(angle=angles[i]).note(angle_index=i)


def copywriter(d: Draft, cfg) -> Draft:
    tone = cfg.get("tone") or d.bot.get("persona", {}).get("tone", "friendly")
    options = cfg.get("templates") or TEMPLATES.get(tone, TEMPLATES["friendly"])
    # rotate per run and per channel so the same run doesn't post identical text everywhere
    i = (int(d.campaign.get("run_count", 0)) + sum(map(ord, d.kind))) % len(options)
    body = " ".join(options[i].format_map(_vars(d)).split())
    return d.with_(body=body).note(template=i, tone=tone)


LLM_RULES = (
    "You write short social posts for an indie developer announcing their own app. "
    "Write in first person as the developer. Only use facts given to you; never invent users, "
    "numbers, reviews, testimonials or endorsements. No clickbait, no fake urgency, no emojis "
    "unless asked. Do not include links or hashtags; they are added later. "
    "Reply with the post text only."
)


def llm_copywriter(d: Draft, cfg) -> Draft:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return copywriter(d, cfg).note(llm="skipped: no ANTHROPIC_API_KEY")
    tone = cfg.get("tone") or d.bot.get("persona", {}).get("tone", "friendly")
    prompt = (
        f"Channel: {d.kind}. Tone: {tone}. Max {cfg.get('max_chars', 220)} characters.\n"
        f"App: {d.app.get('name')}\nTagline: {d.app.get('tagline')}\n"
        f"Description: {d.app.get('description')}\nAngle for this post: {d.angle}"
    )
    try:
        r = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            json={
                "model": os.environ.get("LLM_MODEL", "claude-sonnet-5"),
                "max_tokens": 400,
                "system": LLM_RULES,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=30,
        )
        r.raise_for_status()
        text = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text").strip()
        return d.with_(body=text).note(llm=True)
    except httpx.HTTPError as e:
        return copywriter(d, cfg).note(llm=f"fallback: {e.__class__.__name__}")


def devto_article(d: Draft, cfg) -> Draft:
    if d.kind != "devto":
        return d
    a = d.app
    title = cfg.get("title") or f"Building {a.get('name')}: {a.get('tagline')}"
    sections = [
        f"I've been building **{a.get('name')}**. {a.get('tagline')}.",
        "## Why I built it",
        a.get("description") or "",
        "## What's new",
        d.angle,
        "## Try it",
        f"{d.link or a.get('url')}" + (f"\n\nSource: {a.get('repo_url')}" if a.get("repo_url") else ""),
        "_I'm the developer of this app. Feedback, good or bad, is very welcome in the comments._",
    ]
    return d.with_(title=title, body="\n\n".join(s for s in sections if s))


SKILLS = [
    Skill("angle_picker", "Angle picker", "compose", "Rotates through the app's key messages run by run.", angle_picker),
    Skill("copywriter", "Copywriter", "compose", "Template copy in the bot's tone. No external calls.", copywriter,
          {"tone": "friendly | technical | punchy (defaults to bot persona)", "templates": "list of strings with {name} {tagline} {angle} {stack}"}),
    Skill("llm_copywriter", "LLM copywriter", "compose", "Claude-written copy with honesty rules; falls back to Copywriter.", llm_copywriter,
          {"tone": "string", "max_chars": "int, default 220"}),
    Skill("devto_article", "Dev.to article", "compose", "Long-form markdown article for Dev.to channels only.", devto_article,
          {"title": "optional string"}),
]
