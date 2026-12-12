-- Seed data: 2 name corrections, 12 December 2026 (SS3 Actuarial, JSS1B).
--
-- Mirrors scripts/roster/applied/2026-12-12_019.json. Source: Mr Iman. Ids unchanged.
--
-- Run ONCE, after 022, in a transaction.

begin;

update students set full_name = 'Sobowale Isaac' where id = 'TCH-2025-331'; -- was Shobowale Isaac
update students set full_name = 'Sobowale Faith' where id = 'TCH-2026-056'; -- was Shobowalw Faith

commit;
