# Linux source preview verification

Base: Gholam Suite v0.3.0. Linux entry point is separate; Windows implementation is preserved. Source preview, not a signed package or production readiness claim.

## Verified environments
- Debian 13 x86_64, Python 3.12.16, Node 24.24.0 and PortAudio 19.6: clean installation from the source ZIP into an isolated environment, dependency checks, four pinned model/runtime hashes and first-run CLI checks.
- Ubuntu 24.04 GitHub Actions, Python 3.12, Node 24, PulseAudio and private Xvfb: [Linux checks #2](https://github.com/alitaleghani110/gholam-dictation/actions/runs/52967081929) **18/18 tests passed**, including native X11 key grab, conflict detection/rollback, local mailbox, progress publisher and reset. Full GUI self-test passed: collapsible sections, bilingual help, progress archive, cooperative reset, clipboard and resize.
- [Windows checks #14](https://github.com/alitaleghani110/gholam-dictation/actions/runs/52967081914) passed on the same candidate commit. The first Linux run failed before tests because the headless runner had no PulseAudio server; pinning Ubuntu 24.04 and starting the test audio service resolved it.
- Both languages returned identical non-empty text across cold, warm and overlapping streaming TinyASR paths on Debian. English public JFK fixture was recognized; Persian local synthetic eSpeak NG sentence contained word errors. One separate artificial English sample was empty. These checks show functionality, not a general accuracy benchmark. No private recordings or paid inference API were used.

## Remaining platform limits
Physical microphone capture, an actual desktop tray manager, native Wayland compositor behavior and hardware-specific desktop interactions still require target-device checks. X11 was exercised in a virtual display, not a physical desktop. Linux uses explicit clipboard copy/paste (optional opt-in auto copy); no unverified destination injection or automatic sending. Windows-only guarded insertion remains unchanged.
