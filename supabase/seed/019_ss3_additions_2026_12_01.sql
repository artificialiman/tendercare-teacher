-- Seed data: 7 SS3 additions, 1 December 2026.
--
-- Mirrors scripts/roster/applied/2026-12-01_016.json. Source: the first-term CA
-- record sheets of 2026/2027 (Livestock, English, Civic), confirmed by Mr Iman:
-- Ndubuisi Peter and Audu Vanessa are new; Neri Raphael (written Neo/Neri),
-- Orukpe Glory, Fowowe Isabella Abiola, Alaka Fawas and Abdulsalam Aliyat are
-- existing students who were missing from the roster.
--
-- Run ONCE, after 018, in a transaction.

begin;

insert into students (id, full_name, class_id, admitted_academic_year, admission_type) values
  ('TCH-2026-112', 'Ndubuisi Peter',         'SS3 Science',   '2026/2027', 'transfer_in'),
  ('TCH-2026-113', 'Audu Vanessa',           'SS3 Science',   '2026/2027', 'transfer_in'),
  ('TCH-2026-114', 'Neri Raphael',           'SS3 Science',   '2026/2027', 'transfer_in'),
  ('TCH-2026-115', 'Orukpe Glory',           'SS3 Science',   '2026/2027', 'transfer_in'),
  ('TCH-2026-116', 'Fowowe Isabella Abiola', 'SS3 Science',   '2026/2027', 'transfer_in'),
  ('TCH-2026-117', 'Alaka Fawas',            'SS3 Science',   '2026/2027', 'transfer_in'),
  ('TCH-2026-118', 'Abdulsalam Aliyat',      'SS3 Actuarial', '2026/2027', 'transfer_in');

commit;
