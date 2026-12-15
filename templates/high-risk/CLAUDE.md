# High-risk project rules (money, orders, migrations, deploys)

- Default to dry run / paper / staging. Never switch to live, or type the live confirmation, for the user.
- Every action that spends money, sends an order or changes real data goes through `limits.py` (`Gate.run`). Do not call the client around it.
- Do not raise or remove a cap without the user's explicit OK.
- Money is `Decimal` or integer minor units, never `float`.
- Before a migration, deploy or live run, go through `CHECKLIST.md` and show the result.
- Do not read or print keys, `.env` files or environment dumps.
- Test: `<command>` (include one test per cap, showing it refuses).
