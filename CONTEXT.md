## Current Task
Music team scheduling rebuild (GraceBeat design) on branch `feat/music-scheduling` — built, live, pushed 2026-12-17.

## Key Decisions
- Engine in `api/music_schedule.py`: auto-assign by rest/streak/load/preference, decline auto-fill, slots = role + number (Back Up Singer ×2); Devotion/Laptop are extra duties for people already in the lineup
- Access: Admin + Music Team Leader do everything; the Sunday's Worship Lead manages that date (songs, practice, both lineups, attendance); Admin grants leader roles in Team & KPIs and can "View as" any account (no notification)
- No-login members are `MT-####` Church Members, linked later by invite, sign-up match or merge

## Next Steps
- Restart web + workers if not done (`sudo supervisorctl restart frappe-bench-web: frappe-bench-workers:`); merge `feat/music-scheduling` into main when happy
- Members sign up at https://jbc-pasig.com/music_register → approve in Sign-ups → grant Worship Leader / Music Team Leader → Rotation "Fill remaining slots" → Publish
- Make GitHub repo private (old commits still hold member/tithe exports)

## Server Notes
- Daily full backup 02:30 Manila → ~/backups/jbc-pasig.com (30 days); restore: ~/frappe-bench/restore_site_db.sh
- No test site without root; live tests run in a rolled-back transaction with commits blocked; UI checks via headless shell + mocked API in the scratchpad
