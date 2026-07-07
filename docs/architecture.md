---
status: draft
last_verified:
  commit: n/a (pre-init, brak repo git)
  date: 2026-07-06
---

# Architektura — jak testbed jest zbudowany

Testbed to **N niezależnych adapterów** (po jednym na framework), każdy w osobnym kontenerze, spięte wspólnym kontraktem: dostają ten sam przypadek testowy, zwracają znormalizowany trace. Cały cel z [`spec.md`](spec.md) — porównać frameworki na identycznym zadaniu — sprowadza się tu do jednego interfejsu, który każdy adapter implementuje.

## Stack

- **Język runnera i adapterów:** Python (uv jako menedżer paczek). Pięć frameworków ma SDK w Pythonie (w tym Microsoft Agent Framework). Wyjątek: **OpenCode** to samodzielny agent npm/Node — jego adapter to cienki wrapper Python, który uruchamia proces `opencode` i parsuje jego natywny JSONL.
- **Izolacja:** Docker Compose, jeden serwis = jeden framework.
- **Dev/test/run wyłącznie w kontenerze** — nigdy host-side. Niezaufany kod sześciu ekosystemów nie dotyka hosta.
- **Model:** zmienna kontrolowana, ustawiana przez env (`MODEL_ID`). Domyślnie aktualny model Claude tam, gdzie framework na to pozwala; tam gdzie SDK jest przywiązane do dostawcy — model natywny (patrz Otwarte pytania).

## Wzorce architektoniczne

- **Adapter per framework.** Każdy framework dostaje cienki adapter, który mapuje nasz kanoniczny przypadek (agent + subagent + skill + toole) na idiomy tego frameworka. Adapter nie zawiera logiki domenowej — tylko tłumaczenie kontraktu na API biblioteki.
- **Wspólny kontrakt wejścia/wyjścia.** Wejście: identyczny prompt zadania + te same definicje tooli/skilla (z [`design.md`](design.md)). Wyjście: znormalizowany trace.
- **Monitoring wyłącznie natywny z biblioteki** — nie piszemy własnego. Zero własnych callbacków, loggerów, dekoratorów czy instrumentacji w ścieżce agenta. Trace pochodzi w 100% z tego, co framework sam emituje — bo właśnie *jakość i kompletność wbudowanego monitoringu* jest jednym z porównywanych wymiarów. Szczegóły i zakazy → sekcja "Kluczowe decyzje techniczne".

## Komponenty i granice

| Komponent | Rola | Granica |
|---|---|---|
| `runner` | Podaje przypadek testowy do adaptera, zbiera trace, waliduje golden asserty | Nie zna API żadnego frameworka |
| `adapters/<framework>` | Tłumaczy kanoniczny przypadek na idiom frameworka, włącza jego monitoring | Jeden adapter nie wie o innych |
| `case` | Definicja przypadku: prompt, toole, skill, oczekiwany trace | Współdzielony, niezmienny między adapterami |
| `trace-normalizer` | **Czyta** gotowy, natywny artefakt monitoringu i przekłada jego format na wspólny widok — read-only, po fakcie | Jeden mapper per framework; **nie zbiera i nie instrumentuje** — dostaje trace, który biblioteka już wyprodukowała |

### Frameworki i ich wbudowany monitoring

Mechanizm, którym każdy framework pokazuje "co poszło do modelu", i z którego adapter czyta trace **offline** (bez wysyłki do chmury). API zweryfikowane researchem 2026; pełne mapowanie prymitywów i sygnałów wykrycia → [`adapters.md`](adapters.md).

| Framework | Idiom subagenta | Wbudowany monitoring (odczyt offline) |
|---|---|---|
| **LangGraph** | `create_supervisor` — handoff do subgrafu | `result["messages"]` (LangSmith opcjonalnie) |
| **DeepAgents** | natywny `SubAgent`, tool `task` | `result["messages"]` (nadbudowa LangGraph) |
| **OpenAI Agents SDK** | `Agent.as_tool()` | `TracingProcessor` — spany w pamięci |
| **Claude Agent SDK** | natywny `AgentDefinition`, tool `Task` | strumień strukturalny `SDKMessage` |
| **Microsoft Agent Framework** | `Agent.as_tool()` | OpenTelemetry `InMemorySpanExporter` |
| **OpenCode** | natywny agent `mode: subagent`, tool `task` | JSONL `--format json` |

Skill natywny mają DeepAgents, Claude SDK, MS Agent Framework i OpenCode. **Nie mają** OpenAI Agents SDK i LangGraph — tam adapter emuluje skill toolem `load_skill` i **oznacza to w trace** (`emulated=True`), żeby porównanie nie kłamało, że skill był natywny.

## Kluczowe decyzje techniczne

