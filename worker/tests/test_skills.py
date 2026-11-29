
from datetime import datetime, timedelta, timezone

from worker.guardrails import decide
from worker.skills import Draft, render, run_pipeline
from worker.skills.guard import next_allowed

APP = {"id": "a1", "slug": "tidy", "name": "Tidy", "tagline": "Clean inboxes fast", "description": "d",
       "url": "https://tidy.example", "tags": ["dotnet", "open source"], "key_messages": ["One.", "Two."]}
BOT = {"id": "b1", "persona": {"tone": "friendly"}, "approval_mode": "manual"}


def draft(kind="bluesky", run=0):
    return Draft(app=APP, bot=BOT, channel={"kind": kind, "name": kind}, campaign={"name": "Launch Week", "run_count": run})


FULL = [("angle_picker", {}), ("copywriter", {}), ("utm_link", {}), ("hashtags", {}), ("channel_fitter", {})]


def test_pipeline_builds_post_with_utm_and_tags():
    d = run_pipeline(draft(), FULL)
    text = render(d)
    assert "utm_source=bluesky" in text and "utm_campaign=launch-week" in text
    assert "#Dotnet" in text and "#OpenSource" in text
    assert d.angle == "One."


def test_angles_rotate_by_run():
    assert run_pipeline(draft(run=1), FULL).angle == "Two."


def test_fitter_respects_limit_and_keeps_link():
    long_app = {**APP, "key_messages": ["word " * 200]}
    d = Draft(app=long_app, bot=BOT, channel={"kind": "bluesky"}, campaign={"name": "x", "run_count": 0})
    out = render(run_pipeline(d, FULL))
    assert len(out) <= 300 and "https://tidy.example" in out


def test_guard_stops_pipeline():
    d = run_pipeline(draft(), [("angle_picker", {}), ("copywriter", {}), ("blocklist", {"words": ["tidy"]}), ("utm_link", {})])
    assert d.skip_reason and d.meta["skipped_by"] == "blocklist" and d.link == ""


def test_unknown_skill_skips():
    assert run_pipeline(draft(), [("nope", {})]).skip_reason == "unknown skill: nope"


def test_devto_article_only_on_devto():
    steps = [("angle_picker", {}), ("utm_link", {}), ("devto_article", {}), ("hashtags", {})]
    d = run_pipeline(draft("devto"), steps)
    assert d.title and "## Try it" in d.body and d.meta["tags"] == ["dotnet", "opensource"]
    assert run_pipeline(draft("mastodon"), steps).title is None


def test_quiet_hours_window():
    late = datetime(2026, 1, 1, 23, 0, tzinfo=timezone.utc)
    assert next_allowed(late, 22, 7, "UTC") == datetime(2026, 1, 2, 7, 0, tzinfo=timezone.utc)
    assert next_allowed(datetime(2026, 1, 1, 12, tzinfo=timezone.utc), 22, 7, "UTC") is None


def test_guardrail_decisions():
    now = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    ch = {"enabled": True, "daily_cap": 2, "min_interval_minutes": 60}
    assert decide(now, ch, {"today": 0}, False).action == "ok"
    assert decide(now, ch, {"today": 2}, False).action == "defer"
    assert decide(now, ch, {"today": 0, "duplicate": True}, False).action == "skip"
    assert decide(now, ch, {"today": 0, "last_at": now - timedelta(minutes=10)}, False).retry_at == now + timedelta(minutes=50)
    assert decide(now, ch, {}, True).reason == "kill switch is on"