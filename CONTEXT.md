## Current Task
Public calendar redesign (live) and the envelope renumbering script (pushed, NOT run), 2027-01-02.

## Key Decisions
- Public calendar opens in list view with holidays off; its controls stay in one row (phones: extras go in `MoreMenu.vue`)
- Its sticky header always keeps Home page and Back to top; planners keep their own toolbar and Holidays setting
- Envelope numbers switch the week after Jan 3, only when Jeomar says go; inactive members become OLD-<number>

## Next Steps
- Before the switch: enter all old-envelope collections, close open corrections, settle the 8 differing names, web restart, fresh backup, then `renumber_members.run` (dry run first)
- Jan 31: check that February's rotation drafted by itself (logs/rotation_draft.log), then review and publish it
- Still open: try the calendar and lights on real phones, new song's chords (Needs review), ZeptoMail verification, submit White Gift WG-2026-01, make the GitHub repo private

## Server Notes
- Site scheduler is OFF (turning it on would flush an old May 2026 email): app mail sends with `now=True` through ZeptoMail, never `delayed=True`
- Daily full backup 02:30 Manila → ~/backups/jbc-pasig.com (30 days); restore: ~/frappe-bench/restore_site_db.sh
- Data-fix/import scripts with names stay out of git (public repo)
- Daily cron, 09:00 and 09:05 Manila: activity reminders (`music_lineups.remind_activities`) and the next month's draft (`music_schedule.daily_rotation_job`)
