"""Kanoniczny przypadek testowy "Doradca podróży" — jedno źródło prawdy.

Treść (prompt zadania, instrukcja subagenta, skill) żyje w plikach pod `assets/`;
tu ją tylko ładujemy. Adapter każdego frameworka wpina te stałe w *natywne* prymitywy
(tool, subagent, skill). Sam przypadek nie zna żadnego frameworka. Opis → docs/design.md.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

_ASSETS = Path(__file__).parent / "assets"

CITY = "Wrocław"

TASK_PROMPT = (_ASSETS / "task_prompt.md").read_text(encoding="utf-8").strip().format(city=CITY)

# Rola agenta głównego — bez skryptu krok-po-kroku. Model sam decyduje, kiedy sięgnąć
# po narzędzie/subagenta/skill na podstawie ich opisów.
MAIN_AGENT_ROLE = (_ASSETS / "main_role.md").read_text(encoding="utf-8").strip()


# --- Tool: deterministyczny stub (brak sieci, brak losowości) ---

GET_WEATHER_NAME = "get_weather"
GET_WEATHER_DESCRIPTION = "Zwraca aktualną pogodę dla podanego miasta."
GET_WEATHER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"city": {"type": "string", "description": "Nazwa miasta"}},
    "required": ["city"],
}


def get_weather(city: str) -> dict[str, Any]:
    # Stub — stała odpowiedź, żeby trace był porównywalny między frameworkami.
    return {"city": city, "temp_c": 3, "condition": "snow"}


# --- Subagent: doradca pakowania ---

PACKING_ADVISOR_NAME = "packing-advisor"
PACKING_ADVISOR_INSTRUCTION = (_ASSETS / "packing_advisor.md").read_text(encoding="utf-8").strip()
PACKING_ADVISOR_DESCRIPTION = "Na podstawie odczytu pogody układa listę rzeczy do spakowania."


# --- Skill: konwencja formatu raportu (ładowana do kontekstu na żądanie) ---

SKILL_NAME = "trip-report"
SKILL_DESCRIPTION = "Format finalnego raportu podróżnego. Użyj, gdy piszesz raport z podróży."

# Marker musi pojawić się w kontekście modelu, jeśli skill wszedł jako TREŚĆ
# (a nie sama nazwa) — golden asercja C to sprawdza.
SKILL_CONTENT_MARKER = "dokładnie trzy sekcje"

SKILL_CONTENT = (_ASSETS / "skills" / f"{SKILL_NAME}.md").read_text(encoding="utf-8").strip() + "\n"


def skill_md() -> str:
    """Pełny SKILL.md (frontmatter + treść) dla frameworków ładujących skill z pliku."""
    return f"---\nname: {SKILL_NAME}\ndescription: {SKILL_DESCRIPTION}\n---\n{SKILL_CONTENT}"
