## 1. OpenAI Agents SDK

**Najprostsze, najczystsze.** Definiujesz agenta (rola + zestaw narzędzi), podajesz zadanie, a biblioteka sama prowadzi pętlę tool-callingu i zwraca wynik. Subagent to inny agent wystawiony jako narzędzie: agent główny go wywołuje, dostaje wynik i kontynuuje.

**Umiejętności:** brak natywnego wsparcia. Emulujemy je narzędziem, które na żądanie zwraca treść skilla (format raportu).

**Monitoring:** telemetria — każdy krok to span (model, narzędzie, delegacja) z argumentami, wynikiem, użytym modelem, tokenami i czasami, ułożone w drzewo. Domyślnie spany lecą do panelu w chmurze; da się je przekierować lokalnie. Haczyk: spłaszczony wariant spanu na domyślnej ścieżce potrafi pominąć treść promptu i odpowiedzi (zostają same liczniki) — pełny tekst trzeba wyciągnąć z surowego spanu.

**Łatwość i pułapki:** najniższy próg wejścia z całej szóstki. Pamiętaj o przekierowaniu telemetrii na lokalną i o tym, że model Claude wymaga mostka do innego dostawcy.

---

## 2. LangGraph

**Agent jako graf.** Modeluje przebieg jako przepływ między węzłami. W układzie wieloagentowym jeden agent działa jak koordynator, który rozdziela pracę subagentom i zbiera wyniki; pętlę prowadzi framework.

**Umiejętności:** brak natywnego prymitywu — to, co dokumentacja nazywa „skillami", jest wzorcem, nie gotową funkcją. Emulujemy je narzędziem zwracającym treść.

**Monitoring:** pełny zapis rozmowy na końcu — komplet wiadomości: zapytanie, odpowiedzi modelu, wywołania narzędzi z argumentami, ich wyniki i zużycie tokenów. Bez czasów kroków (chyba że przełączysz się na tryb strumieniowy — ten z kolei nie niesie liczników tokenów).

**Łatwość i pułapki:** średnio. Główny koszt to tempo zmian API — świeża reorganizacja biblioteki sprawia, że starsze poradniki wprowadzają w błąd.

---

## 3. DeepAgents

**LangGraph z bateriami.** Nadbudowa, która daje z pudełka to, co inaczej trzeba dorobić: subagentów, roboczy filesystem, listę zadań i — co istotne — natywne skille.

**Umiejętności:** wbudowane, z progresywnym ujawnianiem. Rejestrujesz skille; agent na starcie widzi tylko ich opisy, a pełną treść dociąga dopiero, gdy uzna dany skill za potrzebny — kontekst nie puchnie od wszystkiego naraz.

**Monitoring:** jak w LangGraph (ten sam silnik) — komplet wiadomości na końcu. Dochodzi roboczy filesystem i lista zadań prowadzona przez agenta; żeby je zobaczyć, zrzuć cały stan końcowy, nie same wiadomości.

**Łatwość i pułapki:** wygodne dzięki gotowym funkcjom, ale młode — część zachowań opisana tylko w prozie dokumentacji, nie w referencji. W naszym przebiegu agent zdelegował do subagenta dwukrotnie zamiast raz; to nie błąd, tylko decyzja modelu.

---

## 4. Claude Agent SDK

**Zestaw Anthropica — wszystko natywne.** Narzędzia, subagenci i skille są pierwszej kategorii. W trakcie pracy emituje strumień komunikatów i ten strumień jest zarazem jego monitoringiem.

**Umiejętności:** wbudowane, ładowane z plików. Skille leżą w umówionej lokalizacji; gdy agent uzna któryś za istotny, jego pełna treść wchodzi do kontekstu.

**Monitoring:** strumień na żywo, najbogatszy pod względem kosztu. Każdy krok raportuje zużycie tokenów (w tym trafienia w cache), a komunikat końcowy — łączny koszt w dolarach. Brakuje natywnie czasów kroków ułożonych w drzewo.

**Łatwość i pułapki:** proste po zrozumieniu dwóch rzeczy — narzędzia podpinasz jako lekką usługę in-process, a skille żyją jako pliki na dysku. Minusy: skille tylko z dysku (brak czysto programowego wariantu), sygnał „użyto skilla" nie jest jawnie oznaczony w strumieniu, a paczka jest ciężka.

