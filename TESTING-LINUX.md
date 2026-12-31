# Linux source preview verification

Base: public Gholam Suite Windows v0.3.0. Linux branch is separate. This is a source preview; not a signed package and not claimed production-ready.

## Environment
Debian 13 x86_64, Python 3.12.16, Node 24.24.0, Tk available, PortAudio 19.6 (temporary official Debian library extraction for testing). No system microphone device, no access to a desktop X display; the isolated executor denies local sockets, so Xvfb could not create its private display. Windows system remains untouched.

## Verified
- Initial download and SHA-256 verification of the four pinned assets (FA, EN, VAD and WASM).
- Linux entry installer `install-linux.sh` through the public package dependencies, `pip check`, model check, isolated XDG config and menu desktop launcher. No models or Python environment are distributed.
- 18 Linux unit test cases: 17 passed, 1 native X11 integration test skipped because of the display/socket restriction. Tests cover actual/unknown percentages, false completion guard, bilingual log, bounded history, invalid input, private state path, CLI, reset deduplication/resolution, hotkey validation, local mailbox, resampling, and safe control allowlist.
- Local TinyASR recognition, all three paths (cold, warmed and overlapping streaming) returned identical non-empty results within each language. English sample: public JFK speech from OpenAI's Whisper test fixture (JFK.flac). Persian: synthetic offline eSpeak NG sentence, recognized but with word errors. One separate artificial English eSpeak sample produced no text, so no accuracy claim. Real English speech fixture was recognized. No private audio or inference API used.
- Python compilation, shell syntax and Node syntax checks, source archive integrity, Linux launch script doctor (0 input devices in environment).

## Not verified here
- Real X11 GUI, tray and hotkey grab/rollback, or Wayland desktop shortcuts with physical microphone. Xvfb and X11 real-grab test are included in Linux CI workflow, but CI has not yet been triggered on GitHub because no publication was authorized for this new port.
- Windows-specific automatic paste intentionally unavailable on Linux; explicit copy/paste and optional opt-in auto copy avoid input injection. Actual compositor behavior varies. Existing Windows-specific CI remains, while Linux-specific tests skip on Windows.

