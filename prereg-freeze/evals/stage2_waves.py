# /// script
# dependencies = []
# ///
"""Generate the prospective assignment without contacting any service."""
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from random import Random

import heavy
from tasks_heldout import TASKS as HELDOUT
from tasks_thirdparty import TASKS as THIRDPARTY
from thirdparty_waves import CELLS, SEED


def manifest():
    rng = Random(SEED)
    packs = {
        "heldout": [task["id"] for task in HELDOUT],
        **{service: [task["id"] for task in THIRDPARTY if task["service"] == service]
           for service in ("github", "stripe")},
    }
    for scale in (1000, 5000):
        heavy_tasks = [task["id"] for task in heavy.tasks()]
        for app in ("nudge", "moneybag"):
            packs[f"scale-{app}-{scale}"] = [task for task in heavy_tasks if task.startswith(f"heavy-{app}-")]
    assignments = defaultdict(list)
    grouped = defaultdict(list)
    for pack, tasks in sorted(packs.items()):
        group = "scale-" + pack.rsplit("-", 1)[1] if pack.startswith("scale-") else pack
        grouped[group].extend((pack, task) for task in tasks)
    for group, tasks in sorted(grouped.items()):
        for cell, arms in CELLS.items():
            if cell == "claude-sonnet-5.5" and group == "heldout":
                continue
            order = rng.sample(tasks, len(tasks))
            for index, (pack, task) in enumerate(order):
                start = list(arms)
                if len(start) == 3:
                    rng.shuffle(start)
                elif index >= len(order) // 2:
                    start.reverse()
                for wave in range(1, 4):
                    offset = (wave - 1) % len(start)
                    assignments[wave, pack, cell].append({
                        "wave": wave, "pack": pack, "cell": cell, "task": task,
                        "arms": start[offset:] + start[:offset],
                        "binding": "assigned",
                    })

    blocks = []
    for wave in range(1, 4):
        queues = [assignments[key] for key in sorted(assignments) if key[0] == wave]
        for queue in queues:
            rng.shuffle(queue)
        while any(queues):
            rng.shuffle(queues)
            for queue in queues:
                if queue:
                    blocks.append(dict(queue.pop(), slot=len(blocks) + 1))
    return {"seed": SEED, "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "blocks": blocks}


if __name__ == "__main__":
    print(json.dumps(manifest(), indent=2))
