# AI Subscription Usage Widget Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Zbudowac natywny widget KDE Plasma 6 pokazujacy lokalnie status i zuzycie subskrypcji Claude Code, Codex CLI i Gemini CLI.

**Architecture:** QML Plasmoid odpowiada za panel, popup i ustawienia. Lokalny Python daemon odpowiada za wykrywanie CLI, parsowanie lokalnych danych, polling oficjalnych API tam gdzie istnieja, cache, logi i bezpieczny kontrakt JSON dla UI.

**Tech Stack:** KDE Plasma 6 Plasmoid/QML, Python 3.12+, pytest, TOML config, D-Bus session service albo systemd user service, `kpackagetool6`/`plasmoidviewer` for local development.

---

Status: plan wykonawczy po brainstormingu, lokalnym rekonesansie i Research Phase.
Data: 2026-05-01.

Szczegolowy plan Superpowers MVP: `docs/superpowers/plans/2026-05-01-ai-usage-widget-mvp.md`.

## Cel Produktu

Budujemy natywny widget KDE Plasma 6 do panelu, skupiony na zuzyciu subskrypcji narzedzi AI uzywanych lokalnie przez developera.

Zakres MVP jest waski i celowo rozny od istniejacego `plasma-ai-usage-monitor`: pokazujemy praktyczne okna i limity subskrypcyjne dla Claude Code, Codex CLI i Gemini CLI, zamiast budowac szeroki monitor wielu providerow/API billingow.

## Decyzje Produktowe

1. Widget ma byc subscription-first.
2. MVP obejmuje tylko Claude Code, Codex CLI i Gemini CLI.
3. Nie kopiujemy calego zakresu obecnego AI Usage Monitor, czyli Copilot, Cursor, Windsurf, JetBrains AI i ogolne API spend sa poza MVP.
4. Browser Sync moze byc przewaga naszej wtyczki, ale jako funkcja opcjonalna i jasno oznaczona jako eksperymentalna.
5. Dane i klucze zostaja lokalnie. Brak telemetrii. Brak logowania sekretow, cookies i tokenow.
6. UI ma byc proste: kompaktowa ikonka w panelu, rozwijany popup z trzema sekcjami, status auth, pasek zuzycia, reset window, refresh.

## Decyzje Po Researchu

1. Architektura hybrid zostaje utrzymana: QML Plasmoid plus lokalny Python daemon.
2. Pierwszy techniczny krok to mockowany Plasmoid i kontrakt JSON, nie provider HTTP.
3. Nie ma potwierdzonego, wspolnego, oficjalnego API `remaining usage / reset_at` dla subskrypcji Claude Code, Codex CLI i Gemini CLI.
4. MVP musi jawnie rozrozniac zrodla danych: `official_api`, `official_cloud`, `local_cli`, `local_logs`, `browser_sync_labs`, `manual`, `unavailable`.
5. MVP musi jawnie rozrozniac pewnosc danych: `exact`, `reported`, `estimate`, `unknown`.
6. OpenAI Admin Usage API i Google Cloud quota/monitoring dotycza API/project usage, nie sa tym samym co konsumenckie limity subskrypcji CLI.
7. Browser Profile Detection jest elementem przewagi i powinien byc modulowo zaprojektowany od poczatku.
8. Browser Sync przez cookies/web flows jest Labs i nie moze blokowac podstawowego MVP.
9. `glm-plan-usage` daje wzorzec provider-specific quota adaptera, ale jego Z.ai/ZHIPU endpoints nie sa przenoszalne na Anthropic Claude Code.

## Zasady Danych Dla UI

Kazdy provider zwraca stan nawet wtedy, gdy dokladne usage jest niedostepne. UI ma pokazywac status i wyjasnienie, zamiast ukrywac provider albo udawac dokladnosc.

Minimalny kontrakt provider result:

- `id`, `label`, `enabled`, `auth_status`, `updated_at`,
- `source`: `official_api`, `official_cloud`, `local_cli`, `local_logs`, `browser_sync_labs`, `manual`, `unavailable`,
- `confidence`: `exact`, `reported`, `estimate`, `unknown`,
- `usage_percent`, `used`, `limit`, `unit`, `window_reset_at`, jesli sa dostepne,
- `error_code`, `message`, `explanation`, jesli dane sa niedostepne albo czesciowe.

