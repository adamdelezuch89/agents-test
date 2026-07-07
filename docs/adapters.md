---
status: draft
last_verified:
  commit: n/a (pre-init, brak repo git)
  date: 2026-07-06
---

# Adaptery — mapowanie przypadku na natywne prymitywy każdego frameworka

Jak kanoniczny przypadek "Doradca podróży" ([`design.md`](design.md)) realizuje się w każdym z sześciu frameworków oraz **skąd czytamy natywny trace** dla asercji A–D. Zasada: natywny prymityw tam, gdzie framework go ma; emulacja tylko gdy nie ma (custom minimalny). Custom po naszej stronie to wyłącznie mapper natywnego trace'a na wspólny kształt (`runner/trace.py`), read-only.

API zweryfikowane przez research (2026); miejsca niepewne oznaczone **UNVERIFIED** w komentarzach adapterów — do potwierdzenia przy pierwszym realnym przebiegu.

## Tabela prymitywów

| Framework | Pakiet | Tool | Subagent | Skill | Źródło monitoringu (offline) |
|---|---|---|---|---|---|
| OpenAI Agents SDK | `openai-agents[litellm]` | `@function_tool` | `Agent.as_tool()` | **emulacja** (tool `load_skill`) | `TracingProcessor` (spany w pamięci) |
| LangGraph | `langchain`, `langgraph-supervisor`, `langchain-anthropic` | `@tool` | `create_supervisor` (handoff) | **emulacja** (tool `load_skill`) | `result["messages"]` |
| DeepAgents | `deepagents` | funkcja w `tools=` | natywny `SubAgent` (tool `task`) | **natywny** `SkillsMiddleware` | `result["messages"]` |
| Claude Agent SDK | `claude-agent-sdk` | `@tool` + MCP in-proc | natywny `AgentDefinition` (tool `Task`) | **natywny** (`.claude/skills`) | strumień `SDKMessage` |
| MS Agent Framework | `agent-framework[-anthropic]` | `@tool` | `Agent.as_tool()` | **natywny** `InlineSkill` | OpenTelemetry `InMemorySpanExporter` |
| OpenCode | `opencode-ai` (npm) | `.opencode/tools/*.ts` | natywny agent `mode: subagent` (tool `task`) | **natywny** `SKILL.md` (tool `skill`) | JSONL `--format json` |

Model we wszystkich: `MODEL_ID` (Claude), przez natywną integrację Anthropic każdego frameworka — jedna zmienna kontrolowana.

## Sygnał wykrycia per asercja

Adapter tłumaczy natywny trace na zdarzenia `Event`. Co konkretnie liczy się jako dowód:

| | A — tool | B — subagent | C — skill w kontekście |
|---|---|---|---|
| OpenAI | `FunctionSpanData.name == get_weather` | function span `packing-advisor` | span `load_skill` (emulacja) |
| LangGraph | `tool_calls` name `get_weather` | tool_call `transfer_to_packing-advisor` | ToolMessage z `load_skill` (emulacja) |
| DeepAgents | tool_call `get_weather` | tool_call `task` z `packing-advisor` | tool_call `read_file` na ścieżce skilla |
| Claude SDK | `ToolUseBlock` `…get_weather` | `ToolUseBlock` `Task`/`Agent` | `ToolUseBlock` `Skill` |
| MS AF | span `execute_tool get_weather` | span z `packing` | span `load_skill` |
| OpenCode | `tool_use` `get_weather` | `tool_use` `task` | `tool_use` `skill` z `trip-report` |

D (finalny raport z trzema sekcjami) czytamy z finalnego wyniku każdego runnera (`final_output` / ostatnia wiadomość / `ResultMessage.result` / `run().text` / eventy `text`).

## Emulacja skilla — dlaczego i gdzie

Tylko OpenAI Agents SDK i LangGraph **nie mają** natywnego pojęcia skilla. Emulujemy je najwierniej: tool `load_skill` zwracający treść skilla, ładowaną na żądanie (progressive disclosure, jak natywne skille pozostałych). Zdarzenie `skill` dostaje flagę `emulated=True` — asercja C przechodzi, ale porównanie jawnie pokazuje, że to nie był natywny prymityw. To jest wynik porównania, nie ukryty skrót.

## Czego ten dokument NIE obejmuje

- **Kontraktu trace'a i asercji** — to [`design.md`](design.md) (golden) i `runner/trace.py` (typ).
- **Decyzji o kontenerach/kwarantannie/monitoringu** — to [`architecture.md`](architecture.md).
- **Dokładnych sygnatur API** — żyją w kodzie adapterów wraz z flagami UNVERIFIED; tu jest mapa, nie kopia.

## Powiązane dokumenty

- [`design.md`](design.md) — przypadek i golden trace.
- [`architecture.md`](architecture.md) — kontenery, kwarantanna, monitoring, kontrakt adaptera.
