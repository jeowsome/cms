## Current Task
Add accepted slots to the phone calendar from My Schedule (2026-12-29, done and live), with a reminder on the card when something changed.

## Key Decisions
- Once a slot is accepted, the calendar button replaces Accept; undo is only in the pop-up message
- Android opens Google Calendar per event first; iPhone and computers use the .ics file first
- What was added is kept per login (`api/music_calendar.py`); "added" means the member tapped Add

## Next Steps
- ZeptoMail customer verification pending; decide whether to enable the scheduler (would flush an old May 2026 email)
- Submit White Gift WG-2026-01 when checked (kept Draft on purpose); make GitHub repo private
- Try the calendar button on an iPhone (untested); optional: a "Resend lineup emails" button for leaders

## Server Notes
- Site scheduler is OFF: app mail sends with `now=True` through ZeptoMail, never `delayed=True`
- Daily full backup 02:30 Manila → ~/backups/jbc-pasig.com (30 days); restore: ~/frappe-bench/restore_site_db.sh
- Data-fix/import scripts with names stay in the session scratchpad, never in git (public repo)