Provider MVP expectations:

- Claude Code: `local_cli` `/usage` albo `local_logs` z `~/.claude/projects/`; official Pro/Max remaining quota traktowac jako `unavailable`, dopoki vendor nie udokumentuje endpointu.
- Codex CLI: `local_cli` `/status` albo local sessions/logs; OpenAI Admin usage tylko jako API/platform billing, nie jako Codex ChatGPT subscription quota.
- Gemini CLI: `local_cli` `/stats model`; Google Cloud metrics/quota jako project-level `official_cloud`, nie prosty per-key remaining endpoint.

## Architektura Rekomendowana

Wybrana sciezka: hybrid.

QML Plasmoid:

- renderuje ikone panelu, popup, paski zuzycia i konfiguracje,
- komunikuje sie lokalnie z daemonem,
- nie robi ciezkiej logiki auth, parsowania plikow ani HTTP.

Python daemon:

- czyta lokalne configi CLI i opcjonalne sekrety,
- zbiera dane providerow,
- liczy okna czasowe i limity,
- robi cache i local state,
- wystawia lokalny endpoint lub prosty IPC dla QML,
- ma testy jednostkowe z mockowanym HTTP i mockowanymi plikami CLI.

Powod: QML jest dobry do UI, ale slaby do testowalnej logiki providerow, cookies, TOML, logow, retry i cache. Python przyspiesza development i jest najczytelniejszy dla MVP.

## Wnioski Z Obecnego AI Usage Monitor

Zainstalowany widget `com.github.loofi.aiusagemonitor` wymaga modulu C++ QML. Sama paczka `.plasmoid` nie wystarcza, bo bez RPM/COPR brakuje `com.github.loofi.aiusagemonitor`.

W obecnym Browser Sync wykrywanie Chrome jest za waskie:

- najpierw sprawdza `~/.config/google-chrome`,
- dopiero potem `~/.var/app/com.google.Chrome/config/google-chrome`,
- jesli systemowy Chrome istnieje, Flatpak Chrome jest pomijany,
- nie wykrywa custom launcherow `.desktop`,
- nie wykrywa custom `--user-data-dir`, na przyklad `chrome-priv`,
- nie mapuje osobnych ikon profili z `Icon=`.

Na lokalnej maszynie wykryto:

- system Chrome: `~/.config/google-chrome/Default`, bez cookies Claude/ChatGPT,
- Flatpak Chrome: `~/.var/app/com.google.Chrome/config/google-chrome/Default`, `Profile 1`, `Profile 2`,
- custom Chrome PRIV: `~/.var/app/com.google.Chrome/config/chrome-priv/Default`, z cookies Claude/ChatGPT,
- launcher `chrome-priv.desktop` z osobna ikona `chrome-priv.png`,
- launcher `chrome-homedica.desktop` z osobna ikona `chrome-homedica.png`, ale katalog `chrome-homedica` jeszcze nie istnieje.

To jest konkretna luka, ktora nasza wtyczka powinna rozwiazac od poczatku.

## Browser Profile Detection

Detektor przegladarek ma zwracac liste konkretnych profili, nie tylko typ przegladarki.

Kazdy wpis profilu powinien miec:

- `browser`: Chrome, Chromium, Brave, Firefox,
- `install_type`: system, flatpak, snap, custom_launcher,
- `display_name`: nazwa czytelna dla uzytkownika, na przyklad `Chrome PRIV`,
- `profile_dir`: katalog profilu, na przyklad `Default` albo `Profile 2`,
- `user_data_dir`: root profilu Chrome, na przyklad `~/.var/app/com.google.Chrome/config/chrome-priv`,
- `desktop_file`: sciezka do `.desktop`, jesli profil pochodzi z launchera,
- `icon`: sciezka lub nazwa ikony,
- `cookie_db_path`: sciezka do bazy cookies,
- `source_label`: na przyklad `Chrome Flatpak custom launcher`,
- `readiness`: profile_found, cookie_db_readable, safe_storage_available, service_cookie_status.

