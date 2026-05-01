# Research: AI Subscription Usage Widget

Status: Research Phase complete, bez implementacji providerow.
Data: 2026-05-01.

## Zrodla i zakres rekonesansu

Uzyto oficjalnej dokumentacji KDE Plasma, Claude Code, OpenAI Codex, OpenAI API, Gemini CLI, lokalnego rekonesansu metadanych katalogow CLI oraz wnioskow z `docs/plan.md`. Nie czytano wartosci tokenow, cookies, historii prywatnej ani sekretow.

Zrodla glowne:

- KDE Plasma widget docs: https://develop.kde.org/docs/plasma/widget/
- KDE Plasma widget setup: https://develop.kde.org/docs/plasma/widget/setup/
- KDE Plasma widget testing: https://develop.kde.org/docs/plasma/widget/testing/
- KDE D-Bus autostart services: https://develop.kde.org/docs/features/d-bus/dbus_autostart_services/
- Claude Code costs and `/usage`: https://docs.anthropic.com/en/docs/claude-code/costs
- Claude Code settings: https://docs.anthropic.com/en/docs/claude-code/settings
- OpenAI Codex auth: https://developers.openai.com/codex/auth
- OpenAI Codex pricing and limits: https://developers.openai.com/codex/pricing
- OpenAI Admin Usage API: https://platform.openai.com/docs/api-reference/usage
- Gemini CLI auth: https://www.geminicli.com/docs/get-started/authentication
- Gemini CLI settings: https://www.geminicli.com/docs/cli/settings/
- Gemini CLI quotas/pricing: https://www.geminicli.com/docs/resources/quota-and-pricing/
- ccusage: https://github.com/ryoppippi/ccusage

Lokalny, bezpieczny rekonesans metadanych potwierdzil:

- Claude Code ma katalog `~/.claude/` z `settings.json`, `.credentials.json`, `projects/`, `plugins/`, `telemetry/` i innymi katalogami runtime.
- Codex CLI ma katalog `~/.codex/` z `auth.json`, `config.toml`, `sessions/`, `state/`, logami i cache.
- Gemini CLI ma katalog `~/.gemini/` z `settings.json`, `oauth_creds.json` i `google_accounts.json`; `~/.config/gemini` nie istnieje na tej maszynie.
- Plugin `glm-plan-usage` jest zainstalowany pod `~/.claude/plugins/cache/zai-coding-plugins/glm-plan-usage/0.0.1/`.

## Executive Summary

Rekomendacja architektoniczna pozostaje: hybrid, czyli QML Plasmoid jako natywny frontend panelowy oraz lokalny Python daemon jako backend zbierajacy dane. QML-only jest najprostsze do pierwszego hello-world i UI mocka, ale nie jest dobrym miejscem na auth, retry, cache, parsowanie plikow CLI, bezpieczne logowanie i testowalne adaptery providerow.

Najwazniejszy wynik researchu: dla subskrypcji Claude Code, Codex CLI i Gemini CLI nie ma jednego stabilnego, publicznego, oficjalnego API typu `remaining usage / reset_at` dla wszystkich providerow. MVP musi jawnie rozrozniac dane `official_api`, `local_cli`, `local_logs`, `browser_sync_labs`, `estimate` i `unavailable`. UI nie moze udawac precyzji.

Browser Profile Detection jest realna przewaga produktu, ale Browser Sync/cookies powinny byc opcjonalne i oznaczone jako Labs. Sam detektor profili, w tym Chrome Flatpak, custom `.desktop`, `--user-data-dir`, `--profile-directory` i ikony typu `Chrome PRIV`, warto zaprojektowac od poczatku jako osobny modul z testami.

## 1. Format widgetu KDE Plasma 6

Opcje:

- Plasmoid QML + JavaScript instalowany przez `kpackagetool6`.
- Standalone Qt/PySide6 systray app.
- Hybrid: QML Plasmoid + lokalny daemon Python/Go.

Wnioski:

