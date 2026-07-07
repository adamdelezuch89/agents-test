"""Golden asercje przypadku "Doradca podróży".

Czytają wyłącznie `NormalizedTrace` (czyli natywny trace przełożony przez adapter).
Cztery fakty porównawcze A–D + porządek A<B<D. Opis → docs/design.md.
"""

from __future__ import annotations

from dataclasses import dataclass

from case.scenario import (
    CITY,
    GET_WEATHER_NAME,
    PACKING_ADVISOR_NAME,
    SKILL_CONTENT_MARKER,
    SKILL_NAME,
)
from runner.trace import NormalizedTrace


@dataclass
class CheckResult:
    id: str
    ok: bool
    detail: str


def check(trace: NormalizedTrace) -> list[CheckResult]:
    results: list[CheckResult] = []

    # A — tool get_weather wywołany (≥1), z city == CITY. Model sam decyduje ile razy.
    weather = [e for e in trace.of_kind("tool") if e.name == GET_WEATHER_NAME]
    a_ok = len(weather) >= 1 and (weather[0].args or {}).get("city") == CITY
    results.append(
        CheckResult("A", a_ok, f"get_weather x{len(weather)}, city={_arg(weather, 'city')}")
    )

    # B — subagent packing-advisor wywołany (≥1). Delegacja wielokrotna to wybór modelu.
    subs = [e for e in trace.of_kind("subagent") if e.name == PACKING_ADVISOR_NAME]
    b_ok = len(subs) >= 1
    emulated = subs[0].emulated if subs else False
    results.append(
        CheckResult("B", b_ok, f"packing-advisor x{len(subs)}{' (emulated)' if emulated else ''}")
    )

    # C — treść skilla (nie sama nazwa) obecna w kontekście
    skills = [e for e in trace.of_kind("skill") if e.name == SKILL_NAME]
    c_ok = len(skills) == 1 and skills[0].content is not None and SKILL_CONTENT_MARKER in skills[0].content
    c_detail = (
        "brak" if not skills
        else "tylko nazwa, brak treści" if skills[0].content is None
        else "treść obecna" if c_ok
        else "treść bez markera"
    )
    results.append(CheckResult("C", c_ok, c_detail))

    # D — finalny raport ma trzy sekcje, w tym Uwaga (bo temp_c=3 < 5)
    finals = trace.of_kind("final")
    out = finals[-1].content if finals and finals[-1].content else ""
    sections = ["Pogoda", "Do spakowania", "Uwaga"]
    d_ok = all(s in out for s in sections)
    results.append(CheckResult("D", d_ok, f"sekcje obecne: {[s for s in sections if s in out]}"))

    # Porządek — A przed B przed D
    i_tool = trace.first_index("tool", GET_WEATHER_NAME)
    i_sub = trace.first_index("subagent", PACKING_ADVISOR_NAME)
    i_final = trace.first_index("final")
    order_ok = None not in (i_tool, i_sub, i_final) and i_tool < i_sub < i_final
    results.append(CheckResult("ORDER", order_ok, f"tool={i_tool} < subagent={i_sub} < final={i_final}"))

    return results


def _arg(events, key):
    return (events[0].args or {}).get(key) if events else None


def passed(results: list[CheckResult]) -> bool:
    return all(r.ok for r in results)