Zrodla do skanowania:

- `~/.config/google-chrome`,
- `~/.var/app/com.google.Chrome/config/google-chrome`,
- `~/.config/chromium`,
- `~/.var/app/org.chromium.Chromium/config/chromium`,
- `~/.config/BraveSoftware/Brave-Browser`,
- `~/.var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser`,
- `~/.mozilla/firefox`,
- `~/.var/app/org.mozilla.firefox/.mozilla/firefox`,
- `~/.local/share/applications/*.desktop`,
- `/usr/share/applications/*.desktop`.

Parser `.desktop` ma wykrywac:

- `Exec=... --user-data-dir=...`,
- `Exec=... --profile-directory=...`,
- `Icon=...`,
- `Name=...`,
- `StartupWMClass=...`,
- uruchamianie przez `flatpak run com.google.Chrome`,
- wrappery w `~/.local/bin`, jesli `.desktop` wskazuje na lokalny skrypt.

Parser wrapperow ma czytac tylko argumenty uruchomienia przegladarki. Nie analizuje historii, cookies ani innych danych prywatnych.

## Browser Sync Security Model

Browser Sync jest opcjonalny.

Zasady:

- cookies sa czytane tylko lokalnie,
- baza cookies jest kopiowana do pliku tymczasowego z permisjami owner-only,
- wartosci cookies nigdy nie sa logowane,
- test polaczenia loguje tylko status, na przykład `cookies_found` lub `session_missing`,
- dostep do Chrome Safe Storage przez KWallet, libsecret lub jawnie ustawiona zmienna srodowiskowa,
- UI musi jasno mowic, ze Browser Sync korzysta z nieudokumentowanych web/API flows providerow i moze przestac dzialac.

## Dane MVP

Stan zwracany do QML:

```json
{
  "providers": [
    {
      "id": "claude_code",
      "label": "Claude Code",
      "enabled": true,
      "auth_status": "ok",
      "usage_percent": 42,
      "used": 126,
      "limit": 300,
      "unit": "messages_or_estimated_units",
      "window_reset_at": "2026-05-01T16:30:00+02:00",
      "weekly_usage_percent": 18,
      "source": "local_logs",
      "confidence": "estimate",
      "updated_at": "2026-05-01T12:30:00+02:00",
      "error_code": null,
      "explanation": "Estimated from local CLI logs; official subscription remaining quota is not available."
    }
  ]
}
```

Jednostki musza byc jawnie opisane jako dokladne, API-reported albo local estimate. Nie wolno udawac precyzji, jesli provider jej nie udostepnia.

## Checkpointy Implementacji

Realizacja ma isc task-by-task. Kazdy task konczy sie lokalna weryfikacja i malym commitem, gdy repo zostanie zainicjalizowane. Nie wolno przechodzic do providerow przed przejsciem kontraktu danych i mockowanego UI.

### Task Breakdown

### Task 0: Research Baseline

Files:

- Read: `PROMPT.md`
- Read: `docs/research.md`
- Modify: `docs/plan.md`

- [ ] Potwierdzic, ze `docs/research.md` odpowiada na 7 pytan z `PROMPT.md`.
- [ ] Potwierdzic, ze plan nie obiecuje official remaining quota tam, gdzie research oznacza dane jako `unavailable`.
- [ ] Potwierdzic, ze Browser Sync/cookies sa Labs, a Browser Profile Detection pozostaje modulowym elementem MVP.

### Task 1: Repo Skeleton I Tooling

Files:

- Create: `plasmoid/package/metadata.json`
- Create: `plasmoid/package/contents/ui/main.qml`
- Create: `daemon/pyproject.toml`
- Create: `daemon/ai_usage_widgetd/__init__.py`
- Create: `daemon/ai_usage_widgetd/cli.py`
- Create: `tests/daemon/test_cli_once.py`
- Create: `scripts/install-local.sh`
- Create: `scripts/uninstall-local.sh`

