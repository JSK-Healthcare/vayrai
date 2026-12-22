"""Operator-only synthetic benchmark for three hosted creative models.

Run from the repository root. Start with `python -m scripts.media_model_pilot plan`.
The plan is offline. A live submission requires VAYRAI_MEDIA_PILOT_ENABLED=true,
a fal key in FAL_KEY, and a persistent, private VAYRAI_MEDIA_PILOT_LEDGER path.
Use a dedicated fal project with an approved provider-side spend block. The
local USD 2 ceiling covers estimates, which do not lock the provider's price.

Each model can be reserved once in that ledger. If submission is ambiguous,
reconcile in the fal dashboard. Keep the original ledger across executions.
Retrieve a receipt with `status MODEL REQUEST_ID`. Results are draft-only.
"""

import argparse
from contextlib import closing
from decimal import Decimal, InvalidOperation, ROUND_CEILING
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

import httpx


QUEUE_URL = "https://queue.fal.run"
ESTIMATE_URL = "https://api.fal.ai/v1/models/pricing/estimate"
BUDGET_CENTS = 200
SUBJECT = (
    "A fictional unlabelled amber skincare jar on a light stone pedestal, "
    "soft morning light, premium product photography, no people, text, or logos."
)
MOTION = SUBJECT + " Slow camera push in, stable jar geometry and a single shot."
MODELS = {
    "nano-banana-pro": (
        "fal-ai/nano-banana-pro",
        {"prompt": SUBJECT, "aspect_ratio": "9:16", "resolution": "1K", "num_images": 1},
    ),
    "kling-4": (
        "kling/v4/text-to-video",
        {"prompt": MOTION, "aspect_ratio": "9:16", "resolution": "720p", "duration": 4},
    ),
    "seedance-2.5-flash": (
        "bytedance/seedance-2.5/flash/text-to-video",
        {
            "prompt": MOTION,
            "aspect_ratio": "9:16",
            "resolution": "480p",
            "duration": "4",
            "generate_audio": False,
        },
    ),
}


class PilotError(ValueError):
    pass


def estimated_cents(estimate, endpoint):
    items = estimate.get("items")
    if (
        estimate.get("currency") != "USD"
        or estimate.get("status") != "complete"
        or not isinstance(items, list)
        or len(items) != 1
        or not isinstance(items[0], dict)
        or items[0].get("endpoint_id") != endpoint
        or items[0].get("status") != "complete"
        or items[0].get("error")
        or items[0].get("warnings")
    ):
        raise PilotError("The provider did not return a complete USD estimate.")
    try:
        cost = Decimal(estimate.get("cost_total", ""))
    except (InvalidOperation, TypeError, ValueError):
        raise PilotError("The provider returned an invalid cost estimate.") from None
    if not cost.is_finite() or not 0 < cost <= Decimal(BUDGET_CENTS) / 100:
        raise PilotError("The estimate is invalid or exceeds the pilot budget.")
    return int((cost * 100).to_integral_value(rounding=ROUND_CEILING))


def reserve(ledger, model, cents):
    with closing(sqlite3.connect(ledger)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS pilot_attempts ("
            "model TEXT PRIMARY KEY, estimated_cents INTEGER NOT NULL, request_id TEXT)"
        )
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM pilot_attempts WHERE model = ?", (model,)).fetchone():
            raise PilotError("This model already has a submission reservation.")
        reserved = db.execute(
            "SELECT COALESCE(SUM(estimated_cents), 0) FROM pilot_attempts"
        ).fetchone()[0]
        if reserved + cents > BUDGET_CENTS:
            raise PilotError("The estimate exceeds the remaining pilot budget.")
        db.execute("INSERT INTO pilot_attempts VALUES (?, ?, NULL)", (model, cents))


def response_object(response):
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict):
        raise PilotError("Unexpected provider response.")
    return result


def valid_request_id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9-]{1,100}", value) is not None


def submit(client, ledger, model):
    endpoint, payload = MODELS[model]
    quote = response_object(
        client.post(ESTIMATE_URL, json={"items": [{"endpoint_id": endpoint, "input": payload}]})
    )
    cents = estimated_cents(quote, endpoint)
    reserve(ledger, model, cents)
    try:
        receipt = response_object(client.post(f"{QUEUE_URL}/{endpoint}", json=payload))
        request_id = receipt.get("request_id")
        if not valid_request_id(request_id):
            raise PilotError("Missing request ID.")
    except (ValueError, httpx.HTTPError):
        raise PilotError(
            "The submission could not be confirmed. Check the fal dashboard before any retry."
        ) from None
    try:
        with closing(sqlite3.connect(ledger)) as db, db:
            db.execute(
                "UPDATE pilot_attempts SET request_id = ? WHERE model = ?", (request_id, model)
            )
    except sqlite3.Error:
        raise PilotError(f"Provider accepted request {request_id}. Receipt storage failed.") from None
    return {"model": model, "request_id": request_id, "estimated_cents": cents}


def status(client, model, request_id):
    if not valid_request_id(request_id):
        raise PilotError("Invalid request ID.")
    endpoint, _ = MODELS[model]
    app = "/".join(endpoint.split("/")[:2])
    request_url = f"{QUEUE_URL}/{app}/requests/{request_id}"
    data = response_object(client.get(f"{request_url}/status"))
    if data.get("request_id") != request_id:
        raise PilotError("The provider returned a different request ID.")
    state = data.get("status")
    if state not in ("IN_QUEUE", "IN_PROGRESS", "COMPLETED"):
        raise PilotError("Unrecognised provider status.")
    result = {"model": model, "request_id": request_id, "status": state}
    if state != "COMPLETED":
        return result
    if data.get("error") or data.get("error_type"):
        return {**result, "status": "FAILED"}
    media = response_object(client.get(request_url))
    if model == "nano-banana-pro":
        images = media.get("images")
        asset = images[0] if isinstance(images, list) and len(images) == 1 else None
    else:
        asset = media.get("video")
    url = asset.get("url") if isinstance(asset, dict) else None
    if not isinstance(url, str) or not url.startswith("https://"):
        raise PilotError("The provider returned no HTTPS media link.")
    return {**result, "review_url": url}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan")
    commands.add_parser("submit").add_argument("model", choices=MODELS)
    check = commands.add_parser("status")
    check.add_argument("model", choices=MODELS)
    check.add_argument("request_id")
    args = parser.parse_args(argv)
    if args.command == "plan":
        print(json.dumps({
            "mode": "offline_plan",
            "estimated_budget_cents": BUDGET_CENTS,
            "models": {name: {"endpoint": endpoint, "input": payload}
                       for name, (endpoint, payload) in MODELS.items()},
        }, indent=2))
        return 0

    key = os.getenv("FAL_KEY", "")
    if not key or not re.fullmatch(r"[!-~]+", key):
        parser.error("Set FAL_KEY through the operator secret store.")
    ledger_setting = os.getenv("VAYRAI_MEDIA_PILOT_LEDGER")
    if args.command == "submit" and (
        os.getenv("VAYRAI_MEDIA_PILOT_ENABLED") != "true" or not ledger_setting
    ):
        parser.error("Live submission requires the enable flag and a persistent private ledger.")
    try:
        with httpx.Client(
            headers={"Authorization": f"Key {key}"},
            timeout=20,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            if args.command == "submit":
                result = submit(client, Path(ledger_setting), args.model)
            else:
                result = status(client, args.model, args.request_id)
    except PilotError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except (httpx.HTTPError, sqlite3.Error, ValueError) as exc:
        print(f"Pilot operation failed ({type(exc).__name__}).", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
