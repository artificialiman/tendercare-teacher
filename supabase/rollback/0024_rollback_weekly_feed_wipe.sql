-- Stops the weekly feed wipe scheduled by 0024. Leaves pg_cron installed.
select cron.unschedule(jobid) from cron.job where jobname = 'weekly-feed-wipe';
