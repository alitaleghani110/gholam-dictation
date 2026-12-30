# Contributing

This Windows-only project prioritizes local inference, explicit recording, predictable shortcuts and user control.

1. Reproduce the issue with a synthetic or public audio sample and describe the expected result.
2. Run the setup in an isolated environment; never commit models, recordings, transcripts, virtual environments, credentials or runtime state.
3. Keep changes focused. Run `python -m unittest discover -s tests -v`, `node --check bin/tinyasr/transcribe.cjs` and `python -m pip check` before proposing a patch.
4. For UI changes, use `python src/gholam_dictation.py --preview` or `--ui-test`; for hotkeys, use the dedicated collision test on Windows. Do not automate actions in real chat windows.
5. Update the bilingual docs, testing notes and changelog where relevant. Report untested behavior honestly.

Contributions to the original project are licensed under Apache-2.0, subject to the [LICENSE](LICENSE). Third-party components retain their own licenses. For security concerns, follow [SECURITY.md](SECURITY.md).
