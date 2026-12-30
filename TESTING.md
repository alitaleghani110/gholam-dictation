# Validation record — 0.1.1 release candidate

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
