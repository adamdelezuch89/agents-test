"""Adapter LangGraph — natywne prymitywy: create_agent, @tool, create_supervisor.

- tool:      @tool na get_weather.
- subagent:  langgraph-supervisor — supervisor auto-generuje handoff tool
             `transfer_to_packing-advisor`; delegacja do subgrafu i powrót.
- skill:     BRAK natywnego prymitywu runtime → emulacja toolem load_skill
             zwracającym treść (ląduje jako ToolMessage w kontekście). Oznaczone emulated.
- monitoring: offline — czytamy result["messages"] (natywne wiadomości), bez LangSmith.

Uwaga (UNVERIFIED): w LangChain v1.0 agentem jest langchain.agents.create_agent
(dawne langgraph.prebuilt.create_react_agent zdeprecjonowane).
"""

from __future__ import annotations

import json
import os

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import messages_to_dict
from langgraph_supervisor import create_supervisor

from adapters.langchain_trace import ordered_tool_calls
from case import scenario
from runner.harness import emit
from runner.trace import Event, NormalizedTrace

FRAMEWORK = "langgraph"
SKILL_TOOL = "load_skill"


@tool
def get_weather(city: str) -> str:
    """Zwraca aktualną pogodę dla podanego miasta."""
    return json.dumps(scenario.get_weather(city), ensure_ascii=False)


@tool
def load_skill(name: str) -> str:
    """Ładuje obowiązujący format raportu podróżnego (skill trip-report). Użyj przed pisaniem raportu."""
    if name != scenario.SKILL_NAME:
        raise ValueError(f"Nieznany skill: {name}")
    return scenario.SKILL_CONTENT


def _build_app():
    model = ChatAnthropic(model=os.environ["MODEL_ID"])
    packing_advisor = create_agent(model=model, tools=[], name=scenario.PACKING_ADVISOR_NAME,
                                   system_prompt=scenario.PACKING_ADVISOR_INSTRUCTION)
    supervisor = create_supervisor(
        [packing_advisor],
        model=model,
        tools=[get_weather, load_skill],
        prompt=scenario.MAIN_AGENT_ROLE,
    )
    return supervisor.compile()


def _build_trace(messages: list) -> NormalizedTrace:
    calls, final = ordered_tool_calls(messages)
    events: list[Event] = []
    for name, args, result in calls:
        if name == scenario.GET_WEATHER_NAME:
            events.append(Event("tool", name, args=args))
        elif name.startswith("transfer_to_") and scenario.PACKING_ADVISOR_NAME in name:
            events.append(Event("subagent", scenario.PACKING_ADVISOR_NAME))
        elif name == SKILL_TOOL:
            events.append(Event("skill", scenario.SKILL_NAME, content=result or scenario.SKILL_CONTENT, emulated=True))
    events.append(Event("final", "trip-planner", content=final))
    return NormalizedTrace(framework=FRAMEWORK, events=events)


def main() -> None:
    app = _build_app()
    result = app.invoke({"messages": [{"role": "user", "content": scenario.TASK_PROMPT}]})
    messages = result["messages"]
    emit(_build_trace(messages), native=messages_to_dict(messages))


if __name__ == "__main__":
    main()
