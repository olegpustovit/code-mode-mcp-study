# /// script
# dependencies = []
# ///
"""Capture effective Stage 2 CLI configuration without spawning a model."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import run
from stage2_receipts import MODELS
from stage2_runner import study_env
from thirdparty import STRIPE


class Captured(Exception):
    def __init__(self, configuration):
        self.configuration = configuration


def capture(configuration):
    raise Captured(configuration)


def capture_configs():
    task = {"id": "capture", "prompt": "Capture only", "tags": [], "service": "stripe",
            "snapshot": lambda _: {key: [] for key in STRIPE}}
    result = {}
    with TemporaryDirectory() as temporary:
        for pack in ("heldout", "stripe"):
            for cell, model in MODELS.items():
                client = cell.split("-", 1)[0]
                arms = ("codemode", "raw", "host") if client == "codex" else ("codemode", "direct")
                for arm in arms:
                    mount, env = study_env(pack, arm)
                    catalog = Path(run.__file__).with_name("raw-selected-model.json").read_bytes() if arm == "raw" else None
                    try:
                        run.one(task, arm, 0, model, env, Path(temporary), client=client, pack=mount,
                                raw_catalog=catalog, study=True, launch_check=capture)
                    except Captured as exc:
                        result[f"{mount}/{cell}/{arm}"] = exc.configuration
                    else:
                        raise AssertionError("launch check did not intercept spawn")
    return result


if __name__ == "__main__":
    print(json.dumps(capture_configs(), sort_keys=True, indent=2))