- Najbardziej natywnym formatem dla widgetu panelowego Plasma 6 jest Plasmoid. KDE docs opisuja strukture `metadata.json` + `contents/ui/main.qml`, `KPackageStructure: Plasma/Applet` i `X-Plasma-API-Minimum-Version: 6.0`.
- Plasmoid uruchamia sie w Plasma Shell, wiec jest najbardziej naturalny na Wayland i zachowuje sie jak standardowy widget panelu, z `compactRepresentation` oraz popupem w `fullRepresentation`.
- Standalone PySide6/Qt6 systray app bylby latwiejszy dla logiki Python, ale nie jest widgetem Plasma. UX zalezy od system tray/status notifier, a publikacja jako widget KDE jest mniej naturalna.
- Hybrid jest najlepsza architektura produktu: QML renderuje panel i popup, daemon robi provider polling, parsowanie lokalnych plikow, cache, logi, auth, retry i bezpieczenstwo.
- Najprostsza sciezka nauki dla nowicjusza KDE: zaczac od minimalnego QML Plasmoid z mockowanym JSON, ale docelowo nie przenosic integracji providerow do QML.

Decyzja:

- MVP techniczny: hybrid QML Plasmoid + Python daemon.
- Pierwszy checkpoint implementacyjny moze miec Plasmoid z mockowanymi danymi, zanim daemon bedzie gotowy.
- IPC: preferowac D-Bus session service lub prosty lokalny endpoint tylko na czas prototypu. D-Bus lepiej pasuje do KDE i moze miec activation przez `.service`.

## 2. Claude Code: zrodlo danych o limitach

Co daje `/usage`:

- Dokumentacja Claude Code mowi, ze `/usage` pokazuje szczegolowe token usage dla aktualnej sesji.
- Sekcja `Session block` pokazuje API token usage i lokalnie estymowany koszt.
- Dla uzytkownikow Pro/Max koszt dolarowy nie jest miarodajny dla billingow subskrypcyjnych, bo usage jest wliczony w subskrypcje.
- Subskrybenci widza na tym samym ekranie plan usage bars i activity stats.

Oficjalne API:

- Anthropic Console i workspace reports sa autorytatywne dla API billing/cost.
- Nie znaleziono publicznie udokumentowanego endpointu, ktory zwraca pozostaly limit Claude Pro/Max, 5h window, weekly limit i reset time dla Claude Code jako subskrypcji.
- Admin/API usage nie jest rownoznaczne z Claude.ai Pro/Max subscription quota.

Lokalne pliki:

- Dokumentacja wskazuje `~/.claude/settings.json`, projektowe `.claude/settings.json`, `.claude/settings.local.json` oraz `~/.claude.json` jako miejsca konfiguracji i stanu.
- Lokalnie istnieje `~/.claude/` z `projects/`, `telemetry/`, `settings.json`, `.credentials.json`, `plugins/` i runtime cache. Nie czytano wartosci credentiali.
- Narzedzia typu `ccusage` analizuja lokalne JSONL z `~/.claude/projects/` i potrafia liczyc dzienne, miesieczne, sesyjne usage oraz 5-godzinne bloki. To jest estymacja z logow, nie oficjalne remaining quota.

`glm-plan-usage`:

- Lokalny plugin `glm-plan-usage` nie jest uniwersalna wskazowka dla Anthropic Claude Pro/Max.
- Skrypt czyta `ANTHROPIC_BASE_URL` i `ANTHROPIC_AUTH_TOKEN`, ale obsluguje Z.ai/ZHIPU endpoints: `/api/monitor/usage/model-usage`, `/api/monitor/usage/tool-usage`, `/api/monitor/usage/quota/limit`.
- Przydatny wzorzec: provider-specific adapter moze pytac endpointy quota, jesli vendor je oficjalnie udostepnia. Nie nalezy przenosic tych URL-i do Anthropic.

Klasyfikacja danych dla Claude:

- `local_cli`: `/usage`, jesli da sie bezpiecznie i powtarzalnie wywolac/parsowac bez interakcji.
- `local_logs_estimate`: JSONL z `~/.claude/projects/`, podobnie jak ccusage.
- `official_api`: API billing/cost dla kont API, nie subskrypcyjny Pro/Max remaining usage.
- `unavailable`: oficjalny endpoint remaining quota/reset dla Claude Pro/Max, dopoki vendor go nie udokumentuje.

## 3. OpenAI / Codex CLI: usage API

Codex auth i lokalny config:

- Codex CLI wspiera logowanie przez ChatGPT oraz API key.
- `CODEX_HOME` domyslnie wskazuje `~/.codex`.
- Dokumentacja mowi, ze config jest w `~/.codex/config.toml`, a cached login w `~/.codex/auth.json` albo OS credential store.
- Lokalnie istnieje `~/.codex/auth.json` i `~/.codex/config.toml`. Nie czytano wartosci tokenow.

Limity Codex CLI:

