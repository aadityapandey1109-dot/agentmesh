# Security review

- Authentication: bearer token is required on API routes; comparison uses `hmac.compare_digest`. Startup refuses a missing coordinator token.
- Network exposure: coordinator and preview paths are intended for loopback/local use. Review deployment topology before exposing either service beyond the machine.
- Worker execution: subprocess arguments are passed as argument arrays, with provider-specific command construction. Workers are instructed to operate inside isolated worktrees; external CLI processes still run with the local user's OS permissions.
- Repository isolation: task worktrees and checkpoint integration are managed through Git commands. Preview commands run in the selected project root and should only be used with trusted repositories.
- Sensitive content: checkpoint artifact checks use heuristic secret detection and sensitive filename patterns. False negatives remain possible.
- Delivery: commit/push endpoints enforce a `confirmed` request field. The task did not invoke them. No GitHub credentials or external publishing action was used.
- Data: SQLite contains task text, events, and checkpoint metadata locally. Database upgrades create a backup beside the DB.

Review outcome: no newly identified critical issue in the scoped code review. Medium risks above require operator controls. No dependency vulnerability scan or adversarial penetration test was run.
