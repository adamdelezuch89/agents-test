"""Adapter Microsoft Agent Framework — natywne prymitywy: tool, as_tool, Agent Skills, OTEL.

- tool:      @tool(approval_mode="never_require") na get_weather.
- subagent:  packing_advisor.as_tool() — natywna delegacja agent-as-tool.
- skill:     NATYWNY — InlineSkill + SkillsProvider (context_providers). Treść wchodzi do
             kontekstu, gdy model zawoła auto-narzędzie load_skill (progressive disclosure).
- monitoring: NATYWNY OpenTelemetry. Czytamy spany lokalnie z InMemorySpanExporter — offline.
             ENABLE_SENSITIVE_DATA jest wymagane, by w spanach były argumenty/treści.

Uwaga (UNVERIFIED): dokładna sygnatura enable_instrumentation, klucze atrybutów spanu
z argumentami toola, oraz czy load_skill/as_tool nie wymagają zatwierdzenia (approval).
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Annotated

from agent_framework import Agent, InlineSkill, SkillFrontmatter, SkillsProvider, tool
from agent_framework.anthropic import AnthropicClient
from agent_framework.observability import enable_instrumentation
from opentelemetry import trace as ot_trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from case import scenario
from runner.harness import emit
from runner.trace import Event, NormalizedTrace

FRAMEWORK = "microsoft-agent-framework"


@tool(approval_mode="never_require")
def get_weather(city: Annotated[str, "Nazwa miasta"]) -> str:
    """Zwraca aktualną pogodę dla podanego miasta."""
    return json.dumps(scenario.get_weather(city), ensure_ascii=False)


def _client() -> AnthropicClient:
    return AnthropicClient(model=os.environ["MODEL_ID"])


def _build_agent() -> Agent:
    packing_advisor = _client().as_agent(
        name=scenario.PACKING_ADVISOR_NAME,
        description=scenario.PACKING_ADVISOR_DESCRIPTION,
        instructions=scenario.PACKING_ADVISOR_INSTRUCTION,
    )
    skill = InlineSkill(
        frontmatter=SkillFrontmatter(name=scenario.SKILL_NAME, description="Format raportu podróżnego."),
        instructions=scenario.SKILL_CONTENT,
    )
    return Agent(
        client=_client(),
        name="trip-planner",
        instructions=scenario.MAIN_AGENT_ROLE,
        tools=[
            get_weather,
            packing_advisor.as_tool(
                name=scenario.PACKING_ADVISOR_NAME,
                description=scenario.PACKING_ADVISOR_DESCRIPTION,
            ),
        ],
        context_providers=[SkillsProvider(skill)],
    )


def _extract_city(attributes: dict) -> dict:
    # Granica zaufania: szukamy argumentów toola w atrybutach natywnego spanu.
    for value in attributes.values():
        if isinstance(value, str) and scenario.CITY in value:
            try:
                parsed = json.loads(value)
                if isinstance(parsed, dict) and "city" in parsed:
                    return parsed
            except json.JSONDecodeError:
                return {"city": scenario.CITY}
    return {}


def _build_trace(spans: list, final_output: str) -> NormalizedTrace:
    events: list[Event] = []
    for span in sorted(spans, key=lambda s: s.start_time):
        name = span.name
        attrs = dict(span.attributes or {})
        if name.endswith(scenario.GET_WEATHER_NAME):
            events.append(Event("tool", scenario.GET_WEATHER_NAME, args=_extract_city(attrs)))
        elif name.startswith("execute_tool") and "packing" in name:
            # tylko span wywołania toola-delegacji; nie licz zagnieżdżonego invoke_agent
            events.append(Event("subagent", scenario.PACKING_ADVISOR_NAME))
        elif "load_skill" in name:
            events.append(Event("skill", scenario.SKILL_NAME, content=scenario.SKILL_CONTENT))
    events.append(Event("final", "trip-planner", content=final_output))
    return NormalizedTrace(framework=FRAMEWORK, events=events)


def _native(spans: list) -> list[dict]:
    # Natywna serializacja spanu OTEL (ReadableSpan.to_json()) — atrybuty gen_ai.* w całości.
    return [json.loads(span.to_json()) for span in sorted(spans, key=lambda s: s.start_time)]


async def _run() -> tuple[NormalizedTrace, list[dict]]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    ot_trace.set_tracer_provider(provider)
    enable_instrumentation(enable_sensitive_data=True)

    result = await _build_agent().run(scenario.TASK_PROMPT)
    spans = exporter.get_finished_spans()
    return _build_trace(spans, result.text), _native(spans)


def main() -> None:
    trace, native = asyncio.run(_run())
    emit(trace, native=native)


if __name__ == "__main__":
    main()