- [ ] Utworzyc minimalny Plasmoid Plasma 6 z `KPackageStructure: Plasma/Applet` i `X-Plasma-API-Minimum-Version: 6.0`.
- [ ] Utworzyc minimalny Python package z CLI `ai-usage-widgetd --once` zwracajacym mockowany JSON.
- [ ] Dodac pytest dla `--once`, sprawdzajacy stabilny JSON i statusy `missing_auth` bez sekretow.
- [ ] Dodac skrypty install/uninstall uzywajace `kpackagetool6 -t Plasma/Applet`.
- [ ] Zweryfikowac: `pytest`, `ai-usage-widgetd --once`, `kpackagetool6 -t Plasma/Applet -i plasmoid/package` na maszynie KDE.

### Task 2: Data Contract I Local State

Files:

- Create: `daemon/ai_usage_widgetd/models.py`
- Create: `daemon/ai_usage_widgetd/state.py`
- Create: `daemon/ai_usage_widgetd/config.py`
- Create: `tests/daemon/test_models.py`
- Create: `tests/daemon/test_state.py`
- Create: `tests/daemon/test_config_permissions.py`

- [ ] Zdefiniowac provider result z polami `source`, `confidence`, `unit`, `updated_at`, `error_code`, `explanation`.
- [ ] Dodac walidacje, ze wynik `unavailable` nie wymaga `usage_percent`.
- [ ] Dodac local state w `~/.local/state/ai-usage-widget/state.json`.
- [ ] Dodac config w `~/.config/ai-usage-widget/config.toml`.
- [ ] Dodac walidacje permisji sekretow `0600`, bez tworzenia prawdziwych sekretow w testach.
- [ ] Zweryfikowac: `pytest tests/daemon/test_models.py tests/daemon/test_state.py tests/daemon/test_config_permissions.py`.

### Task 3: Mocked Plasmoid UI

Files:

- Modify: `plasmoid/package/contents/ui/main.qml`
- Create: `plasmoid/package/contents/ui/ProviderCard.qml`
- Create: `plasmoid/package/contents/ui/UsageBar.qml`
- Create: `plasmoid/package/contents/ui/configGeneral.qml`
- Create: `plasmoid/package/contents/config/main.xml`
- Create: `plasmoid/package/contents/config/config.qml`
- Create: `docs/manual-smoke-checklist.md`

- [ ] Wyswietlic compactRepresentation z kolorem najgorszego provider status.
- [ ] Wyswietlic popup z trzema provider sections: Claude Code, Codex CLI, Gemini CLI.
- [ ] Pokazac `source` i `confidence` w UI, szczegolnie dla `estimate` i `unavailable`.
- [ ] Dodac przycisk manual refresh podlaczony najpierw do mocka.
- [ ] Dodac setting auto-refresh default 5 minut.
- [ ] Zweryfikowac: `plasmoidviewer -a plasmoid/package -l topedge -f horizontal` i checklist manualny.

### Task 4: Daemon Service Boundary

Files:

- Create: `daemon/ai_usage_widgetd/service.py`
- Create: `daemon/ai_usage_widgetd/provider_registry.py`
- Create: `daemon/ai_usage_widgetd/cache.py`
- Create: `tests/daemon/test_provider_registry.py`
- Create: `tests/daemon/test_cache.py`

- [ ] Dodac provider registry zwracajacy trzy adaptery w stalej kolejnosci.
- [ ] Dodac cache z `updated_at`, TTL i fallbackiem do ostatniego znanego wyniku.
- [ ] Dodac backoff/jitter dla zdalnych providerow, ale nie wykonywac realnych calli w testach.
- [ ] Zdecydowac w implementacji czy MVP uzywa D-Bus czy lokalnego JSON/HTTP prototypu, zapisujac tradeoff w docs.
- [ ] Zweryfikowac: `pytest tests/daemon/test_provider_registry.py tests/daemon/test_cache.py`.

### Task 5: Provider Adapters Z Mockami

Files:

