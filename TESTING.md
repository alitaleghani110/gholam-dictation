# Validation — v0.2.0 release candidate

| Test | Result |
|---|---|
| Automated Windows core, hotkey, catalogue, selection persistence, shared cache and guarded paste tests | 28/28 pass |
| Node bridge syntax and Python dependency environment | Pass |
| Runtime setup, four existing default artifacts copied only from verified local cache | Pass |
| GUI self-test, language-choice simulation, main panel, language dialog and hotkey screenshot review | Pass |
| English JFK and Persian Rhasspy public-sample regression tests | Pass |
| Download French/German shared bundle from official pinned HF revision, verify bytes/SHA-256, reuse with verify-only | Pass |
| Load French and German codes using the same verified bundle on one-second synthetic silence | Pass (not spoken-language accuracy test) |
| Non-chat destination, changed focus/held modifiers, no control-character input and Unicode SendInput dispatch | Pass |
| Protected clipboard marker ordering, fail-closed behavior and invalid text | 4 additional unit tests pass; actual synthetic Unicode copy and registered exclusion marker confirmed. Actual cloud synchronization/history behavior not separately exercised. |
| Real Unicode insertion into a separate synthetic Windows text field, mixed Latin/Persian characters | Pass; clipboard shortcut test did not deliver text in that scratch control, so direct Unicode insertion is used instead. Other applications remain untested. |

The official demo catalogue provides 94 distinct codes including variants and dialects, mapping to 37 model bundles. Model SHA-256 and byte sizes were acquired from the public Hugging Face tree API for revision `0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239`, then embedded in the local manifest. The existing pinned WASM and VAD were retained. Tests intentionally do not download all 37 bundles or claim verification of every language. Real microphone, elevated programs, web password fields and reboot behavior of this release candidate have not been tested. Terminal and recognized native password fields fall back to clipboard; custom fields cannot be reliably identified.

Source references: [TinyASR demo source](https://github.com/dkaraush/tinyasr/blob/main/web/index.html), [pinned model repository](https://huggingface.co/TelegramMessenger/TinyASR/tree/0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239/models). Local regression audio provenance remains as below.

# Historical validation record — 0.1.1

See the 0.2.0 release validation below. The following table is for the earlier release.

Tested on Windows x64, Python 3.11.9, Node.js 24.24.0, using a fresh project-specific virtual environment. The existing working dictation installation was left running and unchanged; the project preview never registers global hotkeys or opens the microphone.

| Check | Result |
|---|---|
| Setup script, dependency installation, pip check | Pass |
| Four official runtime artifact hashes and sizes from a verified local cache | Pass |
| Fresh download of all four upstream artifacts into a clean extracted source tree; repeat verify-only | Pass |
| Clean extracted source tree, 14 unit tests, UI self-test, Node syntax and both public model samples | Pass |
| Core unit tests | 14/14 pass |
| Preview UI self-test | Pass |
| Actual synthetic main panel and shortcut dialog screenshots, controls visible | Pass |
| Valid/duplicate/reserved keys, settings roundtrip, simulated success and rollback | Pass |
| Real Windows API conflict rejection, rollback, and available replacement | Pass |
| Node bridge syntax | Pass |
| GitHub Actions Windows checks, run 52783382438 | [Pass](https://github.com/alitaleghani110/gholam-dictation/actions/runs/52783382438) |
| Portable project's English public JFK clip | Expected phrase "ask not" returned |
| Portable project's Persian public Rhasspy welcome clip | Expected phrase "خوش آمدید" returned |

The initial installation reused already-downloaded official runtime artifacts. A subsequent clean extraction downloaded all four artifacts from their upstream URLs, verified size and SHA-256, repeated verification, and passed all 14 unit tests, UI self-test, Node syntax and the same public English and Persian smoke samples using the existing isolated Python environment. The Windows CI run successfully installed dependencies, checked package consistency, ran all unit tests and checked Node script syntax; CI did not download model artifacts. The two public samples test functionality, not accuracy or general speed. No live microphone, auto-paste into a real conversation, or Windows reboot was performed for this release candidate. The original deployed personal version was previously tested by its user, with tray and login launch separately verified via the startup shortcut.

Public sample provenance: the upstream whisper.cpp public JFK example and https://github.com/rhasspy/fa_kaldi-rhasspy welcome.wav. Samples are not distributed with this repository. Validation uses local synthetic data only in the automated test suite.
