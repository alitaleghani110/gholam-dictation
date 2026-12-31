# Changelog

## 0.4.0 — Linux source preview
- Separate Linux entry point, XDG storage, user-local launcher and optional startup.
- Native X11 shortcut design and Wayland compositor shortcut commands; explicit clipboard insertion rather than unsafe global injection.
- Shared TinyASR engine, bilingual guide and progress protocol; new Linux publisher and cooperative reset CLI.
- Linux unit tests and separate CI workflow; Windows entry point preserved.
- Both Linux and Windows CI passed; Linux 18/18 including X11 and GUI self-test.

## 0.3.0 — Gholam Suite release candidate
- One resizable, translucent window and one tray entry for Dictation and Progress, independently collapsible sections, persistent section layout, and complete in-app Persian/English help.
- Local overlapping recognition (16 kHz, same fixed TinyASR file chunks), warm fallback for other sample rates; live foreground and browser editable-target checks; optional protected single-paste for longer text.
- Bilingual local project status, actual progress or indeterminate state, expandable logs, archive, pause tracking, global safe restart requests and cached file reads.
- Portable source setup, source-built Windows focus helper, updated documentation, banner, test coverage and compatibility launcher. No auto-send, remote inference or arbitrary job execution.

## 0.2.0 — release candidate
- Two selectable slots from the official 94 language/dialect/script options, verified downloads, persistent language preferences and reusable local model cache.
- Guarded direct Unicode insertion into compatible Windows applications rather than just ChatGPT/Codex. Focus changes, known native password controls and terminal windows use guarded clipboard fallback; successful insertion does not change clipboard. Fallback/manual copy is marked to exclude Windows clipboard history/sync; no automatic sending.
- Expanded catalogue, download and safety tests.

## 0.1.1 — pre-release
- Three color-coded shortcut cards with full combinations and action labels.
- Per-action editable modifier and F-key controls, persisted per user.
- Reject duplicate, unsupported, or occupied combinations. Roll back previous registrations on conflict and report unavailable keys.
- Fourteen unit tests; live Windows registration and rollback test; actual preview screenshots.
- GitHub Actions Windows checks passed; release support and contribution guidance added.
- Original project source licensed under Apache-2.0; third-party notices retained.

## 0.1.0 — release candidate
- Independent Windows source project and dark bilingual UI.
- Local TinyASR Persian and English recognition, validated artifacts, on-demand audio.
- Tray operation, explicit opt-in shortcuts and login launch, clipboard and guarded paste.
- Reproducible setup script, unit tests, Windows CI workflow, documentation and visual assets.
- No automatic sending, cloud inference, private recordings or bundled model weights.