- Create: `daemon/ai_usage_widgetd/providers/claude_code.py`
- Create: `daemon/ai_usage_widgetd/providers/codex_cli.py`
- Create: `daemon/ai_usage_widgetd/providers/gemini_cli.py`
- Create: `tests/daemon/providers/test_claude_code.py`
- Create: `tests/daemon/providers/test_codex_cli.py`
- Create: `tests/daemon/providers/test_gemini_cli.py`
- Create: `tests/fixtures/claude/`
- Create: `tests/fixtures/codex/`
- Create: `tests/fixtures/gemini/`

- [ ] Provider Claude Code: testy najpierw dla missing install, missing auth, mock `/usage`, mock JSONL estimate i `unavailable` official quota.
- [ ] Provider Codex CLI: testy najpierw dla missing install, missing auth, mock `/status`, local logs estimate i rozdzielenia API billing od subscription quota.
- [ ] Provider Gemini CLI: testy najpierw dla missing install, missing auth, mock `/stats model`, OAuth/API key/Vertex detection i unavailable per-key remaining endpoint.
- [ ] Zablokowac logowanie tokenow, cookies i raw CLI credential values.
- [ ] Zweryfikowac: `pytest tests/daemon/providers`.

### Task 6: Browser Profile Detection

Files:

- Create: `daemon/ai_usage_widgetd/browser_profiles.py`
- Create: `daemon/ai_usage_widgetd/desktop_entries.py`
- Create: `tests/daemon/test_browser_profiles.py`
- Create: `tests/daemon/test_desktop_entries.py`
- Create: `tests/fixtures/browser_profiles/`

- [ ] Testy najpierw dla system Chrome, Flatpak Chrome, custom `chrome-priv`, Chromium, Brave i Firefox.
- [ ] Testy najpierw dla `.desktop` z `flatpak run`, `--user-data-dir`, `--profile-directory`, `Name`, `Icon`, `StartupWMClass`.
- [ ] Nie wykonywac wrapper scripts; parsowac tylko statycznie i oznaczac ambiguity.
- [ ] Zwracac konkretne profile z `install_type`, `display_name`, `profile_dir`, `user_data_dir`, `icon`, `readiness`.
- [ ] Zweryfikowac: `pytest tests/daemon/test_browser_profiles.py tests/daemon/test_desktop_entries.py`.

### Task 7: Plasmoid-Daemon Integration

Files:

- Modify: `plasmoid/package/contents/ui/main.qml`
- Modify: `daemon/ai_usage_widgetd/service.py`
- Create: `tests/daemon/test_service_contract.py`
- Create: `docs/ipc.md`

- [ ] Zdefiniowac wersjonowany kontrakt Plasmoid-daemon.
- [ ] UI ma pokazac `daemon_missing`, `daemon_too_old`, `provider_error` i cached stale data.
- [ ] Manual refresh wywoluje daemon i aktualizuje UI.
- [ ] Auto-refresh co 5 minut uzywa cache i nie powoduje agresywnego pollingu zdalnych API.
- [ ] Zweryfikowac: pytest kontraktu plus manualny `plasmoidviewer`.

### Task 8: Packaging I Local Install

Files:

- Modify: `scripts/install-local.sh`
- Modify: `scripts/uninstall-local.sh`
- Create: `packaging/systemd/ai-usage-widgetd.service`
- Create: `packaging/dbus/org.mateuszruszkowski.AIUsageWidget.service`
- Create: `docs/install.md`

- [ ] Instalacja lokalna instaluje Plasmoid i daemon bez kasowania user configu.
- [ ] Uninstall usuwa Plasmoid i service, ale nie kasuje `~/.config/ai-usage-widget/` bez trybu purge.
- [ ] D-Bus/systemd service ma bezpieczne sciezki i nie loguje sekretow.
- [ ] Zweryfikowac install/update/remove na KDE Plasma 6.

### Task 9: Release Verification

Files:

- Modify: `docs/manual-smoke-checklist.md`
- Modify: `docs/install.md`
- Create: `docs/release-notes.md`

