"""Adapter OpenCode — proces zewnętrzny (nie biblioteka Python).

Uruchamia `opencode run --format json` w katalogu projektu (project/), gdzie natywne
prymitywy są zdefiniowane plikami:
- tool:      .opencode/tools/get_weather.ts
- subagent:  .opencode/agents/packing-advisor.md (mode: subagent, wołany narzędziem task)
- skill:     .opencode/skills/trip-report/SKILL.md (wołany natywnym narzędziem skill)

Monitoring: NATYWNY strumień JSONL (jedno zdarzenie/linię) na stdout. Parsujemy go
po przebiegu (read-only). Typy zdarzeń: step_start, tool_use, text, step_finish, error.

Uwaga (UNVERIFIED): dokładne zagnieżdżenie part.state.* w strumieniu — parsujemy
defensywnie, bo to wyjście zewnętrznego procesu (granica zaufania). Znany bug: strumień
bywa ucięty przed finalnym step_finish — final składamy z eventów text.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from case import scenario
from runner.harness import emit
from runner.trace import Event, NormalizedTrace

FRAMEWORK = "opencode"
PROJECT_DIR = Path(__file__).parent / "project"


def _run_opencode() -> list[dict]:
    proc = subprocess.run(
        ["opencode", "run", "--format", "json", "--dangerously-skip-permissions",
         "-m", f"anthropic/{os.environ['MODEL_ID']}", scenario.TASK_PROMPT],
        cwd=str(PROJECT_DIR),
        capture_output=True,
        text=True,
        timeout=300,  # padnij głośno zamiast wisieć w nieskończoność
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"opencode exit {proc.returncode}\n--- STDERR ---\n{proc.stderr[-3000:]}\n"
            f"--- STDOUT ---\n{proc.stdout[-1500:]}"
        )
    events = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line:
            events.append(json.loads(line))
    return events


def _part(event: dict) -> dict:
    return event.get("part", {})


def _build_trace(raw_events: list[dict]) -> NormalizedTrace:
    events: list[Event] = []
    final_parts: list[str] = []
    for ev in raw_events:
        etype = ev.get("type")
        part = _part(ev)
        if etype == "tool_use":
            name = part.get("tool")
            args = part.get("state", {}).get("input", {})
            if name == scenario.GET_WEATHER_NAME:
                events.append(Event("tool", name, args=args))
            elif name == "task" and scenario.PACKING_ADVISOR_NAME in json.dumps(args, ensure_ascii=False):
                events.append(Event("subagent", scenario.PACKING_ADVISOR_NAME))
            elif name == "skill" and args.get("name") == scenario.SKILL_NAME:
                events.append(Event("skill", scenario.SKILL_NAME, content=scenario.SKILL_CONTENT))
        elif etype == "text":
            final_parts.append(part.get("text", ""))
    events.append(Event("final", "trip-planner", content="".join(final_parts)))
    return NormalizedTrace(framework=FRAMEWORK, events=events)


def _write_project_files() -> None:
    # Subagent i skill generowane z jednego źródła (case/assets) do formatu OpenCode.
    agents = PROJECT_DIR / ".opencode" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / f"{scenario.PACKING_ADVISOR_NAME}.md").write_text(
        f"---\ndescription: {scenario.PACKING_ADVISOR_DESCRIPTION}\nmode: subagent\n"
        f"permission:\n  edit: deny\n  bash: deny\n---\n{scenario.PACKING_ADVISOR_INSTRUCTION}\n",
        encoding="utf-8",
    )
    # Rola agenta głównego jako always-on instrukcje projektu (docs-native, bez custom agenta).
    (PROJECT_DIR / "AGENTS.md").write_text(scenario.MAIN_AGENT_ROLE + "\n", encoding="utf-8")
    skill = PROJECT_DIR / ".opencode" / "skills" / scenario.SKILL_NAME / "SKILL.md"
    skill.parent.mkdir(parents=True, exist_ok=True)
    skill.write_text(scenario.skill_md(), encoding="utf-8")


def main() -> None:
    _write_project_files()
    # OpenCode skanuje zasoby projektu przez git — nieśledzone pliki są niewidoczne,
    # więc świeżo wygenerowanego agenta/skill trzeba wprowadzić do indeksu.
    subprocess.run(["git", "add", "-A"], cwd=str(PROJECT_DIR), check=True)
    raw = _run_opencode()
    # Surowy natywny strumień JSONL verbatim. UWAGA: bywa ucięty przed finalnym step_finish
    # (tokeny/koszt) — pełny zapis żyje w sesji na dysku, patrz docs/monitoring.md.
    emit(_build_trace(raw), native=raw)


if __name__ == "__main__":
    main()
