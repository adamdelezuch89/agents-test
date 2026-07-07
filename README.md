# sdk-test — porównywarka pętli agentowych

Testbed, który uruchamia **jedną i tę samą pętlę agentową** (agent główny + subagent + skille + toole) na kilku frameworkach naraz i porównuje, jak każdy z nich się zachowuje. Każdy framework żyje w osobnym kontenerze, z 7-dniową kwarantanną zależności i włączonym wbudowanym monitoringiem, żeby było widać, **co trafiło do agenta, a co nie**.

Porównywane frameworki: LangGraph, DeepAgents, OpenAI Agents SDK, Anthropic Agent SDK, Microsoft Agent Framework, OpenCode.

## Jak uruchomić

Wszystkie adaptery używają jednego modelu Claude (zmienna kontrolowana), więc potrzebny jest tylko klucz Anthropic.

```bash
cp .env.example .env          # potem wpisz ANTHROPIC_API_KEY

# jeden framework
docker compose up --build langgraph

# wszystkie sześć naraz
docker compose up --build

# tabela porównawcza A–D + ORDER (czyta ./artifacts zapisane przez adaptery)
ARTIFACTS_DIR=./artifacts python3 -m runner.compare
```

Serwisy: `openai-agents`, `langgraph`, `deepagents`, `anthropic`, `microsoft`, `opencode`.

## Pliki wynikowe

Każdy przebieg adaptera zapisuje trzy pliki. W nazwie jest **identyfikator frameworka**, nie nazwa serwisu — np. serwis `anthropic` zapisuje pliki `claude-agent-sdk.*`.

| Plik | Co zawiera | Kto to czyta |
|---|---|---|
| `artifacts/<framework>.json` | Znormalizowany trace + wynik golden: `{trace, results, passed}` | `runner.compare` — buduje tabelę A–D + ORDER |
| `logs/<framework>.log` | Ten sam trace i golden, ale czytelnie dla człowieka (PASS/FAIL per asercja) | ty, na szybki rzut oka |
| `logs/<framework>.native.json` | **Surowy natywny monitoring frameworka, verbatim** — spany / komunikaty / stan w jego własnym kształcie, bez ujednolicania | debugowanie „co framework naprawdę widział" |

Identyfikatory frameworków: `claude-agent-sdk`, `openai-agents`, `langgraph`, `deepagents`, `microsoft-agent-framework`, `opencode`.

Zrzut natywny jest za bramką `CAPTURE_NATIVE=true` (domyślnie włączona; niesie surowe prompty = dane wrażliwe, stąd możliwość wyłączenia). Kształt pliku **różni się per framework** — to celowe. Co dokładnie monitoruje każdy z nich i dlaczego kształty się różnią → [`docs/monitoring.md`](docs/monitoring.md).

## Dokumentacja

- [`docs/spec.md`](docs/spec.md) — po co to jest, co porównujemy, kryteria sukcesu (zero technikaliów).
- [`docs/architecture.md`](docs/architecture.md) — kontenery, kwarantanna, monitoring, kontrakt adaptera.
- [`docs/design.md`](docs/design.md) — kanoniczny przypadek testowy i oczekiwany trace (golden).
- [`docs/adapters.md`](docs/adapters.md) — mapowanie kanonicznego przypadku na natywne prymitywy każdego frameworka.
- [`docs/monitoring.md`](docs/monitoring.md) — co i jak monitoruje każdy framework (dla juniora), i co ląduje w `native.json`.
- [`docs/frameworks.md`](docs/frameworks.md) — jak działa każdy framework (dla juniora): prompty, pętla, skille, monitoring, łatwość, problemy.