- Codex jest wlaczony w plany ChatGPT Free/Go/Plus/Pro/Business/Edu/Enterprise.
- Limity dla local messages/cloud tasks/code reviews sa zalezne od planu, modelu i 5-godzinnego okna. Dokumentacja wspomina tez dodatkowe weekly limits.
- `/status` w aktywnej sesji Codex CLI pokazuje remaining limits.
- Dashboard usage jest pod `https://chatgpt.com/codex/settings/usage`.

OpenAI Usage API:

- OpenAI Admin Usage API ma endpointy organizacyjne, np. `GET /organization/usage/completions` oraz `GET /organization/costs`.
- Te endpointy mierza API/platform usage, nie remaining quota lokalnych wiadomosci Codex w planie ChatGPT.
- API key mode w Codex jest usage-based i rozlicza sie przez OpenAI Platform. ChatGPT login mode korzysta z subskrypcji/credits ChatGPT.

Separate quotas:

- Tak, Codex subscription quotas sa osobnym produktem od OpenAI API billing.
- Nie znaleziono publicznego, udokumentowanego endpointu Codex CLI quota API dla pozostalych local messages/window reset.
- Enterprise/Edu maja audit/usage monitoring przez Compliance API dla Codex tasks, ale to nie jest prosty consumer endpoint dla lokalnego widgetu.

Klasyfikacja danych dla Codex:

- `local_cli`: `/status`, jesli da sie bezpiecznie odczytac aktywna sesje lub uruchomic non-interactively.
- `local_logs_estimate`: `@ccusage/codex` analizuje lokalne sesje Codex, podobnie do ccusage.
- `official_api`: OpenAI Admin usage/costs dla API organization.
- `unavailable`: oficjalne remaining quota/reset dla Codex ChatGPT subscription poza UI/dashboardem.

## 4. Gemini CLI: usage API

Auth i lokalny config:

- Gemini CLI wspiera Sign in with Google, `GEMINI_API_KEY` z AI Studio oraz Vertex AI przez ADC/service account/Google Cloud API key.
- User settings sa w `~/.gemini/settings.json`; workspace settings w `<project>/.gemini/settings.json`.
- `.gemini/.env` moze byc automatycznie ladowany dla env vars.
- Lokalnie istnieje `~/.gemini/settings.json`, `~/.gemini/oauth_creds.json` i `~/.gemini/google_accounts.json`. Nie czytano wartosci.

Limity i usage:

- Gemini CLI publikuje limity dzienne zalezne od auth/subskrypcji, np. Google account, Google AI Pro/Ultra, Gemini API key, Vertex AI, Workspace/Code Assist.
- `/stats model` pokazuje snapshot token usage aktualnej sesji oraz informacje o limitach dla aktualnej quota.
- Podsumowanie model usage pojawia sie tez na koncu sesji.

API usage/quota:

- Dla Gemini API key nie znaleziono prostego oficjalnego endpointu `remaining per key` przeznaczonego dla desktopowego widgetu.
- Dla Vertex/Google Cloud istnieja Service Usage, Cloud Monitoring, Cloud Billing i quota/metrics surfaces, ale sa projektowe/uslugowe, zwykle bardziej administracyjne i nie zawsze mapuja sie 1:1 na pojedynczy lokalny klucz lub subskrypcje CLI.
- Google AI Studio / Gemini API rate limits sa udokumentowane jako limity per tier/model, ale nie jako latwy per-key remaining endpoint.

Klasyfikacja danych dla Gemini:

- `local_cli`: `/stats model`, jesli da sie parsowac bez interakcji.
- `official_cloud`: Google Cloud metrics/quota/cost dla Vertex/API projects.
- `estimate`: lokalna telemetria/token counters, jesli wlaczone i dostepne.
- `unavailable`: prosty official per-key remaining quota endpoint dla AI Studio API key i consumer subscription CLI.

## 5. Auth flow per zrodlo

Claude Code:

- Auth jest CLI-managed; lokalne credentiale i session state sa wrazliwe.
- API billing wymaga API/Admin/API workspace credentials, ale nie daje automatycznie Pro/Max subscription usage.
- Widget nie powinien kopiowac tokenow z Claude Code do wlasnego configu, jesli wystarczy parsowanie lokalnych logow lub outputu CLI.

Codex CLI:

