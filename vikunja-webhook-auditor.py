#!/usr/bin/env python3
"""
Vikunja Webhook Auditor
Silent unless one or more projects are missing the expected Hermes webhook.

Designed for Hermes no-agent cron jobs:
  - empty stdout  → silent run (no notification, no API cost)
  - non-empty stdout → delivered to the Service Admin profile
"""

import os
import sys
import json
import time
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

# ---------------------------------------------------------------------------
# Configuration (override with env vars)
# ---------------------------------------------------------------------------
VIKUNJA_URL = os.getenv("VIKUNJA_URL", "http://127.0.0.1:3456").rstrip("/")
VIKUNJA_TOKEN = os.getenv("VIKUNJA_TOKEN", "")
# Substring that must appear in the webhook target_url to count as "ours"
WEBHOOK_MARKER = os.getenv("WEBHOOK_MARKER", "/webhooks/vikunja")
# Optional: only audit projects owned by these usernames (comma-separated).
# Leave empty to audit all projects visible to the admin token.
OWNER_FILTER = [u.strip() for u in os.getenv("OWNER_FILTER", "").split(",") if u.strip()]
# State file so we don't re-notify about the same missing webhook every run
STATE_FILE = os.getenv("STATE_FILE", os.path.expanduser("~/.hermes/scripts/vikunja-auditor-state.json"))
# How long (seconds) to remember a notified project before re-notifying
RENOTIFY_AFTER = int(os.getenv("RENOTIFY_AFTER", "86400"))  # 24h

TIMEOUT = 15

# ---------------------------------------------------------------------------
def log_err(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)

def api_get(path: str):
    if not VIKUNJA_TOKEN:
        log_err("VIKUNJA_TOKEN is not set")
        return None
    url = f"{VIKUNJA_URL}{path}"
    req = Request(url, headers={"Authorization": f"Bearer {VIKUNJA_TOKEN}"})
    try:
        with urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode())
    except HTTPError as e:
        log_err(f"HTTP {e.code} on {path}")
        return None
    except URLError as e:
        log_err(f"Network error on {path}: {e}")
        return None
    except Exception as e:
        log_err(f"Unexpected error on {path}: {e}")
        return None

def load_state() -> dict:
    try:
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"notified": {}}

def save_state(state: dict) -> None:
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_FILE)

def project_has_webhook(project_id: int) -> bool:
    hooks = api_get(f"/api/v1/projects/{project_id}/webhooks")
    if not isinstance(hooks, list):
        return False
    for h in hooks:
        target = h.get("target_url") or ""
        if WEBHOOK_MARKER in target:
            return True
    return False

def should_notify(project_id: str, state: dict) -> bool:
    last = state["notified"].get(project_id)
    if not last:
        return True
    try:
        last_ts = datetime.fromisoformat(last.replace("Z", "+00:00")).timestamp()
        return (time.time() - last_ts) > RENOTIFY_AFTER
    except Exception:
        return True

def main() -> int:
    if not VIKUNJA_TOKEN:
        log_err("VIKUNJA_TOKEN required")
        return 1

    projects = api_get("/api/v1/admin/projects?per_page=100")
    if projects is None:
        return 1
    if not isinstance(projects, list):
        # Some Vikunja versions wrap the list
        projects = projects.get("data") or projects.get("projects") or []

    state = load_state()
    missing = []

    for p in projects:
        pid = str(p.get("id"))
        title = p.get("title") or p.get("name") or f"project-{pid}"
        owner = (p.get("owner") or {}).get("username") or p.get("owner_username") or ""

        if OWNER_FILTER and owner not in OWNER_FILTER:
            continue

        if project_has_webhook(int(pid)):
            # Clean up old notification record if it now has a webhook
            state["notified"].pop(pid, None)
            continue

        if should_notify(pid, state):
            missing.append({
                "id": pid,
                "title": title,
                "owner": owner or "unknown",
            })
            state["notified"][pid] = datetime.now(timezone.utc).isoformat()

    save_state(state)

    if not missing:
        # Silent success — Hermes no-agent job will not deliver anything
        return 0

    print("Vikunja projects missing Hermes webhook:")
    for m in missing:
        print(f"- id={m['id']} title={m['title']} owner={m['owner']}")
    print()
    print("Action: provision project-scoped webhooks for the above.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
