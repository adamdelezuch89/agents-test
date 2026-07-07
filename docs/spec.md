---
status: draft
last_verified:
  commit: n/a (pre-init, brak repo git)
  date: 2026-07-06
---

# Spec — porównanie frameworków do pętli agentowych

Ustalamy, **który framework do budowy agentów najlepiej pasuje do naszej pracy**, uruchamiając w każdym z nich identyczne zadanie i patrząc, co realnie dostał model.

## Problem

Jest dziś kilka konkurencyjnych bibliotek do pisania agentów LLM. Każda inaczej organizuje pętlę (agent woła toole → dostaje wyniki → woła znowu), inaczej deleguje do subagentów, inaczej wstrzykuje "skille" (dokumenty/instrukcje ładowane na żądanie) i inaczej pokazuje, co poszło do modelu. Wybór na podstawie README i marketingu jest zawodny — różnice widać dopiero, gdy odpali się **to samo zadanie** na każdej i porówna przebieg.

## Co to robi

- Definiuje **jeden kanoniczny przypadek testowy** — prostą pętlę używającą wszystkich czterech prymitywów: agent główny, jeden subagent, skille, toole (szczegóły → [`design.md`](design.md)).
- Uruchamia ten sam przypadek na każdym frameworku, każdy w **osobnym kontenerze**.
- Z każdego przebiegu zbiera **trace z wbudowanego monitoringu frameworka** — pełny zapis tego, co weszło do modelu (prompt, definicje tooli, treść skilla, kontekst subagenta) i co z niego wyszło (wywołania tooli, delegacje, finalna odpowiedź).
- Pozwala porównać frameworki obok siebie na tym samym wejściu.

## Czego to NIE robi

- **Nie jest biblioteką produkcyjną.** To stanowisko porównawcze, nie fundament pod aplikację.
- **Nie benchmarkuje jakości modelu.** Model jest zmienną kontrolowaną (ten sam wszędzie, gdzie framework pozwala); mierzymy framework, nie LLM.
- **Nie mierzy wydajności/latencji jako celu głównego.** Interesuje nas *co* trafia do modelu i *jak* framework organizuje pętlę, nie milisekundy.
- **Nie ocenia ekosystemu ani społeczności** (liczba gwiazdek, dojrzałość dokumentacji) — tylko obserwowalne zachowanie na naszym przypadku.
- **Nie wybiera zwycięzcy automatycznie.** Dostarcza porównywalne trace'y; decyzję podejmuje człowiek.

## Użytkownicy

Jeden odbiorca: **my, przy wyborze frameworka do dalszej pracy.** Czytelnik trace'ów to inżynier, który chce zobaczyć różnice w organizacji pętli bez pisania sześciu integracji od zera.

## Kluczowe zachowania

1. Ten sam przypadek testowy daje na każdym frameworku **porównywalny trace** o tej samej strukturze pojęciowej (były toole, była delegacja, był skill).
2. Trace jednoznacznie odpowiada na pytanie **"co poszło do agenta, a co nie"** — np. czy treść skilla faktycznie wylądowała w kontekście modelu, czy tylko była zadeklarowana.
3. Framework, który uroni któryś prymityw (np. nie wywoła subagenta), **głośno to pokazuje** w trace — brak jest widoczny, nie cichy.
4. Kwarantanna zależności: żadna paczka młodsza niż 7 dni nie wchodzi do żadnego kontenera (ochrona przed świeżym malware supply-chain).

## Założenia biznesowe

- Porównanie robimy **raz, świadomie** — to nie jest ciągły CI, tylko jednorazowa ewaluacja przy wyborze.
- Izolacja per-framework jest wymagana, bo instalujemy niezaufany, świeżo pobrany kod sześciu różnych ekosystemów — nie mieszamy ich zależności ani nie ufamy im na hoście.
- 7-dniowa kwarantanna to twarda reguła projektu (supply-chain), nie opcja do wyłączenia dla wygody.

## Kryteria sukcesu

- Kanoniczny przypadek przechodzi na **każdym z sześciu frameworków** i produkuje trace.
- Z trace'a każdego frameworka da się odczytać cztery fakty: (a) jaki tool z jakimi argumentami, (b) czy i kiedy zawołano subagenta, (c) czy treść skilla weszła do kontekstu, (d) jaka była finalna odpowiedź.
- Trace'y da się położyć obok siebie i wskazać różnice w organizacji pętli.

## Otwarte pytania

- Czy da się użyć **tego samego modelu** we wszystkich sześciu (część SDK jest przywiązana do swojego dostawcy)? Jeśli nie — które trzymają model stały, a które wymuszają zmianę? → decyzja w [`architecture.md`](architecture.md).
- Czy "skill" znaczy to samo w każdym frameworku, czy niektóre nie mają natywnego pojęcia skilla i trzeba je emulować toolem? → do ustalenia per-adapter.
- Jak znormalizować sześć różnych formatów trace'a do jednego widoku porównawczego, nie tracąc informacji?

## Słownik

- **Pętla agentowa** — cykl: model prosi o wywołanie toola → dostaje wynik → decyduje o kolejnym kroku → aż do odpowiedzi finalnej.
- **Subagent** — osobny agent wywoływany przez agenta głównego jako podzadanie, z własnym kontekstem.
- **Skill** — dokument/instrukcja ładowana do kontekstu na żądanie (np. konwencja formatowania), nie kod wykonywalny.
- **Tool** — funkcja, którą model może wywołać (np. `get_weather(city)`).
- **Trace** — zapis przebiegu z wbudowanego monitoringu frameworka: wejścia do modelu i wyjścia z niego.
- **Kwarantanna zależności** — reguła, że nie instalujemy paczek młodszych niż 7 dni.
