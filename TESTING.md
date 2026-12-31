# Validation and testing

This is a source release candidate. Local validation was performed on Windows x64. A fresh extraction completed setup using Python 3.11 x64, Node 24.24, a new virtual environment, cached public wheels, and the original hash-verified model cache. All four pinned runtime artifacts passed exact-size/SHA-256 checks; the C# helper compiled successfully. All 40 automated tests and the full GUI self-test passed. All three Node bridge files passed syntax checks. The separately installed clean copy produced nonempty English and Persian transcripts from public sample fixtures and published a bilingual synthetic status successfully. No startup shortcuts were installed in the test copy. No new GitHub Actions run has been started for v0.3.0; the included workflow checks Windows dependency installation, local helper compilation, unit tests and Node syntax after publication.

- Existing 28 regression tests cover hotkeys, configuration, model catalogue and hash validation, local audio conversion, Unicode insertion and clipboard guards.
- New release tests cover local progress reading/caching, global reset request deduplication and archive protection, bilingual guide and verified editable-target checks, plus single-paste clipboard sequence protection. Actual GUI self-test covers collapsing sections, replacing them with Help in both languages and restoring the layout, progress and archive, tracking controls, reset, resize, opacity, transcript, focus, scroll and processing animation.
- Local development verified identical real speech output for the old file path and overlapping file path using existing public English and Persian samples (not bundled). On this computer a prior 11-second English sample took ~2.64 s after Stop with preload and ~1.25 s with overlap. A 1.4-second Persian sample took ~1.04 vs ~0.81 s. These limited measurements do not establish throughput, accuracy, or latency on other inputs/machines.
- Local previous installed version had user-confirmed actual ChatGPT direct input. Fast paste and browser focus protections are unit-tested; actual insertion may depend on the target app, Windows access and focus. No claim of universal compatibility or automatic message sending.

Run after setup:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe src\gholam_suite.py --ui-test
node --check bin/tinyasr/transcribe.cjs
node --check bin/tinyasr/transcribe-warm.cjs
node --check bin/tinyasr/transcribe-stream.cjs
```

The GUI test and preview use synthetic status/recording states, never the microphone or real user projects. Optional preview without microphone or live hotkeys:

```powershell
.\.venv\Scripts\python.exe src\gholam_suite.py --preview
```

Test your own 16 kHz mono PCM16 WAV locally (not included):

```powershell
.\.venv\Scripts\python.exe src\gholam_suite.py --transcribe-file fa sample.wav
```

Do not include real recordings, personal project logs, model weights, user preferences, screenshots of private chats, or tokens in public reports.


For Linux preview verification, see [TESTING-LINUX.md](TESTING-LINUX.md). Both platform workflows passed on the Linux candidate.