- [ ] Uruchomic pelne testy jednostkowe.
- [ ] Uruchomic daemon `--once` bez sekretow i potwierdzic sensowne `missing_auth` / `unavailable`.
- [ ] Uruchomic widget w realnym KDE Plasma 6 Wayland.
- [ ] Zweryfikowac wykrywanie realnych profili Chrome/Firefox bez logowania sekretow.
- [ ] Zrobic screenshot panelu i popupu przed release.

### Checkpoint 0: Research Zamkniety

Kryteria akceptacji:

- `docs/research.md` odpowiada na 7 pytan z `PROMPT.md`,
- architektura hybrid jest potwierdzona,
- plan rozroznia official API/cloud data, local CLI data, local logs estimate i unavailable subscription quota,
- lokalne katalogi Claude Code, Codex CLI i Gemini CLI sa opisane bez ujawniania sekretow,
- `glm-plan-usage` jest opisany jako Z.ai/ZHIPU-specific wzorzec, nie jako adapter Anthropic,
- Browser Profile Detection jest w MVP architecture, a Browser Sync/cookies jest Labs.

### Checkpoint 1: Szkielet Repo I Narzedzia

Kryteria akceptacji:

- struktura katalogow: `plasmoid/`, `daemon/`, `tests/`, `docs/`, `scripts/`,
- Python daemon ma `pyproject.toml`, lint/test setup i prosty CLI `ai-usage-widgetd --once`,
- plasmoid ma minimalne `metadata.json`, `contents/ui/main.qml`, config i mockowane dane,
- instalacja lokalna dziala przez skrypt `scripts/install-local.sh`.

### Checkpoint 2: Model Danych I Local State

Kryteria akceptacji:

- daemon zwraca stabilny JSON dla QML,
- kazdy provider result ma `source`, `confidence`, `updated_at`, `error_code` i `explanation`,
- UI potrafi pokazac `unavailable` bez udawania procentu usage,
- local state jest w `~/.local/state/ai-usage-widget/state.json`,
- konfiguracja jest w `~/.config/ai-usage-widget/config.toml`,
- sekrety sa w `~/.config/ai-usage-widget/secrets.toml` albo w KWallet/libsecret,
- permisje sekretow sa walidowane jako `0600`.

### Checkpoint 3: Provider Claude Code

Kryteria akceptacji:

- adapter ma testy z mockowanymi plikami i mockowanym CLI output,
- wykrywa status instalacji Claude Code,
- odroznia brak auth od braku danych usage,
- obsluguje `/usage` jako `local_cli`, jesli da sie go bezpiecznie parsowac,
- obsluguje lokalne JSONL z `~/.claude/projects/` jako `local_logs` / `estimate`,
- pokazuje 5h block jako `estimate`, jesli pochodzi z logow,
- nie deklaruje official Pro/Max remaining quota, jesli brak udokumentowanego endpointu,
- w braku danych pokazuje `unavailable` z jasna etykieta.

### Checkpoint 4: Provider Codex CLI

Kryteria akceptacji:

- adapter ma testy z mockowanym HTTP/CLI,
- wykrywa lokalny config Codex/OpenAI,
- traktuje `~/.codex/auth.json` jako sekret i nigdy nie loguje tokenow,
- obsluguje `/status` jako `local_cli`, jesli da sie go bezpiecznie parsowac,
- obsluguje lokalne sesje/logi jako `local_logs` / `estimate`,
- rozroznia plan/subscription od API billing,
- nie myli OpenAI API spend z limitami ChatGPT/Codex CLI.

### Checkpoint 5: Provider Gemini CLI

Kryteria akceptacji:

- adapter ma testy z mockowanym HTTP/CLI,
- wykrywa lokalny config Gemini CLI,
- traktuje `~/.gemini/oauth_creds.json`, `.env` i env vars jako sekrety,
- obsluguje `/stats model` jako `local_cli`, jesli da sie go bezpiecznie parsowac,
- rozroznia Google AI Studio API key, OAuth i Vertex AI, jesli wystepuja,
- jasno komunikuje brak prostego oficjalnego per-key remaining quota endpointu.

### Checkpoint 6: Browser Profile Detection I Labs Browser Sync

