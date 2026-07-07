"""Adapter DeepAgents — natywne prymitywy: create_deep_agent, subagents, skills.

- tool:      zwykła funkcja get_weather w tools=[...].
- subagent:  natywny SubAgent (dict name/description/system_prompt) w subagents=[...];
             agent główny deleguje wbudowanym toolem `task`.
- skill:     NATYWNY — SkillsMiddleware. Skill trip-report jako SKILL.md wstrzyknięty
             do backendu; treść wchodzi do kontekstu, gdy agent zawoła `read_file`
             na ścieżce skilla (progressive disclosure). To NIE emulacja.
- monitoring: offline — result["messages"] (DeepAgents to graf LangGraph), bez LangSmith.

Uwaga (UNVERIFIED): import create_file_data i klucz "files" w wejściu invoke — z prozy docs.
"""

from __future__ import annotations

import json
import os

from deepagents import create_deep_agent
from deepagents.backends.utils import create_file_data
from langchain_core.messages import messages_to_dict

from adapters.langchain_trace import ordered_tool_calls
from case import scenario
from runner.harness import emit
from runner.trace import Event, NormalizedTrace

FRAMEWORK = "deepagents"
SKILL_DIR = "/skills"
SKILL_PATH = f"{SKILL_DIR}/{scenario.SKILL_NAME}/SKILL.md"

SKILL_FILE = f"""---
name: {scenario.SKILL_NAME}
description: Format finalnego raportu podróżnego. Użyj przy pisaniu raportu.
---
{scenario.SKILL_CONTENT}
"""


def get_weather(city: str) -> str:
    """Zwraca aktualną pogodę dla podanego miasta."""
    return json.dumps(scenario.get_weather(city), ensure_ascii=False)


packing_advisor = {
    "name": scenario.PACKING_ADVISOR_NAME,
    "description": scenario.PACKING_ADVISOR_DESCRIPTION,
    "system_prompt": scenario.PACKING_ADVISOR_INSTRUCTION,
}


def _build_agent():
    return create_deep_agent(
        model=f"anthropic:{os.environ['MODEL_ID']}",
        tools=[get_weather],
        subagents=[packing_advisor],
        skills=[f"{SKILL_DIR}/"],
        system_prompt=scenario.MAIN_AGENT_ROLE,
    )


def _build_trace(messages: list) -> NormalizedTrace:
    calls, final = ordered_tool_calls(messages)
    events: list[Event] = []
    for name, args, result in calls:
        if name == scenario.GET_WEATHER_NAME:
            events.append(Event("tool", name, args=args))
        elif name == "task" and scenario.PACKING_ADVISOR_NAME in json.dumps(args, ensure_ascii=False):
            events.append(Event("subagent", scenario.PACKING_ADVISOR_NAME))
        elif name == "read_file" and scenario.SKILL_NAME in json.dumps(args, ensure_ascii=False):
            events.append(Event("skill", scenario.SKILL_NAME, content=result or scenario.SKILL_CONTENT))
    events.append(Event("final", "trip-planner", content=final))
    return NormalizedTrace(framework=FRAMEWORK, events=events)


def main() -> None:
    agent = _build_agent()
    result = agent.invoke(
        {
            "messages": [{"role": "user", "content": scenario.TASK_PROMPT}],
            "files": {SKILL_PATH: create_file_data(SKILL_FILE)},
        },
        config={"configurable": {"thread_id": "1"}},
    )
    messages = result["messages"]
    # Cały natywny stan grafu — wiadomości plus DeepAgents-specyficzne files/todos.
    native = {**result, "messages": messages_to_dict(messages)}
    emit(_build_trace(messages), native=native)


if __name__ == "__main__":
    main()
