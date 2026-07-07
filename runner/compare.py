"""Porównanie obok siebie: czyta artifacts/*.json i drukuje tabelę A–D + ORDER.

Uruchamiane po przebiegu wszystkich adapterów, na hoście lub w dowolnym kontenerze.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ARTIFACTS = Path(os.environ.get("ARTIFACTS_DIR", "/app/artifacts"))
CHECK_IDS = ["A", "B", "C", "D", "ORDER"]


def main() -> None:
    artifacts = sorted(ARTIFACTS.glob("*.json"))
    if not artifacts:
        print(f"Brak artefaktów w {ARTIFACTS} — najpierw uruchom adaptery.")
        return

    header = f"{'framework':<28} " + " ".join(f"{cid:<6}" for cid in CHECK_IDS)
    print(header)
    print("-" * len(header))

    for path in artifacts:
        data = json.loads(path.read_text())
        by_id = {r["id"]: r["ok"] for r in data["results"]}
        cells = " ".join(f"{('ok' if by_id.get(cid) else 'X'):<6}" for cid in CHECK_IDS)
        print(f"{data['trace']['framework']:<28} {cells}")


if __name__ == "__main__":
    main()
