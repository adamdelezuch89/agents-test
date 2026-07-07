"""Adapter OpenAI Agents SDK — natywne prymitywy: Agent, function_tool, as_tool, TracingProcessor.

- tool:      @function_tool na get_weather.
- subagent:  packing_advisor.as_tool() — delegacja podzadania z powrotem kontroli.
- skill:     BRAK natywnego w tym SDK → emulacja toolem load_skill zwracającym treść skilla
             (progressive disclosure, jak natywne skille innych frameworków; oznaczone emulated).
- monitoring: natywny TracingProcessor zbierający spany w pamięci. set_trace_processors
             ZASTĘPUJE domyślny eksporter do OpenAI → w pełni offline, zero HTTP.

Trace czytamy WYŁĄCZNIE z natywnych spanów SDK (read-only, po przebiegu).
"""

from __future__ import annotations

import json
import os

from agents import Agent, Runner, function_tool, set_trace_processors
from agents.tracing import TracingProcessor

from case import scenario
from runner.harness import emit
from runner.trace import Event, NormalizedTrace

FRAMEWORK = "openai-agents"
SKILL_TOOL = "load_skill"


class CollectingProcessor(TracingProcessor):
    """Natywny procesor tracingu — zbiera spany do listy zamiast wysyłać do dashboardu."""

    def __init__(self) -> None:
        self.spans: list = []

    def on_trace_start(self, trace) -> None: ...
    def on_trace_end(self, trace) -> None: ...
    def on_span_start(self, span) -> None: ...

    def on_span_end(self, span) -> None:
        self.spans.append(span)

    def shutdown(self) -> None: ...
    def force_flush(self) -> None: ...


@function_tool
def get_weather(city: str) -> str:
    """Zwraca aktualną pogodę dla podanego miasta.

    Args:
        city: Nazwa miasta.
    """
    return json.dumps(scenario.get_weather(city), ensure_ascii=False)


@function_tool
def load_skill(name: str) -> str:
    """Ładuje obowiązujący format raportu podróżnego (skill trip-report). Użyj przed pisaniem raportu.

    Args:
        name: Nazwa skilla, np. trip-report.
    """
    if name != scenario.SKILL_NAME:
        raise ValueError(f"Nieznany skill: {name}")
    return scenario.SKILL_CONTENT


def _model():
    model_id = os.environ["MODEL_ID"]
    if model_id.startswith("claude"):
        from agents.extensions.models.litellm_model import LitellmModel

        return LitellmModel(model=f"anthropic/{model_id}", api_key=os.environ["ANTHROPIC_API_KEY"])
    return model_id


def _build_main_agent() -> Agent:
    packing_advisor = Agent(
        name=scenario.PACKING_ADVISOR_NAME,
        instructions=scenario.PACKING_ADVISOR_INSTRUCTION,
        model=_model(),
    )
    return Agent(
        name="trip-planner",
        instructions=scenario.MAIN_AGENT_ROLE,
        model=_model(),
        tools=[
            get_weather,
            load_skill,
            packing_advisor.as_tool(
                tool_name=scenario.PACKING_ADVISOR_NAME,
                tool_description=scenario.PACKING_ADVISOR_DESCRIPTION,
            ),
        ],
    )


def _parse_args(raw) -> dict:
    # Granica zaufania: dane z natywnego spanu (JSON string albo dict).
    if isinstance(raw, dict):
        return raw
    if raw is None:
        return {}
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {"_raw": str(raw)}


def _build_trace(spans: list, final_output: str) -> NormalizedTrace:
    events: list[Event] = []
    for span in sorted(spans, key=lambda s: getattr(s, "started_at", "") or ""):
        data = span.span_data
        if type(data).__name__ != "FunctionSpanData":
            continue
        name = getattr(data, "name", "")
        if name == scenario.GET_WEATHER_NAME:
            events.append(Event("tool", name, args=_parse_args(getattr(data, "input", None))))
        elif name == scenario.PACKING_ADVISOR_NAME:
            events.append(Event("subagent", name))
        elif name == SKILL_TOOL:
            events.append(Event("skill", scenario.SKILL_NAME, content=scenario.SKILL_CONTENT, emulated=True))
    events.append(Event("final", "trip-planner", content=final_output))
    return NormalizedTrace(framework=FRAMEWORK, events=events)


def _native(spans: list) -> list[dict]:
    # Natywna serializacja spanu (span.export()); dla Responses API gubi treść — patrz docs/monitoring.md.
    ordered = sorted(spans, key=lambda s: getattr(s, "started_at", "") or "")
    return [e for e in (span.export() for span in ordered) if e is not None]


def main() -> None:
    collector = CollectingProcessor()
    set_trace_processors([collector])  # offline: zastępuje eksporter do OpenAI
    result = Runner.run_sync(_build_main_agent(), scenario.TASK_PROMPT)
    emit(_build_trace(collector.spans, result.final_output), native=_native(collector.spans))


if __name__ == "__main__":
    main()