### Kontener per framework + brak współdzielenia zależności
Sześć ekosystemów o sprzecznych wymaganiach wersji nie da się zainstalować obok siebie bez konfliktów, a dodatkowo instalujemy niezaufany, świeżo pobrany kod. Osobny kontener izoluje zarówno wersje, jak i ryzyko. Wynika to wprost z reguły projektu: **dev/test/run tylko w kontenerze**.

### Kwarantanna zależności 7 dni — twarda, w każdym kontenerze
Żadna paczka młodsza niż 7 dni nie wchodzi do żadnego obrazu. To sliding window chroniący przed świeżym malware supply-chain (klasa Shai-Hulud), bez psucia reprodukowalności (lockfile pinuje dokładne wersje).

- **Python / uv:** `exclude-newer = "7d"` w `[tool.uv]` (sliding window przy resolucji).
- **npm / Node (OpenCode, część SDK):** karencja przez `minimumReleaseAge: "7 days"` (Renovate) i mrożony lockfile w buildzie.
- Reguła kanoniczna: `.claude/rules/ci-supply-chain.md` (sekcja o `minimumReleaseAge`) i `.claude/rules/python.md` (sekcja "Package quarantine"). Ten dokument tylko **stosuje** regułę, nie duplikuje jej uzasadnienia.

### Monitoring wyłącznie natywny — nie piszemy własnego (twarda zasada)
Gdybyśmy owinęli każdy framework własnym loggerem, mierzylibyśmy nasz logger, nie framework. Cel to ocena tego, **co framework sam pokazuje** — więc trace pochodzi wyłącznie z jego natywnego monitoringu.

**Zakazane w adapterze:**
- własne callbacki / hooki / listenery dopisywane tylko po to, by zebrać trace;
- własny logger, dekorator czy owijka wokół wywołań modelu/tooli;
- jakakolwiek instrumentacja w ścieżce agenta, której framework nie ma z pudełka.

**Dozwolone:**
- **włączenie** natywnego monitoringu frameworka (env, flaga, argument konstruktora) — to konfiguracja jego mechanizmu, nie nasz monitoring;
- **odczyt** gotowego artefaktu po przebiegu i przełożenie formatu (`trace-normalizer`) — read-only, poza ścieżką agenta.

Jeśli framework z pudełka nie pokazuje któregoś faktu (np. treści skilla w kontekście), **to jest wynik porównania**, nie luka do załatania własnym kodem. Odnotowujemy „tego framework natywnie nie pokazuje" i idziemy dalej.

## Cross-cutting concerns

- **Sekrety (klucze API modelu):** przez env, nigdy w obrazie ani w repo. Patrz `.claude/rules/secrets.md`.
- **Determinizm przypadku:** toole w przypadku testowym są deterministycznymi stubami (patrz [`design.md`](design.md)), żeby różnice w trace pochodziły z frameworka, nie z losowości otoczenia.
- **Normalizacja trace:** sześć formatów → jeden widok; mapper per framework, bo natywne formaty się nie pokrywają.

## Czego architektura NIE obejmuje

- **Orkiestracji produkcyjnej** (Kubernetes, skalowanie, kolejki) — to jednorazowa ewaluacja na jednej maszynie.
- **Trwałego składu trace'ów** (baza, dashboard) — trace'y lądują jako pliki/artefakty przebiegu, wystarczy do porównania.
- **CI/CD** — uruchamiane ręcznie i świadomie, nie na każdym commicie.
- **Abstrakcji "uniwersalny agent"** ponad frameworkami — celowo. Chcemy widzieć idiom każdego frameworka, nie ukrywać go za wspólnym interfejsem wyższego poziomu niż kontrakt wejścia/wyjścia.

## Otwarte pytania

- Czy `MODEL_ID` da się utrzymać identyczny we wszystkich sześciu? OpenAI Agents SDK i Microsoft Agent Framework mogą preferować własnych dostawców — sprawdzić, które akceptują dowolny model, a które wymuszają zmianę (wpływa na uczciwość porównania).
- Który poziom szczegółu trace jest wspólnym mianownikiem sześciu monitoringów — do jakiego znormalizować `trace-normalizer` bez utraty faktu "skill wszedł do kontekstu".
- OpenCode i Microsoft Agent Framework poza Pythonem — czy runner steruje nimi przez CLI/subprocess w ich kontenerze, czy przez ich SDK w natywnym języku.

## Powiązane dokumenty

- [`spec.md`](spec.md) — po co to jest, kryteria sukcesu.
- [`design.md`](design.md) — kanoniczny przypadek testowy i golden trace.
- [`adapters.md`](adapters.md) — mapowanie przypadku na natywne prymitywy każdego frameworka.
- `.claude/rules/ci-supply-chain.md`, `.claude/rules/python.md`, `.claude/rules/docker.md`, `.claude/rules/secrets.md` — reguły, które ta architektura stosuje.
