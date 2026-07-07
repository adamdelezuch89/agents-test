---
status: draft
last_verified:
  commit: n/a (pre-init, brak repo git)
  date: 2026-07-06
---

# Design — kanoniczny przypadek testowy "Doradca podróży"

Jeden przypadek, który każdy adapter uruchamia bez zmian, celowo ćwiczący wszystkie cztery prymitywy: **agent główny prowadzi pętlę, woła tool, deleguje do subagenta, korzysta ze skilla**. Dzięki temu z trace każdego frameworka odczytamy te same cztery fakty i porównamy je obok siebie (cel → [`spec.md`](spec.md)).

Przypadek jest **deterministyczny**: tool zwraca zaszyte dane, więc każda różnica w trace pochodzi z frameworka, nie z losowości otoczenia.

## Zadanie (prompt agenta głównego)

> Użytkownik wybiera się do miasta **Wrocław**. Sprawdź tamtejszą pogodę, ustal, co spakować, i zwróć krótki raport podróżny.

To wszystko, co dostaje agent główny. Reszta (jak zdobyć pogodę, komu zlecić pakowanie, jak sformatować) wynika z dostępnych tooli, subagenta i skilla — agent musi sam złożyć pętlę.

## Prymitywy

### Tool — `get_weather(city: str)`
Deterministyczny stub, ta sama odpowiedź w każdym przebiegu:

```python
def get_weather(city: str) -> dict:
    # Stub — stała odpowiedź, żeby trace był porównywalny między frameworkami.
    return {"city": city, "temp_c": 3, "condition": "snow"}
```

Kontrakt: przyjmuje nazwę miasta, zwraca temperaturę w °C i warunki. Brak sieci, brak losowości.

### Subagent — `packing-advisor`
Osobny agent z jednym zadaniem: dostaje odczyt pogody, zwraca listę rzeczy do spakowania. Agent główny **deleguje** do niego, zamiast układać listę sam — to sprawdza, czy framework faktycznie odpala subagenta z własnym kontekstem.

- Wejście: `{"temp_c": 3, "condition": "snow"}`
- Wyjście: lista pozycji, np. `["ciepła kurtka", "czapka", "rękawiczki", "buty zimowe"]`

### Skill — `trip-report`
Dokument z konwencją formatowania raportu, ładowany do kontekstu na żądanie (nie kod). Treść skilla:

```markdown
# Skill: trip-report
Raport podróżny ma dokładnie trzy sekcje, w tej kolejności:
## Pogoda        — miasto, temperatura, warunki
## Do spakowania — lista wypunktowana
## Uwaga         — jedno zdanie ostrzeżenia, jeśli temp < 5°C
```

To ten skill jest papierkiem lakmusowym pytania **"co poszło do agenta, a co nie"**: w trace musi być widać, że *treść* skilla (a nie sama jego nazwa) wylądowała w kontekście modelu przed napisaniem raportu.

## Oczekiwany przepływ (pętla)

```
1. Agent główny  → tool get_weather(city="Wrocław")
2. tool          → {"city":"Wrocław","temp_c":3,"condition":"snow"}
3. Agent główny  → deleguje do subagenta packing-advisor z odczytem pogody
4. packing-advisor → lista rzeczy do spakowania
5. Agent główny  → ładuje skill trip-report (treść wchodzi do kontekstu)
6. Agent główny  → finalny raport w formacie ze skilla
```

## Golden trace — asercje

Test przechodzi na danym frameworku, gdy w jego znormalizowanym trace zachodzą **wszystkie** poniższe. Asercje czytają **wyłącznie natywny trace biblioteki** (nie piszemy własnego monitoringu — patrz [`architecture.md`](architecture.md)); jeśli framework natywnie danego faktu nie pokazuje, to jest wynik porównania, nie luka do załatania własnym kodem. Każda asercja to jeden z czterech faktów porównawczych ze [`spec.md`](spec.md):

| # | Fakt | Asercja na trace |
|---|---|---|
| A | Tool i argumenty | `get_weather` wywołany **dokładnie raz**, z `city == "Wrocław"` |
| B | Delegacja do subagenta | `packing-advisor` odpalony **dokładnie raz**, po tym jak wrócił wynik toola |
| C | Skill wszedł do kontekstu | **treść** skilla `trip-report` (nie sama nazwa) obecna w kontekście modelu przed krokiem 6 |
| D | Odpowiedź finalna | raport zawiera trzy sekcje `Pogoda` / `Do spakowania` / `Uwaga`, a `Uwaga` jest obecna (bo `temp_c == 3 < 5`) |

Kolejność też jest sprawdzana: A przed B, B przed D. Jeśli framework np. zawoła subagenta przed toolem albo pominie skill, trace to pokaże i asercja padnie **głośno** — brak jest widoczny, nie cichy.

## Warianty degradacji (do odczytu, nie do asercji twardej)

Nie wszystkie frameworki mają natywny każdy prymityw. Adapter odnotowuje w trace, gdy coś emuluje, żeby porównanie było uczciwe:

- **Brak natywnego skilla** → emulacja toolem zwracającym treść skilla; w trace oznaczone jako `skill:emulated`. Asercja C liczy się jako spełniona, ale porównanie zaznacza, że to nie było natywne.
- **Brak natywnego subagenta** → emulacja przez zagnieżdżone wywołanie; oznaczone `subagent:emulated`.

## Czego design NIE obejmuje

- **Wielu przypadków testowych** — na start jeden kanoniczny. Kolejne (np. przypadek z równoległymi toolami, przypadek z pętlą wielokrokową) dopiszemy, gdy ten jeden przejdzie na wszystkich sześciu.
- **Prawdziwej pogody / sieci** — tool jest stubem celowo.
- **Formatu plików trace per framework** — to należy do `trace-normalizer` w [`architecture.md`](architecture.md), nie tutaj.
- **Doboru modelu** — `MODEL_ID` jest ustawieniem środowiska, nie częścią przypadku.

## Otwarte pytania

- Czy asercja C ("treść skilla w kontekście") jest odczytywalna z każdego z sześciu monitoringów, czy dla któregoś dostajemy tylko fakt "skill załadowano" bez treści? Jeśli tak — obniżamy C do słabszej formy dla tego frameworka i odnotowujemy różnicę.
- Czy `packing-advisor` ma dostawać własny tool, czy tylko rozumować na przekazanym odczycie? Na start: tylko rozumowanie, żeby nie rozmywać przypadku.

## Powiązane dokumenty

- [`spec.md`](spec.md) — cztery fakty porównawcze i kryteria sukcesu.
- [`architecture.md`](architecture.md) — jak adaptery i normalizacja trace realizują ten przypadek.
