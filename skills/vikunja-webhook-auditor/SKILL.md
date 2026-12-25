---
name: vikunja-webhook-auditor
description: "Install and manage a zero-cost cron job that checks Vikunja projects for missing Hermes webhooks and only notifies when work is needed."
version: 1.0.0
author: rise-my-code
license: MIT
metadata:
  hermes:
    tags: [vikunja, webhooks, cron, service-admin, monitoring]
    category: operations
---

# Vikunja Webhook Auditor

Use this skill when the Service Admin needs a lightweight, zero-API-cost way to discover new Vikunja projects that do not yet have the Hermes webhook provisioned.

## What it does

- Runs a Python script on a schedule (default every 6 hours).
- Uses the Vikunja admin API to list projects.
- Checks each project for an existing webhook whose `target_url` contains a known marker.
- Maintains a small local state file so it does not re-notify about the same missing webhook every run.
- Emits output **only** when one or more projects need wiring.
- Designed for Hermes **no-agent** cron jobs → zero model calls / zero request usage unless something is missing.

## Setup (one-time)

1. Place the script at `~/.hermes/scripts/vikunja-webhook-auditor.py` (or the profile’s HERMES_HOME/scripts/).
2. Ensure these environment variables are available to the job (via profile `.env` or gateway env):
   - `VIKUNJA_URL` — base URL of the Vikunja instance
   - `VIKUNJA_TOKEN` — admin or service-admin token with project + webhook rights
   - `WEBHOOK_MARKER` — substring that identifies “our” webhook (default `/webhooks/vikunja`)
   - Optional: `OWNER_FILTER` — comma-separated usernames to limit the audit
3. Make the script executable: `chmod +x ~/.hermes/scripts/vikunja-webhook-auditor.py`

## Create the job

On the Service Admin profile:

```bash
hermes -p service-admin cron create "0 */6 * * *" \
  --no-agent \
  --script vikunja-webhook-auditor.py \
  --deliver inbox \
  --name "vikunja-webhook-auditor"
```

Adjust the schedule (`0 */6 * * *` = every 6 hours) and delivery target as needed.  
`inbox` or `bot-chat` both work for notifying the profile itself.

## Behavior

| Script result          | What Hermes does                          |
|------------------------|-------------------------------------------|
| Exit 0 + empty stdout  | Silent run (no notification, no cost)     |
| Exit 0 + text on stdout| Delivers the text to the configured target|
| Non-zero exit          | Error alert                               |

The script is idempotent and safe to run frequently.

## Related

After a notification arrives, use the Service Admin webhook-provisioning skill/workflow to create the project-scoped webhook and (optionally) update any local state.
