-- Weekly feed wipe, scheduled inside the database (0016 left it unscheduled).
--
-- Invariant: feed activity is deleted automatically every week.
-- pg_cron runs the delete as the database owner, so no key or token has to
-- live anywhere outside Supabase, and nothing depends on a second service
-- staying up. Sunday 02:00 UTC (03:00 Lagos). feed_reactions go with their
-- posts (on delete cascade, 0016).
--
-- feed_comments / feed_likes are NOT wiped here: feed_comments.author_student_id
-- feeds the alumni graduation snapshot (0008). Only feed_posts (0016) is the
-- weekly-retention table.
--
-- Check it ran:  select * from cron.job_run_details order by start_time desc limit 5;

create extension if not exists pg_cron with schema pg_catalog;

select cron.unschedule(jobid) from cron.job where jobname = 'weekly-feed-wipe';

select cron.schedule(
  'weekly-feed-wipe',
  '0 2 * * 0',
  $$delete from public.feed_posts where created_at < now() - interval '7 days'$$
);
