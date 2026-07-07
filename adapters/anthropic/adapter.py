"""Adapter Claude Agent SDK — natywne prymitywy: @tool+MCP, AgentDefinition, Agent Skills.

- tool:      @tool + create_sdk_mcp_server (in-process MCP). Nazwa: mcp__weather__get_weather.
- subagent:  natywny AgentDefinition w ClaudeAgentOptions.agents; delegacja narzędziem Task.
- skill:     NATYWNY — plik .claude/skills/trip-report/SKILL.md, ładowany przez
             setting_sources=["project"]. Treść wchodzi do kontekstu, gdy model użyje skilla.
- monitoring: NATYWNY strumień SDKMessage (AssistantMessage → ToolUseBlock, ResultMessage).

Uwaga (UNVERIFIED): dokładny sygnał "skill załadowany" w strumieniu — wykrywamy użycie
narzędzia Skill; jeśli SDK go nie emituje, asercja C to pokaże (i to jest wynik porównania).
"""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import asdict
from pathlib import Path

from claude_agent_sdk import (
    AgentDefinition,
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    ToolUseBlock,
    create_sdk_mcp_server,
    query,
    tool,
)

from case import scenario
from runner.harness import emit
from runner.trace import Event, NormalizedTrace

FRAMEWORK = "claude-agent-sdk"
PROJECT_DIR = Path(__file__).parent / "project"


@tool("get_weather", scenario.GET_WEATHER_DESCRIPTION, {"city": str})
async def get_weather(args: dict) -> dict:
    data = scenario.get_weather(args["city"])
    return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}


def _options() -> ClaudeAgentOptions:
    weather_server = create_sdk_mcp_server(name="weather", version="1.0.0", tools=[get_weather])
    return ClaudeAgentOptions(
        model=os.environ["MODEL_ID"],
        system_prompt=scenario.MAIN_AGENT_ROLE,
        cwd=str(PROJECT_DIR),
        setting_sources=["project"],
        mcp_servers={"weather": weather_server},
        allowed_tools=["mcp__weather__get_weather", "Task", "Agent", "Skill", "Read"],
        agents={
            scenario.PACKING_ADVISOR_NAME: AgentDefinition(
                description=scenario.PACKING_ADVISOR_DESCRIPTION,
                prompt=scenario.PACKING_ADVISOR_INSTRUCTION,
            )
        },
    )


def _classify(block: ToolUseBlock, events: list[Event]) -> None:
    name = block.name
    payload = json.dumps(block.input, ensure_ascii=False)
    if name.endswith(scenario.GET_WEATHER_NAME):
        events.append(Event("tool", scenario.GET_WEATHER_NAME, args=dict(block.input)))
    elif name in ("Task", "Agent") and scenario.PACKING_ADVISOR_NAME in payload:
        events.append(Event("subagent", scenario.PACKING_ADVISOR_NAME))
    elif name == "Skill" or scenario.SKILL_NAME in payload:
        events.append(Event("skill", scenario.SKILL_NAME, content=scenario.SKILL_CONTENT))


async def _run() -> tuple[NormalizedTrace, list[dict]]:
    prompt = scenario.TASK_PROMPT
    events: list[Event] = []
    native: list[dict] = []
    final = ""
    async for message in query(prompt=prompt, options=_options()):
        native.append(asdict(message))  # surowy natywny SDKMessage, bez przerabiania
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, ToolUseBlock):
                    _classify(block, events)
        elif isinstance(message, ResultMessage):
            final = message.result
    events.append(Event("final", "trip-planner", content=final))
    return NormalizedTrace(framework=FRAMEWORK, events=events), native


def _write_skill() -> None:
    # Skill generowany z jednego źródła (case/assets) do ścieżki, której szuka SDK.
    path = PROJECT_DIR / ".claude" / "skills" / scenario.SKILL_NAME / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(scenario.skill_md(), encoding="utf-8")


def main() -> None:
    _write_skill()
    trace, native = asyncio.run(_run())
    emit(trace, native=native)


if __name__ == "__main__":
    main()
