-- Starter data: skill catalog (worker re-syncs it), one app, three bots, two safe channels.
insert into skills (key, name, kind, description) values
  ('angle_picker',   'Angle picker',      'compose', 'Rotates through the app''s key messages run by run.'),
  ('copywriter',     'Copywriter',        'compose', 'Template copy in the bot''s tone. No external calls.'),
  ('llm_copywriter', 'LLM copywriter',    'compose', 'Claude-written copy with honesty rules; falls back to Copywriter.'),
  ('devto_article',  'Dev.to article',    'compose', 'Long-form markdown article for Dev.to channels only.'),
  ('utm_link',       'UTM link',          'enrich',  'Adds the app link with per-channel UTM tags.'),
  ('hashtags',       'Hashtags',          'enrich',  'Turns app tags into a small number of hashtags.'),
  ('disclosure',     'Disclosure',        'format',  'Adds a short "I built this" note.'),
  ('channel_fitter', 'Channel fitter',    'format',  'Trims copy to the channel''s length limit, keeping the link.'),
  ('require_link',   'Require link',      'guard',   'Skips the post if there is no link.'),
  ('blocklist',      'Blocklist',         'guard',   'Skips the post if it contains any listed word.'),
  ('quiet_hours',    'Quiet hours',       'guard',   'Delays posts that would land inside quiet hours.')
on conflict (key) do nothing;

insert into apps (slug, name, tagline, description, url, repo_url, tags, key_messages) values
  ('sample-app', 'Sample App', 'Replace me with your first launch',
   'A short paragraph about what the app does, who it is for, and what makes it different.',
   'https://example.com', null, array['dotnet','angular','opensource'],
   array['It turns a 20-minute chore into a 2-minute one.',
         'Built in the open, feedback shapes the roadmap.',
         'Free for personal use.']);

insert into bots (name, description, persona, approval_mode) values
  ('Launch announcer', 'Short launch posts for social feeds.', '{"tone":"friendly"}', 'manual'),
  ('Dev diary',        'Long-form build notes for Dev.to.',    '{"tone":"technical"}', 'manual'),
  ('Community nudge',  'Copy-ready posts for communities you post to by hand.', '{"tone":"technical"}', 'manual');

insert into bot_skills (bot_id, position, skill_key, config)
select b.id, s.pos, s.key, s.cfg::jsonb
from bots b
join (values
  ('Launch announcer', 0, 'angle_picker',   '{}'),
  ('Launch announcer', 1, 'copywriter',     '{}'),
  ('Launch announcer', 2, 'utm_link',       '{}'),
  ('Launch announcer', 3, 'hashtags',       '{"max":2}'),
  ('Launch announcer', 4, 'channel_fitter', '{}'),
  ('Launch announcer', 5, 'require_link',   '{}'),
  ('Launch announcer', 6, 'quiet_hours',    '{"start":22,"end":7,"tz":"UTC"}'),
  ('Dev diary',        0, 'angle_picker',   '{}'),
  ('Dev diary',        1, 'utm_link',       '{}'),
  ('Dev diary',        2, 'devto_article',  '{}'),
  ('Dev diary',        3, 'hashtags',       '{"max":4}'),
  ('Community nudge',  0, 'angle_picker',   '{}'),
  ('Community nudge',  1, 'copywriter',     '{}'),
  ('Community nudge',  2, 'utm_link',       '{}'),
  ('Community nudge',  3, 'disclosure',     '{}'),
  ('Community nudge',  4, 'channel_fitter', '{}')
) as s(bot, pos, key, cfg) on s.bot = b.name;

insert into channels (kind, name, handle, secret_ref, settings, daily_cap, min_interval_minutes) values
  ('manual',  'Communities (copy & paste)', '', null, '{"note":"Reddit, Hacker News, Product Hunt, forums: read each community''s self-promo rules, then post by hand."}', 5, 0),
  ('webhook', 'My Discord',                 '', 'DISCORD_MAIN', '{"format":"discord"}', 5, 60);

insert into bot_channels (bot_id, channel_id)
select b.id, c.id from bots b, channels c
where (b.name = 'Launch announcer' and c.name = 'My Discord')
   or (b.name = 'Community nudge'  and c.name = 'Communities (copy & paste)');
