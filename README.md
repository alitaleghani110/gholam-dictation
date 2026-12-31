<p align="center"><img src="assets/banner.svg" alt="Gholam Suite — Speak. Track. Stay local." width="100%"></p>

## Linux source preview

A separate Linux entry point and user-level installer are now included. See [Linux installation](docs/LINUX.md) and [Codex integration](docs/CODEX-LINUX.md). Windows functionality and setup remain available. 18/18 Linux tests and X11 virtual-display GUI checks passed. Native Wayland, physical microphone and tray require target-device verification. See [test report](TESTING-LINUX.md).


<p align="center"><strong>Voice typing and project progress. One quiet, local desktop panel for Windows and Linux.</strong></p>
<p align="center"><a href="README.fa.md">فارسی</a> · <a href="#quick-start">Quick start</a> · <a href="docs/USER-GUIDE.md">User guide</a> · <a href="#privacy-and-safety">Privacy</a> · <a href="RELEASE_NOTES.md">Release notes</a></p>

**Gholam Suite** (formerly Gholam Dictation) brings local TinyASR voice typing and transparent local project progress into one collapsible desktop panel. It is an independent open-source utility, **not an official OpenAI, Telegram or ChatGPT integration**. The project is distributed as source, not a signed installer.

<p align="center"><img src="assets/preview.png" width="420" alt="Unified panel with synthetic example project data; recording disabled"> <img src="assets/help-en.png" width="420" alt="English in-app beginner help"></p>

## Features

| Dictation | Progress |
|---|---|
| Two language slots from 94 TinyASR language/script/dialect options; customizable global hotkeys | Active/waiting projects, measured progress or indeterminate state, action and expandable logs |
| Local recording and inference, overlapping 5-second file-processing chunks at 16 kHz, warm fallback | Collapsible archive; bilingual Persian/English status and report text, selected-language switch |
| Editable transcript, guarded Unicode insertion or optional protected Fast paste for long verified browser text | On/off tracking, cached local status reads, one global Reset with a supervised restart request |
| Recording/processing indicators, Stop and Cancel, 120-second recording limit | No invented percentages and no automatic execution of arbitrary jobs |

One tray icon, one process, one resizable semi-transparent panel, independent section collapse, persistent layout, and complete built-in Persian/English help.

## Quick start

**Prerequisites:** Windows x64, Python 3.11 x64, Node.js 24 on PATH, microphone permission, and Internet access for the initial dependency/model installation. Use a standard user account; administrator access is not required. The Windows .NET Framework x64 compiler and WPF UI Automation assemblies are required to build the included, project-owned focus helper.

1. Download/extract the source or clone this repository.
2. Open PowerShell in the repository directory, review the script, and run:

```powershell
.\setup.ps1
```

Setup creates an isolated virtual environment, installs pinned direct Python dependencies, downloads only the selected model bundles and shared runtime from pinned upstream sources, verifies sizes and SHA-256, compiles the local C# focus helper, then runs the unit and GUI checks. If Python 3.11 x64 is not the default, pass `-PythonExe` with its path. A previously verified artifact directory can be reused with `-RuntimeCache`.

3. Double-click `run.cmd`. To create shortcuts optionally:

```powershell
.\setup.ps1 -DesktopShortcut -AutoStart
```

**Upgrading from v0.2.0:** Close the old Dictation/Progress windows via their tray menu before launching Suite. Install in a new directory or update the source checkout. Your existing language and hotkey preferences are reused. After verifying Suite, disable only the old startup shortcuts if they exist; the setup script warns about legacy entries and does not delete them. The Suite singleton shares legacy mutexes to avoid duplicate instances.

## Your first dictation (Windows)

Click the intended editable text field first, then press the shortcut, speak, press it again, and review the result. Default hotkeys:

| Shortcut | Action |
|---|---|
| Ctrl+Alt+F7 | Show / hide the unified panel |
| Ctrl+Alt+F9 | Start / stop language slot 1 (Persian by default) |
| Ctrl+Alt+F10 | Start / stop language slot 2 (English by default) |