- ChatGPT login uzywa OAuth/browser/device flow i cache w `~/.codex/auth.json` lub keyring.
- API key login uzywa OpenAI Platform API key i dotyczy usage-based API billing.
- `~/.codex/auth.json` moze zawierac access/refresh tokens, wiec traktowac jak sekret.

Gemini CLI:

- Google login cache jest CLI-managed w `~/.gemini/`.
- API key moze byc w `GEMINI_API_KEY`, `GOOGLE_API_KEY` lub `.gemini/.env`.
- Vertex AI moze korzystac z ADC, `GOOGLE_APPLICATION_CREDENTIALS`, `GOOGLE_CLOUD_PROJECT` i `GOOGLE_CLOUD_LOCATION`.

Rate limit i refresh:

- Default auto-refresh co 5 minut jest bezpieczny dla lokalnego parsowania plikow i cache.
- Dla zdalnych API uzyc cache, exponential backoff, jitter, obslugi `429`, timeoutow i ostatniego znanego wyniku.
- Nie odpytywac nieudokumentowanych endpoints co 5 minut jako core MVP.
- Usage/billing endpoints moga byc opoznione, wiec UI powinno pokazywac `updated_at`, `source` i `confidence`.

Wymagane pola modelu danych:

- `source`: `official_api`, `official_cloud`, `local_cli`, `local_logs`, `browser_sync_labs`, `manual`, `unavailable`.
- `confidence`: `exact`, `reported`, `estimate`, `unknown`.
- `unit`: `messages`, `requests`, `tokens`, `credits`, `cost_usd`, `percent`, `unknown`.
- `notes` albo `explanation`: krotkie wyjasnienie ograniczen dla UI.

## 6. Publikacja paczki

KDE Store / store.kde.org:

- Najbardziej naturalny kanal dla czystego Plasmoidu.
- Dobra integracja z Plasma `Get New Widgets`.
- Slaby kanal do zarzadzania zaleznosciami daemona, systemd user service i binarkami Python/Go.

GitHub Releases:

- Dobry kanal kanoniczny dla upstream release, z zipem plasmoidu, tarballem, checksumami i skryptami instalacji.
- Nie daje automatycznego update bez dodatkowego mechanizmu.

Flathub:

- Dobry dla standalone Qt app.
- Slaby primary channel dla hostowego Plasmoidu + daemon, bo sandbox Flatpak i integracja z Plasma Shell komplikuja instalacje widgetu na hoście.

COPR/RPM:

- Najlepsze dla Fedora/KDE, jesli projekt ma daemon, systemd user service, zaleznosci Python i pliki D-Bus.
- Wymaga utrzymania paczki, ale daje najczystsza instalacje/update/uninstall przez package manager.

Standard praktyczny dla Plasma widget w 2026:

- Dla Plasmoid-only: KDE Store + GitHub Releases.
- Dla hybrid: GitHub Releases jako upstream, KDE Store tylko dla czesci Plasmoid lub prostego bundle, COPR/RPM jako najlepsza sciezka Fedora po MVP.
- Flathub zostawic tylko dla ewentualnej standalone app, nie dla MVP Plasmoid.

## 7. Instalacja, deinstalacja i update

Local dev/install:

- Instalacja Plasmoidu: `kpackagetool6 -t Plasma/Applet -i plasmoid/package`.
- Update Plasmoidu: `kpackagetool6 -t Plasma/Applet -u plasmoid/package`.
- Usuniecie Plasmoidu: `kpackagetool6 -t Plasma/Applet -r <plugin.id>`.
- Testy UI: `plasmoidviewer -a package -l topedge -f horizontal`, `plasmawindowed <plugin.id>`, finalnie add-to-panel.

Hybrid install:

- Plasmoid instalowany przez `kpackagetool6`.
- Daemon instalowany jako user binary/service, najlepiej przez RPM/COPR po MVP.
- D-Bus session activation jest preferowanym kierunkiem dla IPC, bo daemon moze startowac na zadanie, gdy Plasmoid wykona call.
- Alternatywa MVP/prototyp: systemd user service i lokalny endpoint/JSON cache, ale trzeba jawnie pilnowac uprawnien i protocol version.

Uninstall:

- Usunac widget z panelu.
- `kpackagetool6 -t Plasma/Applet -r <plugin.id>`.
- Zatrzymac/wylaczyc user service lub odinstalowac paczke RPM.
- Domyslnie nie kasowac `~/.config/ai-usage-widget/` ani `~/.local/state/ai-usage-widget/`; dodac osobny `purge`.

Auto-update:

