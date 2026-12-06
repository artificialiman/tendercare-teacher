-- Seed data: 1 class move, 6 December 2026.
--
-- Mirrors scripts/roster/applied/2026-12-06_017.json. Confirmed by Mr Iman:
-- Adeshina Fawaz is no longer a Science student and moves to SS2 Actuarial
-- (his History, Livestock and Civic scores are on the SS2 Art sheets).
--
-- Run ONCE, after 019, in a transaction.

begin;

update students set class_id = 'SS2 Actuarial' where id = 'TCH-2025-188'; -- was SS2 Science

commit;
