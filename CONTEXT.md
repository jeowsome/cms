## Current Task
Music team follow-ups after real sign-ups (2026-12-28): data fixes, nickname/username, male-only Worship Lead, January 2027 lineup import, placeholder reconciliation, tab badges; White Gift drafts shown.

## Key Decisions
- Church Member `nickname` is the team display name; `gender` (from sign-ups) gates Worship Lead (male only)
- Approving a sign-up can grant Worship Leader and merge an MT- placeholder, both only by the leader's explicit choice
- Tab badges = unread Music Team Alerts per page route + new sign-ups since the leader's last visit; opening the page clears them

## Next Steps
- Restart web + workers (`sudo supervisorctl restart frappe-bench-web: frappe-bench-workers:`): new Python is not live until then
- Review January-2027 draft (placeholders MT-0001…0009), then Publish; don't use "Fill remaining slots" for January ("–" spots would be filled)
- Submit White Gift WG-2026-01 when checked (kept Draft on purpose); make GitHub repo private

## Server Notes
- Daily full backup 02:30 Manila → ~/backups/jbc-pasig.com (30 days); restore: ~/frappe-bench/restore_site_db.sh
- Data-fix/import scripts with names stay in the session scratchpad, never in git (public repo)
