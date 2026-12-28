## Current Task
Music team polish (2026-12-28): per-person lineup emails, My schedule laptop layout and card redesign, per-service Manage Sunday, save-then-notify for songs/practice.

## Key Decisions
- Site scheduler is OFF: app mail sends with `now=True` (lineup emails via a background job, 15 s apart), never `delayed=True`
- Outgoing mail goes through ZeptoMail (account "JBC - Pasig", smtp.zeptomail.com) since Zoho Mail blocked a burst
- A worship leader manages lineup and attendance only for the service they lead; songs/practice are shared per Sunday
- Songs and practice edits stay local until Save; the leader then picks "Save only" or "Save & notify"

## Next Steps
- ZeptoMail customer verification pending; decide whether to enable the scheduler (would flush an old May 2026 email)
- Optional: a "Resend lineup emails" button for leaders (`resend_lineup_emails` exists server-side)
- Submit White Gift WG-2026-01 when checked (kept Draft on purpose); make GitHub repo private

## Server Notes
- Daily full backup 02:30 Manila → ~/backups/jbc-pasig.com (30 days); restore: ~/frappe-bench/restore_site_db.sh
- Data-fix/import scripts with names stay in the session scratchpad, never in git (public repo)
