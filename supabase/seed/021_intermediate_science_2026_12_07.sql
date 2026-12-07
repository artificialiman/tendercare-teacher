-- Seed data: new junior subject, 7 December 2026.
--
-- Intermediate Science is taught in every JSS arm this session (confirmed by Mr Iman).
-- 001 does not list it; the teacher app adds it in scripts/generate_teacher_data.py (EXTRA_SUBJECTS).
--
-- Run ONCE, after 020, in a transaction.

begin;

insert into subjects (name) values ('Intermediate Science') on conflict do nothing;

insert into class_subjects (class_id, subject_id)
select c, (select id from subjects where name = 'Intermediate Science')
from unnest(array['JSS1A','JSS1B','JSS2A','JSS2B','JSS3A','JSS3B']) as c
on conflict do nothing;

commit;
