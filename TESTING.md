# Validation record — 0.1.1 release candidate

Tested on Windows x64, Python 3.11.9, Node.js 24.24.0, using a fresh project-specific virtual environment. The existing working dictation installation was left running and unchanged; the project preview never registers global hotkeys or opens the microphone.

| Check | Result |
|---|---|
| Setup script, dependency installation, pip check | Pass |
| Four official runtime artifact hashes and sizes from a verified local cache | Pass |
| Core unit tests | 14/14 pass |
| Preview UI self-test | Pass |
| Actual synthetic main panel and shortcut dialog screenshots, controls visible | Pass |
| Valid/duplicate/reserved keys, settings roundtrip, simulated success and rollback | Pass |
| Real Windows API conflict rejection, rollback, and available replacement | Pass |
| Node bridge syntax | Pass |
| Portable project's English public JFK clip | Expected phrase "ask not" returned |
| Portable project's Persian public Rhasspy welcome clip | Expected phrase "خوش آمدید" returned |

The initial installation reused already-downloaded official runtime artifacts rather than repeating an external download. The artifact download path with network was not separately exercised in this portable project, and the remote GitHub Actions workflow has not yet run. The two public samples test functionality, not accuracy or general speed. No live microphone, auto-paste into a real conversation, or Windows reboot was performed for this release candidate. The original deployed personal version was previously tested by its user, with tray and login launch separately verified via the startup shortcut.

Public sample provenance: the upstream whisper.cpp public JFK example and https://github.com/rhasspy/fa_kaldi-rhasspy welcome.wav. Samples are not distributed with this repository. Validation uses local synthetic data only in the automated test suite.

