# Vikunja Webhook Auditor

Zero-cost cron job for the Service Admin profile.

The script checks Vikunja (via admin API) for projects that do not yet have the Hermes webhook and only produces output when work is needed. Designed for Hermes `no-agent` cron jobs so it consumes no model requests on silent runs.

## Files

- `vikunja-webhook-auditor.py` — the script
- `skills/vikunja-webhook-auditor/SKILL.md` — skill the Service Admin can load to install and manage the job

## Quick start

1. Copy `vikunja-webhook-auditor.py` to `~/.hermes/scripts/` (or the Service Admin profile’s scripts directory).
2. Set `VIKUNJA_URL` and `VIKUNJA_TOKEN` in the profile environment.
3. Create the job:

```bash
hermes -p service-admin cron create "0 */6 * * *" \
  --no-agent \
  --script vikunja-webhook-auditor.py \
  --deliver inbox \
  --name "vikunja-webhook-auditor"
```

Silent when everything is wired; notifies only when a project is missing its webhook.
