"""Ask Claude for new drafts. Optional: the demo uses the saved ones.

Runs outside Maya, on a recent Python 3 with `pip install anthropic`:

    ant auth login   # or set ANTHROPIC_API_KEY
    python -m ai_assist.live bug_T02_rotated

ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
"""
import json
import pathlib
import sys

import anthropic

from ai_assist import guard

FOLDER = pathlib.Path(__file__).parent
MODEL = "claude-opus-5-6"


def ask(request):
    response = anthropic.Anthropic().beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": request["schema"]},
        },
        system=request["prompt"],
        messages=[{"role": "user", "content": json.dumps(request["evidence"])}],
    )
    if response.stop_reason != "end_turn":
        raise SystemExit(f"No usable answer: {response.stop_reason}")
    text = next(b.text for b in response.content if b.type == "text")
    return json.loads(text), response.model


def main():
    name = pathlib.Path(sys.argv[1]).stem
    request = json.loads((FOLDER / "requests" / f"{name}.json").read_text("utf-8"))
    output, model = ask(request)
    draft = {"request_sha256": request["sha256"],
             "written_by": f"{model} through the Claude API",
             "output": output}
    errors = guard.draft_errors(draft, request)
    if errors:
        raise SystemExit("Refused by the rules:\n  " + "\n  ".join(errors))
    (FOLDER / "drafts" / f"{name}.json").write_text(
        json.dumps(draft, indent=2, sort_keys=True), "utf-8")
    print(f"Saved draft {name}. It needs human review.")


if __name__ == "__main__":
    main()
