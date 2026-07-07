"""Wspólny, framework-agnostyczny kontrakt trace'a.

Każdy adapter tłumaczy *natywny* trace swojego frameworka na `NormalizedTrace`
(read-only, po przebiegu — nie instrumentujemy niczego w ścieżce agenta).
Golden asserty i porównanie czytają wyłącznie ten kształt.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

EventKind = Literal["tool", "subagent", "skill", "final"]


@dataclass
class Event:
    """Jedno zdarzenie z natywnego trace'a, w kolejności wystąpienia.

    - tool:     name = nazwa toola, args = argumenty wywołania
    - subagent: name = nazwa subagenta
    - skill:    name = nazwa skilla, content = treść, która weszła do kontekstu
                (None gdy natywny monitoring pokazuje tylko fakt załadowania, nie treść)
    - final:    content = finalna odpowiedź agenta
    """

    kind: EventKind
    name: str
    args: dict[str, Any] | None = None
    content: str | None = None
    emulated: bool = False


@dataclass
class NormalizedTrace:
    framework: str
    events: list[Event] = field(default_factory=list)

    def of_kind(self, kind: EventKind) -> list[Event]:
        return [e for e in self.events if e.kind == kind]

    def first_index(self, kind: EventKind, name: str | None = None) -> int | None:
        for i, e in enumerate(self.events):
            if e.kind == kind and (name is None or e.name == name):
                return i
        return None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NormalizedTrace:
        return cls(
            framework=data["framework"],
            events=[Event(**e) for e in data["events"]],
        )