- KDE Store moze obslugiwac update dla samego Plasmoidu w ekosystemie Get New Widgets.
- GitHub Releases wymaga recznego update albo skryptu `install/update`.
- RPM/COPR daje najlepszy update dla hybrydy przez package manager.
- Nie planowac w MVP wlasnego auto-updatera, bo to zwieksza surface security.

## Browser Profile Detection jako przewaga

Wnioski z `docs/plan.md` sa istotne dla zakresu, bo obecny `plasma-ai-usage-monitor` ma luke w Browser Sync:

- najpierw sprawdza `~/.config/google-chrome`, a dopiero potem Flatpak Chrome,
- jesli systemowy Chrome istnieje, Flatpak Chrome moze zostac pominiety,
- nie wykrywa custom `.desktop`,
- nie wykrywa custom `--user-data-dir`, np. `chrome-priv`,
- nie mapuje osobnych ikon profili z `Icon=`, np. `Chrome PRIV`.

Lokalne odkrycia z planu:

- system Chrome: `~/.config/google-chrome/Default`, bez cookies Claude/ChatGPT,
- Flatpak Chrome: `~/.var/app/com.google.Chrome/config/google-chrome/Default`, `Profile 1`, `Profile 2`,
- custom Chrome PRIV: `~/.var/app/com.google.Chrome/config/chrome-priv/Default`, z cookies Claude/ChatGPT,
- launcher `chrome-priv.desktop` z osobna ikona `chrome-priv.png`,
- launcher `chrome-homedica.desktop` z osobna ikona `chrome-homedica.png`, ale katalog `chrome-homedica` jeszcze nie istnieje.

Wymaganie projektowe:

- Detektor ma zwracac konkretne profile, nie tylko nazwe przegladarki.
- Skanowac system i Flatpak dla Chrome/Chromium/Brave/Firefox.
- Skanowac `.desktop` w `~/.local/share/applications`, `/usr/share/applications`, Flatpak exports.
- Parsowac `Exec`, `Name`, `Icon`, `StartupWMClass`, `flatpak run`, `--user-data-dir`, `--profile-directory`, Firefox `-P` i `--profile`.
- Wrappery/skrypty traktowac ostroznie: nie wykonywac, tylko opcjonalnie parsowac proste statyczne argumenty.
- Cookie DB czytac tylko jako opcjonalne Labs, read-only, przez kopie tymczasowa owner-only, bez logowania wartosci cookies.

Decyzja scope:

- Browser Profile Detection jako modul warto uwzglednic w architekturze MVP.
- Browser Sync wykorzystujacy cookies ma byc Labs/experimental i nie moze blokowac podstawowego MVP.
- Pierwsza wersja powinna wykrywac profile i pozwolic uzytkownikowi wybrac profil, ale nie obiecywac automatycznego auth recovery przez cookies.

## Konsekwencje dla MVP

MVP nie powinno obiecywac jednakowego, dokladnego procentu wykorzystania dla wszystkich providerow. Zamiast tego:

- Claude Code: pokazac auth/status, dane z `/usage` lub local JSONL, 5h block jako estymacje, a official subscription remaining oznaczyc jako niedostepne, jesli nie ma machine-readable zrodla.
- Codex CLI: pokazac auth/status, `/status` jesli mozliwe, local logs estimate, a OpenAI API usage tylko jako API billing, nie jako Codex subscription limit.
- Gemini CLI: pokazac auth/status, `/stats model` jesli mozliwe, dzienne limity z dokumentacji/subskrypcji jako context, a per-key remaining API oznaczyc jako niedostepne, jesli brak oficjalnego endpointu.
- Wszystkie providery: kazdy wynik musi miec `source`, `confidence`, `updated_at`, `error` i krotkie wyjasnienie.

## Otwarte ryzyka

- Providerzy moga zmienic format CLI output `/usage`, `/status`, `/stats model`.
- CLI slash commands moga byc trudne do wywolania bez interaktywnej sesji.
- Local JSONL/token logs daja usage estimate, ale nie musza pokrywac sie z entitlement remaining.
- Browser Sync przez cookies/web endpoints moze przestac dzialac i ma wieksze ryzyko security/maintenance.
- Hybrid packaging jest trudniejszy niz Plasmoid-only, szczegolnie poza Fedora/KDE.
- KDE Store nie rozwiazuje instalacji daemona; COPR/RPM bedzie potrzebny dla wygodnej dystrybucji hybrydy.
