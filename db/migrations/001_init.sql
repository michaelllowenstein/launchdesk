-- LaunchDesk schema. Runs automatically on first Postgres boot (docker-entrypoint-initdb.d).
create extension if not exists pgcrypto;

create table apps (
  id           uuid primary key default gen_random_uuid(),
  slug         text unique not null check (slug ~ '^[a-z0-9-]+$'),
  name         text not null,
  tagline      text not null default '',
  description  text not null default '',
  url          text not null,
  repo_url     text,
  tags         text[] not null default '{}',
  key_messages text[] not null default '{}',   -- the "angles" bots rotate through
  launched_on  date,
  created_at   timestamptz not null default now()
);

-- Catalog mirrored from the Python skill registry (worker upserts on startup).
create table skills (
  key           text primary key,
  name          text not null,
  kind          text not null check (kind in ('compose','enrich','format','guard')),
  description   text not null default '',
  config_schema jsonb not null default '{}',
  version       text not null default '1',
  synced_at     timestamptz not null default now()
);

create table bots (
  id            uuid primary key default gen_random_uuid(),
  name          text unique not null,
  description   text not null default '',
  persona       jsonb not null default '{"tone":"friendly"}',
  approval_mode text not null default 'manual' check (approval_mode in ('manual','auto')),
  status        text not null default 'active' check (status in ('active','paused')),
  created_at    timestamptz not null default now()
);

-- A bot = an ordered pipeline of reusable skills.
create table bot_skills (
  bot_id    uuid not null references bots(id) on delete cascade,
  position  int  not null,
  skill_key text not null references skills(key),
  config    jsonb not null default '{}',
  enabled   boolean not null default true,
  primary key (bot_id, position)
);

create table channels (
  id                   uuid primary key default gen_random_uuid(),
  kind                 text not null check (kind in ('bluesky','mastodon','devto','linkedin','webhook','manual')),
  name                 text unique not null,
  handle               text not null default '',
  secret_ref           text check (secret_ref ~ '^[A-Z][A-Z0-9_]*$'),  -- env var prefix; secrets never live in the DB
  settings             jsonb not null default '{}',
  daily_cap            int not null default 3 check (daily_cap between 0 and 50),
  min_interval_minutes int not null default 120 check (min_interval_minutes >= 0),
  enabled              boolean not null default true,
  created_at           timestamptz not null default now()
);

create table bot_channels (
  bot_id     uuid not null references bots(id) on delete cascade,
  channel_id uuid not null references channels(id) on delete cascade,
  primary key (bot_id, channel_id)
);

create table campaigns (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  app_id      uuid not null references apps(id) on delete cascade,
  bot_id      uuid not null references bots(id) on delete restrict,
  cadence     text not null default 'once' check (cadence in ('once','daily','weekly')),
  status      text not null default 'draft' check (status in ('draft','running','paused','done')),
  starts_at   timestamptz not null default now(),
  ends_at     timestamptz,
  next_run_at timestamptz,
  run_count   int not null default 0,
  created_at  timestamptz not null default now()
);

create table posts (
  id            uuid primary key default gen_random_uuid(),
  campaign_id   uuid references campaigns(id) on delete set null,
  bot_id        uuid references bots(id) on delete set null,
  channel_id    uuid not null references channels(id) on delete cascade,
  app_id        uuid references apps(id) on delete set null,
  status        text not null check (status in
                  ('pending_approval','approved','publishing','published','manual_ready','failed','rejected','skipped')),
  title         text,
  body          text not null,
  meta          jsonb not null default '{}',
  -- same hash for API edits and worker inserts, so dedupe never drifts between languages
  content_hash  text generated always as (
                  encode(digest(lower(regexp_replace(coalesce(title,'') || E'\n' || body, '\s+', ' ', 'g')), 'sha256'), 'hex')
                ) stored,
  scheduled_for timestamptz not null default now(),
  published_at  timestamptz,
  external_url  text,
  error         text,
  attempts      int not null default 0,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
create index posts_status_sched on posts (status, scheduled_for);
create index posts_channel_pub  on posts (channel_id, published_at desc);
create index posts_channel_hash on posts (channel_id, content_hash);

create table settings (
  key   text primary key,
  value jsonb not null
);
insert into settings (key, value) values ('kill_switch', 'false');

create table events (
  id      bigserial primary key,
  ts      timestamptz not null default now(),
  level   text not null default 'info' check (level in ('info','warn','error')),
  source  text not null,
  message text not null,
  data    jsonb not null default '{}'
);
create index events_ts on events (ts desc);
