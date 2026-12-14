# Inbox

Scores files that class teachers hand in from the app land here.

| Folder | Holds | Who moves a file here |
|---|---|---|
| `pending/` | Files just handed in, not yet looked at | The teacher app (`/api/inbox`) |
| `approved/` | Files the office accepted | The office, from the admin app's Inbox page |
| `done/` | Files already released to the teacher and portal apps | The release workflow |

A commit that changes only this folder does not rebuild the site (`vercel.json`, `ignoreCommand`).
A file is checked twice: by the app server when it arrives (format, checksum, scores 0 to 100),
and by `scripts/scores/ingest.py` against the roster before release.