Use **Languages** to change the two slots and **Hotkeys** to alter the shortcuts. A failed download or occupied shortcut retains the previous selection. **Auto insert** is optional; **Fast paste** uses one guarded Ctrl+V for longer verified browser text. Uncheck Fast paste for direct Unicode insertion. If destination checks fail, the editable transcript remains available or is copied for manual paste. Nothing presses Enter or Send for you.

## Project tracking interface (Windows)

Progress reads local JSON status files in `progress/state/`. It does not read the private ChatGPT conversation or have a cloud command channel. An agent, script or human operator publishes **verified milestones**, actions and messages. For example:

```powershell
.\progress\Publish-Progress.ps1 -Id demo -Title 'پروژه آزمایشی' -TitleEn 'Example project' -Done 1 -Total 3 -Action 'آزمون' -ActionEn 'Testing' -Log 'مرحله اول تأیید شد' -LogEn 'First milestone verified'
```

Use measured Done/Total or a real Percent; omit both for unknown progress. Status values are running, waiting, complete, failed and paused. The local publisher writes atomically, retaining up to 60 logs per project. English and Persian UI packs are included; other selected language codes can be supplied through `-LanguageTextJson` and untranslated text stays marked as original. The tracking toggle stops automatic reading, not the underlying projects.

**Reset** re-reads all status files and, after one confirmation, queues a request for each active/waiting project. It never executes arbitrary commands, deletes history, resets fake percentages, or restarts archived work. An authorized coordinator must inspect the real job and safely resolve each request:

```powershell
.\progress\Reset-Requests.ps1
```

See [progress protocol](docs/PROGRESS-PROTOCOL.md) for request acknowledgement and resolution.

## Privacy and safety

Audio and text recognition run locally. The app captures microphone audio only when explicitly started, normally uses memory for streaming, and removes local temporary WAV files after fallback recognition. Forced termination can leave temporary files. Setup alone uses PyPI, the TinyASR model host and upstream WASM demo host; no paid API or remote inference is built into the app. On Windows, a local UI Automation helper checks browser editable-control identity without reading the text of the destination. It is not a guarantee that every custom control is safe. Avoid dictating credentials.

Direct Unicode insertion leaves the clipboard unchanged. Fast paste and manual/fallback copy use Windows' per-item history/sync exclusion format, verify clipboard state and preserve the destination check; they may replace existing clipboard content. Other local clipboard readers are not prevented from accessing the text. If exclusion or the destination guard fails, the app does not paste unsafe data. No automatic Enter or Send. No claim is made that every browser or app is compatible.

Project files and reset requests stay local. The progress panel does not run shell commands supplied by project data. See [SECURITY.md](SECURITY.md).

## Validation and release

- Local GUI: both sections, in-app Help, both guide languages, resize, independent collapse, scroll, tracking, archive, global reset and singleton startup.
- Fresh extracted source setup passed locally: 40 automated tests, complete GUI self-test, verified runtime cache, compiled focus helper, Node syntax, both real local speech samples and the portable status publisher. Core tests cover hotkeys, validation, focus, clipboard and local progress. See [TESTING.md](TESTING.md).
- Public Persian and English speech samples were processed locally during development; same file API with overlapping chunks produced identical transcripts to the existing offline baseline. Sample-specific timings are not guarantees.
- [Beginner guide (EN)](docs/USER-GUIDE.md) · [راهنمای مقدماتی فارسی](docs/USER-GUIDE.fa.md) · [Support](SUPPORT.md) · [Release notes](RELEASE_NOTES.md).

Gholam Suite source is Apache-2.0. [TinyASR](https://github.com/dkaraush/tinyasr) and [TelegramMessenger/TinyASR models](https://huggingface.co/TelegramMessenger/TinyASR) are separate upstream projects. See [LICENSE](LICENSE), [NOTICE](NOTICE), and [third-party notices](THIRD_PARTY_NOTICES.md). Model weights, WASM, recordings, bundled dependencies and compiled executables are excluded from this source distribution.
