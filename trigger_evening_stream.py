"""Exact-time daily 6:25 PM IST launcher for CyberMoksha evening stream (backup to GitHub cron)."""
import json
import subprocess
import urllib.request
from datetime import datetime, timezone

REPO = "madpunks007/cybermoksha-stream-engine"


def get_gh_token():
    p = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        text=True,
        capture_output=True,
        check=True,
    )
    for line in p.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("No GitHub credential found in git credential manager.")


def main():
    token = get_gh_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "CyberMoksha-Daily-Launcher",
    }
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/stream.yml/runs?per_page=5",
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        runs = json.loads(r.read().decode()).get("workflow_runs", [])

    now = datetime.now(timezone.utc)
    cutoff = now.replace(hour=12, minute=0, second=0, microsecond=0)
    for run in runs:
        created = datetime.fromisoformat(run["created_at"].replace("Z", "+00:00"))
        if run["status"] in ("in_progress", "queued", "pending", "waiting") or (
            created >= cutoff and run.get("conclusion") in ("success", "cancelled")
        ):
            print(f"[*] Stream already active or ran today ({run['id']} / {run['created_at']}). Skipping.")
            return

    dreq = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/stream.yml/dispatches",
        data=json.dumps(
            {
                "ref": "main",
                "inputs": {"stream_mode": "v4_dual", "auto_reconnect": "true", "rotate_now": "false"},
            }
        ).encode(),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(dreq, timeout=20) as dr:
        print(f"[+] Triggered daily evening stream via workflow_dispatch (HTTP {dr.status}).")


if __name__ == "__main__":
    main()
