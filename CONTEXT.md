## Current Task
Music team upgrades, three.js effects, activity reminders and song sorting (2027-01-01): all live.

## Key Decisions
- Songs, practice and notes belong to one service (morning or evening), never to the date alone
- Laptop and Devotion are required in every service: they follow the slot on swaps, and publishing asks first if one is open; accepting a swap counts as accepting the slot
- Every 2nd Sunday is led by the Men's Department (Rotation page; "Who leads?" on Lineups changes one Sunday): auto-assign and volunteering skip it, leaders type names in

## Next Steps
- Jan 31: check that February's rotation drafted by itself (logs/rotation_draft.log), then review and publish it
- Check the new song's chords (marked Needs review); try the lights and the calendar button on real phones
- Still open: ZeptoMail verification, submit White Gift WG-2026-01 when checked, make the GitHub repo private

## Server Notes
- Site scheduler is OFF (turning it on would flush an old May 2026 email): app mail sends with `now=True` through ZeptoMail, never `delayed=True`
- Daily full backup 02:30 Manila → ~/backups/jbc-pasig.com (30 days); restore: ~/frappe-bench/restore_site_db.sh
- Data-fix/import scripts with names stay out of git (public repo)
- Daily cron, 09:00 and 09:05 Manila: activity reminders (`music_lineups.remind_activities`) and the next month's draft (`music_schedule.daily_rotation_job`)
