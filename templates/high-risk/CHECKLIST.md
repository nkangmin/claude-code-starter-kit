# Checklist before anything real

Copy `CLAUDE.md`, this file and `limits.py` into the project, then fill in the `<...>` parts.

## Money and orders
- [ ] Dry run / paper output reviewed: what, how many, how much.
- [ ] Caps set in code: per order `<amount>`, total `<amount>`, rate `<n per seconds>`, max diff `<n>`.
- [ ] A retry cannot send the same order twice (idempotency key or client order id).
- [ ] Amounts are `Decimal` or integers; currency and rounding are explicit.
- [ ] There is a way to stop it, and someone knows how: `<command>`.

## Migrations
- [ ] Which database is this? (host and name checked, not assumed)
- [ ] Backup taken, and a restore from it has been tried.
- [ ] Ran on a copy or staging first; the SQL was read.
- [ ] No DROP, TRUNCATE or DELETE without WHERE unless the user asked for that data to go.
- [ ] Rollback step written down.

## Deploys and releases
- [ ] Which account, cluster and environment?
- [ ] Plan or dry run shown (`terraform plan`, `--dry-run`).
- [ ] Tests passed on the exact commit being deployed.
- [ ] Rollback command: `<command>`.
- [ ] No secrets in the package or image.
