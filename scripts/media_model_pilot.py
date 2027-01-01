"""Run the VAYRAI media benchmark offline with zero provider expenditure."""

import argparse
import json
from pathlib import Path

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


def plan():
    return {
        "mode": "offline",
        "provider_budget_usd": 0,
        "local_baseline": {
            "renderer": "VAYRAI Creative Factory",
            "execution": "local",
        },
        "hosted_models": {
            name: {
                "endpoint": endpoint,
                "input": payload,
                "status": "unavailable_with_zero_provider_budget",
            }
            for name, (endpoint, payload) in MODELS.items()
        },
        "review_criteria": ["subject fidelity", "legibility", "motion quality", "render time"],
    }


def render_baseline(destination):
    from time import monotonic

    from app import creative_factory

    brief = creative_factory.plan(
        "Fictional Skincare",
        "Amber Jar Study",
        "Reviewers evaluating vertical skincare creatives",
    )
    brief["scenes"] = [
        ("Amber Jar Study", "A skincare creative concept."),
        ("Product Detail", "Check framing, typography and readability."),
        ("Creative Review", "Evaluate motion and pacing."),
    ]
    # Open before rendering so we never overwrite someone else's review pack.
    with destination.open("xb") as output:
        try:
            start = monotonic()
            archive, manifest = creative_factory.render(brief)
            output.write(archive)
        except Exception:
            destination.unlink(missing_ok=True)
            raise
    return {
        "mode": "offline",
        "provider_budget_usd": 0,
        "output": str(destination),
        "render_seconds": round(monotonic() - start, 2),
        "video_seconds": manifest["duration_seconds"],
        "assets": list(manifest["assets"]),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan")
    render = commands.add_parser("render")
    render.add_argument("output", type=Path, help="New ZIP file for the local review pack.")
    args = parser.parse_args(argv)
    try:
        result = plan() if args.command == "plan" else render_baseline(args.output)
    except FileExistsError:
        parser.error("The review pack already exists. Choose a new output filename.")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
