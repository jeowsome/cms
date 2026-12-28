## Current Task
Music sign-up matching (2026-12-28, done and live): duplicate member records merged, envelope field cleaned, possible-match hint, matched record saved on approval.

## Key Decisions
- Sign-up envelope numbers keep only digits and a trailing "A" (`clean_envelope` / `cleanEnvelope`)
- Unmatched sign-ups suggest same-name church records; linking and merging stay the leader's explicit click
- Merging a placeholder never creates a login; people get one only when their sign-up is approved

## Next Steps
- ZeptoMail customer verification pending; decide whether to enable the scheduler (would flush an old May 2026 email)
- Submit White Gift WG-2026-01 when checked (kept Draft on purpose); make GitHub repo private
- Optional: a "Resend lineup emails" button for leaders (`resend_lineup_emails` exists server-side)

## Server Notes
- Site scheduler is OFF: app mail sends with `now=True` through ZeptoMail, never `delayed=True`
- Daily full backup 02:30 Manila → ~/backups/jbc-pasig.com (30 days); restore: ~/frappe-bench/restore_site_db.sh
- Data-fix/import scripts with names stay in the session scratchpad, never in git (public repo)
