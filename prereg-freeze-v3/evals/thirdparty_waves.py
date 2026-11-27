"""Generate the frozen three-wave, task-block assignment without contacting services."""
import argparse
import hashlib
import json
from pathlib import Path

SEED = 20261124
CELLS = {
    "claude-opus-5.5": ("codemode", "direct"),
    "codex-gpt-6.1-sol": ("codemode", "raw", "host"),
    "claude-sonnet-5.5": ("codemode", "direct"),
}


def blocks():
    from stage2_waves import manifest as study_manifest

    for block in study_manifest()["blocks"]:
        if block["pack"] in ("github", "stripe"):
            yield {key: block[key] for key in ("wave", "cell", "task", "arms")} | {"service": block["pack"]}


def manifest():
    return {"seed": SEED, "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "blocks": [dict(block, slot=slot) for slot, block in enumerate(blocks(), 1)]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    with ap.parse_args().out.open("x") as output:
        json.dump(manifest(), output, indent=2)
        output.write("\n")