Kryteria akceptacji:

- testy pokrywaja system Chrome, Flatpak Chrome, custom `--user-data-dir`, `--profile-directory`, Brave, Chromium i Firefox,
- wykrywa `Chrome PRIV` z `.desktop` i wrappera `~/.local/bin/chrome-priv`,
- pokazuje osobna ikone profilu, jesli `Icon=` wskazuje plik lub nazwe ikony,
- nie pomija Flatpak Chrome tylko dlatego, ze istnieje systemowy Chrome,
- UI pozwala wybrac konkretny profil, nie tylko przegladarke,
- cookie access jest opcjonalny, read-only, przez kopie tymczasowa owner-only,
- zadne cookie values, session IDs ani tokeny nie trafiaja do logow,
- Browser Sync jest oznaczony jako Labs i nie blokuje MVP bez cookies.

### Checkpoint 7: Plasmoid UI

Kryteria akceptacji:

- kompaktowy widok w panelu pokazuje laczny status lub najgorszy kolor,
- popup pokazuje trzy sekcje: Claude Code, Codex CLI, Gemini CLI,
- kazda sekcja ma pasek zuzycia, reset, plan/limit i status auth,
- manual refresh dziala,
- auto-refresh ma default 5 minut i jest konfigurowalny,
- UI jest czytelne na panelu dolnym i bocznym.

### Checkpoint 8: Packaging I Instalacja

Kryteria akceptacji:

- lokalna instalacja plasmoidu dziala przez `kpackagetool6`,
- daemon moze dzialac jako D-Bus session service albo `systemd --user` service,
- Plasmoid i daemon maja jawna wersje protokolu/API,
- uninstall usuwa plasmoid i service bez kasowania user configu,
- release moze byc dostarczony przez GitHub Releases,
- KDE Store jest przygotowane jako naturalny kanal dla plasmoidu,
- COPR/RPM zostaje rekomendowana sciezka dla wygodnej dystrybucji hybrydy po MVP,
- Flathub nie jest primary channel dla Plasmoid + daemon.

### Checkpoint 9: Weryfikacja Przed Release

Kryteria akceptacji:

- testy jednostkowe przechodza,
- daemon `--once` dziala bez sekretow i pokazuje sensowne statusy `missing_auth`,
- widget uruchamia sie w realnym KDE Plasma 6 na Wayland,
- realne profile Chrome/Firefox sa wykrywane bez logowania sekretow,
- screenshot pokazuje panel i popup,
- README zawiera instalacje, konfiguracje, security model i znane ograniczenia.

## Test Strategy

Testy automatyczne:

- pytest dla adapterow providerow,
- mockowane HTTP dla oficjalnych API,
- mockowane katalogi configow CLI,
- mockowane `Local State`, `.desktop`, wrappery shell i bazy cookies SQLite,
- testy permisji dla `secrets.toml`,
- testy redakcji logow.

Testy manualne:

- install plasmoid,
- add to panel,
- open popup,
- open settings,
- select browser profile,
- refresh now,
- simulate missing auth,
- simulate provider error,
- uninstall.

## Ryzyka

1. Providerzy moga nie miec oficjalnego API usage dla subskrypcji CLI.
2. Browser Sync moze polegac na nieudokumentowanych endpointach i cookies.
3. Chrome Safe Storage rozni sie miedzy KWallet, libsecret, Flatpak i system Chrome.
4. Plasmoid z daemonem jest bardziej zlozony w instalacji niz QML-only.
5. Dokladnosc usage moze byc rozna per provider, wiec UI musi rozrozniac exact vs estimated.

## Decyzja Na Teraz

Kontynuujemy w kierunku: Python daemon plus QML Plasmoid, MVP subscription-first, z Browser Profile Detection jako osobnym mocnym modulowym elementem.

`docs/research.md` jest domkniete. Nastepny krok implementacyjny to szkielet repo, kontrakt danych i mockowany Plasmoid. Providerzy startuja dopiero w TDD, z mockowanym CLI/HTTP i bez obietnicy oficjalnego remaining quota, jesli vendor go nie udokumentowal.
