-- Seed data: 45 students marked as left, 8 December 2026.
--
-- Mirrors scripts/roster/applied/2026-12-08_018.json. Mr Iman: any student with
-- neither a CA nor an exam score in 2026/2027 First Term is no longer a student.
-- Soft removal only (active = false); scores and history stay.
--
-- Run ONCE, after 021, in a transaction.

begin;

update students set active = false where id = 'TCH-2025-010'; -- Chris Ukpah Rejoice (JSS2A)
update students set active = false where id = 'TCH-2025-018'; -- Muritala Farhan (JSS2A)
update students set active = false where id = 'TCH-2025-052'; -- Oyeniran Michelle (JSS2B)
update students set active = false where id = 'TCH-2025-056'; -- Tijani Anjolaoluwa (JSS2B)
update students set active = false where id = 'TCH-2025-061'; -- Agbabiaka Ella (JSS3A)
update students set active = false where id = 'TCH-2025-065'; -- Ayoade Flourish (JSS3A)
update students set active = false where id = 'TCH-2025-066'; -- Bakare Gabriel (JSS3A)
update students set active = false where id = 'TCH-2025-070'; -- Edeniyi Ukharia (JSS3A)
update students set active = false where id = 'TCH-2025-090'; -- Tijani Olamiposi (JSS3A)
update students set active = false where id = 'TCH-2025-100'; -- Ganiu Aliyat (JSS3B)
update students set active = false where id = 'TCH-2025-104'; -- Muritala Rokibat (JSS3B)
update students set active = false where id = 'TCH-2025-105'; -- Ochege Rhoda (JSS3B)
update students set active = false where id = 'TCH-2025-108'; -- Olatunbosun Daniel (JSS3B)
update students set active = false where id = 'TCH-2025-110'; -- Onifade Ayomide (JSS3B)
update students set active = false where id = 'TCH-2025-115'; -- Yakubu Moses (JSS3B)
update students set active = false where id = 'TCH-2025-116'; -- Abdul Rasheed Rodiat (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-123'; -- Amusat Khalilulahi O (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-124'; -- Faruk Aransiola (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-126'; -- Emmanuel Ayowole (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-147'; -- Salawudeen Fawas (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-161'; -- Ambrose Emmanuella (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-162'; -- Ariyo Moses (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-163'; -- Ayoade Doris (SS1 Unassigned)
update students set active = false where id = 'TCH-2025-202'; -- Bamidele Goodluck (SS2 Science)
update students set active = false where id = 'TCH-2025-230'; -- Oyesanya Israel (SS2 Science)
update students set active = false where id = 'TCH-2025-236'; -- Ekum honesty (SS2 Actuarial)
update students set active = false where id = 'TCH-2025-242'; -- Rafiu kehinde (SS2 Actuarial)
update students set active = false where id = 'TCH-2025-243'; -- Rafiu taiwo (SS2 Actuarial)
update students set active = false where id = 'TCH-2025-244'; -- Kolawole rereoluwa (SS2 Actuarial)
update students set active = false where id = 'TCH-2025-245'; -- James goodluck (SS2 Actuarial)
update students set active = false where id = 'TCH-2025-277'; -- Babalola Rodiat (SS3 Science)
update students set active = false where id = 'TCH-2025-278'; -- Bakare Aliyat (SS3 Science)
update students set active = false where id = 'TCH-2025-283'; -- Igbenedion Folabomi (SS3 Science)
update students set active = false where id = 'TCH-2025-287'; -- Mudashiru Usman (SS3 Science)
update students set active = false where id = 'TCH-2025-288'; -- Nelson Victor (SS3 Science)
update students set active = false where id = 'TCH-2025-293'; -- Olushesi Basit (SS3 Science)
update students set active = false where id = 'TCH-2025-297'; -- Quadri Oluwadarasimi (SS3 Science)
update students set active = false where id = 'TCH-2025-303'; -- Abdulrazak Abdulrahman (SS3 Actuarial)
update students set active = false where id = 'TCH-2025-304'; -- Abdusalam Timileyin (SS3 Actuarial)
update students set active = false where id = 'TCH-2025-313'; -- Ebere Larry (SS3 Actuarial)
update students set active = false where id = 'TCH-2025-317'; -- Ipadeola Idris (SS3 Actuarial)
update students set active = false where id = 'TCH-2025-318'; -- Ipadeola Quadri (SS3 Actuarial)
update students set active = false where id = 'TCH-2025-324'; -- Ochege Sunday (SS3 Actuarial)
update students set active = false where id = 'TCH-2025-326'; -- Oladeji Ala-meen (SS3 Actuarial)
update students set active = false where id = 'TCH-2026-088'; -- Odekoya Sulaimon (JSS1A)

commit;
