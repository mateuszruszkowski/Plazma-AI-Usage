# Projekt: AI Usage Widget — plazmoid KDE pokazujący zużycie sesji rozliczeniowych Claude Code / Codex / Gemini CLI

> **Jak użyć tego pliku:** otwórz Claude Code w katalogu `~/projects/ai-usage-widget/`, wklej całą zawartość poniżej (od „===") jako pierwszy komunikat. Agent ma odpalić `superpowers:brainstorming` zanim cokolwiek zaproponuje.

---

===

## Co budujemy

Widget do paska KDE Plasma 6 (jak ten pogodowy `org.kde.plasma.weathers` widoczny w panelu — ikonka w systray, kliknięcie rozwija panel z detalami), który pokazuje aktualne zużycie okien rozliczeniowych dla trzech narzędzi AI naraz:

- **Claude Code** (Anthropic, plan Pro/Max — okna 5h, limity tygodniowe)
- **Codex CLI** (OpenAI — limity per plan/account)
- **Gemini CLI** (Google — limity per plan/account)

Każde z tych narzędzi ma własny model rozliczania. Widget agreguje informacje z wszystkich trzech źródeł **lokalnie**, bez wysyłania kluczy ani danych telemetrycznych w chmurę inaczej niż jako wywołanie do oficjalnego API danego providera.

## Mój kontekst (autor)

- Senior dev w stacku TypeScript / Node / PHP / Python; znam Dockera, podman, Azure
- **Pierwszy raz piszę plugin/widget desktopowy** — nie znam QML, nie znam Qt, nie wiem od czego zacząć
- Środowisko docelowe: Fedora 44, KDE Plasma 6 (Wayland), SDDM
- Hardware: ASUS ROG (`rogf`), Ryzen 9 7940HS, 30 GB RAM
- Kontenery: podman rootless (preferred), Docker CE też dostępny

Nie zakładaj wiedzy domenowej której nie mam. Tłumacz tradeoffs zamiast decydować za mnie.

## Wymagania funkcjonalne (MVP)

1. **Widget w pasku KDE Plasma 6** — ikonka kompaktowa, kliknięcie rozwija panel z detalami (wzór: widget pogody)
2. **Trzy źródła w jednym miejscu** — Claude Code, Codex CLI, Gemini CLI; każde z własną sekcją
3. **Per źródło pokaż:**
   - Zużycie sesji bieżącej (% lub tokeny / wiadomości — co provider udostępnia)
   - Czas do resetu okna (np. „sza 2h 15min")
   - Limit tygodniowy / planowy (jeśli API zwraca)
   - Status auth (OK / brak klucza / błąd)
4. **Auto-refresh** — co X minut, konfigurowalne (default 5 min)
5. **Wskaźnik wizualny** — pasek + kolor (zielony < 60%, żółty 60–85%, czerwony > 85%)
6. **Manual refresh** — przycisk „odśwież teraz"

## Wymagania niefunkcjonalne (security & privacy)

- **Lokalna konfiguracja kluczy.** Klucze API trzymane w `~/.config/ai-usage-widget/secrets.toml` (`chmod 600`) **albo** czytane z istniejących lokalnych configów CLI (`~/.claude/`, `~/.config/openai/`, `~/.config/gemini/` — do potwierdzenia w fazie research). Klucz **nigdy** nie opuszcza maszyny inaczej niż w wywołaniu HTTPS do oficjalnego endpointu providera.
- **Brak telemetrii.** Widget nie raportuje niczego ani do mnie (autora paczki), ani do żadnego serwera analitycznego.
- **Open source.** Repo publiczne na GitHubie żeby każdy mógł zweryfikować brak backdoorów.
- **Brak hardcodowanych URL-i poza oficjalnymi API providerów.**
- **Logowanie tylko lokalne**, do `~/.local/state/ai-usage-widget/log` z rotacją; bez kluczy w logach.

## Pytania do rozwiązania PRZED kodem (research first)

Agent ma na nie odpowiedzieć w fazie brainstorming/research, używając `WebSearch` / `WebFetch` i lokalnego rekonesansu (czytanie configów CLI):

1. **Format widgetu KDE Plasma 6** — Plasmoid (QML + JavaScript) instalowany przez `kpackagetool6`? Native systray app w PySide6/Qt6? Hybrid (daemon w Python/Go + frontend QML)? Co jest najprostsze dla nowicjusza i działa stabilnie na Wayland?
2. **Claude Code — źródło danych o limitach.** Komenda `/usage` w CLI co dokładnie zwraca? Czy istnieje endpoint REST (np. `api.anthropic.com/v1/...`)? Czy można parsować lokalne pliki w `~/.claude/`? Czy plugin `glm-plan-usage` (już zainstalowany w moim setupie) daje wskazówkę jak to zrobić?
3. **OpenAI / Codex CLI — usage API.** Co `api.openai.com/v1/usage` lub `dashboard/billing/usage` zwraca? Jak limity Codex CLI mają się do limitów konta OpenAI? Czy są osobne quotas?
4. **Gemini CLI — usage API.** Czy Google AI Studio / Vertex AI udostępnia API zużycia per-key? OAuth czy API key? Gdzie Gemini CLI trzyma config lokalnie?
5. **Auth flow per źródło** — który scope, który format tokenu, jaki rate limit na samych zapytaniach o usage (żeby widget odświeżający co 5 min nie zżarł limitu zapytań).
6. **Publikacja paczki** — opcje:
   - **store.kde.org** (KDE Store) — natywne dla plazmoidów
   - **GitHub Releases** + instrukcja `kpackagetool6 -i`
   - **Flathub** — jeśli to standalone Qt app, nie plazmoid
   - **COPR** (Fedora) — RPM
   Co jest standardem dla Plasma 6 widget w 2026?
7. **Instalacja / deinstalacja / update** — jak user ma to zainstalować jednym poleceniem? Auto-update?

## Workflow (superpowers — bez skrótów)

Sesja MUSI iść w tym porządku:

1. **`superpowers:brainstorming`** — odpalić jako **PIERWSZY KROK**. Doprecyzuj wymagania (5–10 pytań do mnie), zaproponuj 2–3 architektury z plusami/minusami, porównaj tradeoffs (Plasmoid vs standalone systray app vs hybrid daemon+QML).
2. **Research phase** — odpowiedz na 7 pytań z sekcji wyżej. Użyj `WebSearch` / `WebFetch` dla docs API i KDE Plasma dev. Wyniki zapisz do `docs/research.md`.
3. **`superpowers:writing-plans`** — zapisz plan implementacji z checkpointami i kryteriami akceptacji. Plan w `docs/plan.md`.
4. **`superpowers:test-driven-development`** + **`superpowers:executing-plans`** — wykonanie z TDD. Każda integracja per provider ma testy z mockowanym HTTP.
5. **`superpowers:verification-before-completion`** — przed deklaracją „done" uruchom widget w realnym KDE Plasma 6, zweryfikuj wszystkie 3 źródła z prawdziwymi kluczami, zrób screenshot.
6. **`superpowers:requesting-code-review`** przed pierwszym release.

## Constraints / decisions już podjęte

- **Język daemona:** preferowany Python 3.12+ albo Go 1.24 (oba mam zainstalowane lub zainstaluję). TypeScript/Node tylko jeśli konieczne (overhead runtime).
- **Frontend:** QML jeśli plazmoid; Qt6 (PySide6) jeśli systray app. **NIE Electron** — za ciężkie na widget.
- **Container:** widget NIE jest konteneryzowany — to natywna integracja z KDE.
- **License:** MIT lub Apache-2.0 (do ustalenia).
- **Repo:** nowe publiczne repo na GitHubie pod kontem `mateuszruszkowski`.

## Co NIE jest w zakresie MVP

- Wsparcie innych providerów (Mistral, Cohere, xAI, lokalne modele LM Studio) — pluginowy system na to przewidzieć, ale nie implementować w MVP
- Wersja mobilna / KDE Connect
- Powiadomienia push „uważaj, zostało 10%" — nice-to-have po MVP
- Multi-account dla jednego providera (np. dwa konta OpenAI naraz)
- Historia zużycia / wykresy — może w v2
- Eksport metryk do Prometheus

## Pierwszy krok dla agenta

**Nie pisz żadnego kodu na pierwszym komunikacie.**

Zamiast tego:
1. Odpal `superpowers:brainstorming`
2. Zadaj mi 5–10 pytań klaryfikacyjnych (architektura, priorytety, deal-breakery)
3. Pokaż 2–3 propozycje architektury z plusami/minusami
4. Po wyborze stacku — zacznij research phase

Pamiętaj: jestem nowy w KDE plugin dev. **Tłumacz, nie zakładaj.**
