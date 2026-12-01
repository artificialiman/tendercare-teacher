-- Seed data: 1 name correction + 2 additions, 1 December 2026.
--
-- Mirrors scripts/roster/applied/2026-12-01_015.json. Source: the first-term CA
-- record sheets of 2026/2027. TCH-2026-020 is Adeboye Victoria (Adeola) on every
-- sheet; Hassan Mariam (JSS3A) and Ilo David (JSS3B) are on every sheet for their
-- class but were missing from the roster. Ids continue the TCH-2026 sequence.
--
-- Run ONCE, after 017, in a transaction.

begin;

update students set full_name = 'Adeboye Victoria' where id = 'TCH-2026-020'; -- was Adeboye Waliat

insert into students (id, full_name, class_id, admitted_academic_year, admission_type) values
  ('TCH-2026-110', 'Hassan Mariam', 'JSS3A', '2026/2027', 'transfer_in'),
  ('TCH-2026-111', 'Ilo David',     'JSS3B', '2026/2027', 'transfer_in');

commit;