---

## 5. Microsoft Agent Framework

**Produkcyjny framework Microsoftu.** Natywne skille i mocna telemetria w standardzie, którego użyłbyś do dowolnej poważnej aplikacji. Subagent wołany jak kolejne narzędzie.

**Umiejętności:** wbudowane, z tym samym progresywnym ujawnianiem treści na żądanie.

**Monitoring:** telemetria w branżowym standardzie. Struktura zawsze dostępna — operacje, model, tokeny, czasy, zależności. Główny haczyk: właściwa treść (prompty, odpowiedzi, argumenty) pojawia się dopiero po jawnym włączeniu trybu „dane wrażliwe" — bezpiecznik, bo surowe prompty bywają wrażliwe; u nas włączony.

**Łatwość i pułapki:** średnio — potężne, ale wymaga znajomości kilku przełączników. Domyślnie agent wstrzymuje się na potwierdzenie człowieka przed użyciem narzędzia; trzeba to wyłączyć. Do tego bardzo rozbudowane drzewo zależności i miejscami niespójna dokumentacja.

---

## 6. OpenCode

**Nie biblioteka, lecz samodzielny program.** Pozostałe pięć wywołujesz jak kod; OpenCode uruchamiasz jako proces zewnętrzny i czytasz jego strumień zdarzeń. Pod spodem korzysta z gotowej biblioteki do samych wywołań modelu, ale pętlę, subagentów i skille implementuje sam. Narzędzia, subagentów i skille definiuje się jako pliki w projekcie.

**Umiejętności:** wbudowane, ładowane na żądanie — jak u lepszych z powyższych.

**Monitoring:** strumień na żywo, ale w wersji skróconej i podatnej na ucięcie tuż przed ostatnią linią z podsumowaniem tokenów i kosztu. Komplet leży gdzie indziej — OpenCode zapisuje pełny przebieg każdej sesji na dysk i to jest źródło prawdy, nawet gdy strumień się urwie. Delegacja do subagenta powstaje jako osobna podsesja — trzeba za nią pójść, żeby zobaczyć, co subagent naprawdę zrobił.

**Łatwość i pułapki:** najtrudniejsze. Proces zewnętrzny, więc orkiestrujesz go i parsujesz wyjście. Warunki wstępne: katalog musi być repozytorium git (inaczej po cichu ignoruje pliki projektu), a pliki muszą być w nim śledzone. Najważniejsze ustalenie: przy ogólnym zadaniu jego agent (nastawiony na kod) nie sięgnął po nasze narzędzie pogodowe — miał własne, wbudowane narzędzie do pobierania z sieci i wolał je, pomijając subagenta i skill. Nie jest zepsuty — jego bogatszy, wbudowany zestaw wygrał z tym, co podłożyliśmy.

---

## Ściąga na jeden rzut oka

| Rozwiązanie | Co to jest | Umiejętności wbudowane? | Styl monitoringu | Łatwość | Największa pułapka |
|---|---|---|---|---|---|
| OpenAI Agents SDK | biblioteka | nie (podróbka) | pomiary czasów | łatwo | monitoring domyślnie leci do chmury |
| LangGraph | biblioteka | nie (podróbka) | pełny zapis na końcu | średnio | szybkie zmiany API mylą |
| DeepAgents | biblioteka | **tak** | pełny zapis na końcu | łatwo/średnio | świeże, część rzeczy słabo opisana |
| Claude Agent SDK | biblioteka | **tak** (pliki) | relacja na żywo | łatwo/średnio | umiejętności tylko z dysku |
| MS Agent Framework | biblioteka | **tak** | pomiary czasów | średnio | treść ukryta, dopóki nie włączysz; narzędzia czekają na zgodę |
| OpenCode | osobny program | **tak** | relacja (skrócona) + zapis na dysku | trudno | wymaga gita; jego agent woli własne narzędzia |

**Najważniejszy wynik.** Przy tym samym ogólnym zadaniu pięć bibliotek samodzielnie przeszło całą ścieżkę: pogoda → delegacja do subagenta → skill z formatem → raport. OpenCode jako jedyny nie użył podłożonych prymitywów, wybierając własne wbudowane narzędzie — to nie kwestia konfiguracji, lecz realna cecha samodzielnego agenta-kodera.
