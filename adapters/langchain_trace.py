"""Wspólny odczyt natywnego trace'a LangChain/LangGraph z `result["messages"]`.

Używany przez adapter LangGraph i DeepAgents (obie biblioteki zwracają ten sam
kształt wiadomości). Czyta gotowy wynik po przebiegu — nie instrumentuje.
"""

from __future__ import annotations

from typing import Any


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [b.get("text", "") if isinstance(b, dict) else str(b) for b in content]
        return "".join(parts)
    return str(content)


def ordered_tool_calls(messages: list) -> tuple[list[tuple[str, dict, str | None]], str]:
    """Zwraca ([(nazwa_toola, argumenty, treść_wyniku), ...] w kolejności, finalny_tekst).

    Wynik toola (ToolMessage.content) dopinamy po tool_call_id — to on niesie np.
    treść skilla załadowanego przez read_file/load_skill.
    """
    results: dict[str, str] = {}
    for m in messages:
        if type(m).__name__ == "ToolMessage":
            results[getattr(m, "tool_call_id", "")] = _text(m.content)

    calls: list[tuple[str, dict, str | None]] = []
    for m in messages:
        for tc in getattr(m, "tool_calls", None) or []:
            calls.append((tc["name"], tc.get("args") or {}, results.get(tc.get("id", ""))))

    final = _text(messages[-1].content) if messages else ""
    return calls, final
