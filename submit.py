#!/usr/bin/env python3
import hashlib
import hmac
import json
import os
import sys
from datetime import datetime, timezone
import urllib.request


def iso_utc_ms() -> str:
    # e.g. "2026-01-06T16:59:37.571Z"
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


def make_payload() -> bytes:
    name = os.environ["INPUT_NAME"]
    email = os.environ["INPUT_EMAIL"]
    resume_link = os.environ["INPUT_RESUME_LINK"]

    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repo = os.environ["GITHUB_REPOSITORY"]
    run_id = os.environ["GITHUB_RUN_ID"]

    payload = {
        "action_run_link": f"{server}/{repo}/actions/runs/{run_id}",
        "email": email,
        "name": name,
        "repository_link": f"{server}/{repo}",
        "resume_link": resume_link,
        "timestamp": iso_utc_ms(),
    }

    # Canonical JSON: sorted keys, compact separators, UTF-8
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sign(body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def main() -> int:
    secret = os.environ["B12_SIGNING_SECRET"]
    body = make_payload()
    signature = sign(body, secret)

    req = urllib.request.Request(
        "https://b12.io/apply/submission",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Signature-256": signature,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read().decode("utf-8")
            print("RAW_RESPONSE:", data)
            parsed = json.loads(data)
            if parsed.get("success") is True and "receipt" in parsed:
                print("B12_RECEIPT:", parsed["receipt"])
                return 0
            print("ERROR: unexpected response shape", file=sys.stderr)
            return 2
    except Exception as exc:
        print(f"REQUEST_FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
