"""Wspólne wyjście adaptera: wypisz natywny trace + golden, zapisz artefakt i log.

Adapter buduje `NormalizedTrace` z natywnego trace'a i woła `emit(trace)`.
To NIE jest monitoring — to odczyt wyniku po przebiegu i zapis do porównania.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from case.golden import CheckResult, check, passed
from runner.trace import Event, NormalizedTrace

ARTIFACTS = Path(os.environ.get("ARTIFACTS_DIR", "/app/artifacts"))
LOGS = Path(os.environ.get("LOGS_DIR", "/app/logs"))


def _fmt_event(e: Event) -> str:
    if e.kind == "tool":
        args = ", ".join(f"{k}={v}" for k, v in (e.args or {}).items())
        return f"tool      {e.name}({args})"
    if e.kind == "subagent":
        return f"subagent  {e.name}{' [emulated]' if e.emulated else ''}"
    if e.kind == "skill":
        state = "treść w kontekście" if e.content else "tylko nazwa"
        return f"skill     {e.name} [{state}]{' [emulated]' if e.emulated else ''}"
    oneline = " ".join((e.content or "").split())
    return f"final     \"{oneline[:200]}{'…' if len(oneline) > 200 else ''}\""


def _report(trace: NormalizedTrace, results: list[CheckResult], ok: bool) -> str:
    lines = [f"--- trace natywny: {trace.framework} (co poszło do agenta) ---"]
    lines += [f"  {_fmt_event(e)}" for e in trace.events]
    lines += ["", f"=== {trace.framework} — golden ==="]
    lines += [f"  [{'PASS' if r.ok else 'FAIL'}] {r.id}: {r.detail}" for r in results]
    lines.append(f"  => {'OK' if ok else 'NIE PRZESZŁO'}")
    return "\n".join(lines)


def _write_native(framework: str, native: object) -> None:
    # Surowy natywny monitoring niesie prompty modelu = dane wrażliwe (reguła logging #5) — bramka env.
    if os.environ.get("CAPTURE_NATIVE", "true").lower() != "true":
        return
    (LOGS / f"{framework}.native.json").write_text(
        json.dumps(native, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )


def emit(trace: NormalizedTrace, native: object | None = None) -> bool:
    results = check(trace)
    ok = passed(results)
    report = _report(trace, results, ok)
    print("\n" + report)

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS / f"{trace.framework}.json").write_text(
        json.dumps(
            {"trace": trace.to_dict(), "results": [r.__dict__ for r in results], "passed": ok},
            ensure_ascii=False,
            indent=2,
        )
    )

    LOGS.mkdir(parents=True, exist_ok=True)
    (LOGS / f"{trace.framework}.log").write_text(report + "\n", encoding="utf-8")
    if native is not None:
        _write_native(trace.framework, native)
    return ok
