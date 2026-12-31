# Gholam Suite — Beginner guide

## Getting started

Gholam is a floating Windows panel for local voice typing and project progress. Click Dictation or Progress to expand or collapse that section. Keep both open, or make the panel compact. Click Help again to return to your original layout.

## 1. Voice typing in one minute

1) Click the text field in your intended app, for example ChatGPT, Word or a browser.
2) Press Ctrl+Alt+F9 for the first language or Ctrl+Alt+F10 for the second; use your displayed shortcut if you changed it.
3) Speak, then press the same shortcut again or Stop. Red means recording; a moving bar means local processing. The microphone turns off after you stop.
4) Read and edit the result in Transcript. With Auto insert enabled and the same verified destination, text is inserted without pressing Enter. Review before sending.

## 2. Languages and shortcuts

Languages: select two languages, scripts or dialects. Download & apply fetches the required pinned files and keeps them locally. Existing verified files are reused; your prior selection is kept if download fails.
Hotkeys: choose three different combinations using Ctrl+Alt, Ctrl+Shift or Ctrl+Alt+Shift and F1–F11. If Windows reports a conflict, the previous settings are preserved. The default F7 panel shortcut shows or hides the panel.

## 3. Fast paste and destination safety

Auto insert sends text only to the destination selected at the start and verified again at the end. If the window or field changes, or modifiers are still held, unsafe insertion is blocked.
Fast paste uses a single Ctrl+V for longer text in a verified editable browser field. The transcript is written with the Windows clipboard history/sync exclusion marker and may replace the previous clipboard content. This cannot block every local clipboard reader. Uncheck Fast paste for direct Unicode insertion without the clipboard.
If automatic insertion is unsafe, the text remains in the panel or is available for Ctrl+V. Messages are never submitted automatically.

## 4. Project progress

Progress shows running and waiting projects in the main view. Each card includes a title, actual percentage when measurable, state, current action and expandable logs. A dash means unknown progress; the panel does not invent a percentage. Completed, paused and failed projects appear in Project archive.
The language switch follows the two selected Dictation languages. The current UI and reports support Persian and English; if a translation is missing, the original is marked. Tracking off pauses the automatic local reading, not the underlying projects.

## 5. Global Reset

Reset beside Tracking immediately re-reads all status files. On confirmation, it queues restart requests for active projects. Gholam or an authorized coordinator must verify a safe execution path, budgets and actual state before restarting. Archived projects are not rerun and progress and logs are not erased or artificially reset. Requests wait if Gholam cannot access the computer.

## 6. Layout and system tray

Drag an edge or corner to resize, and drag the title to move the window. ◆ toggles always-on-top. Opacity changes visibility. The — button hides to the system tray; reopen with the tray icon or panel shortcut. Exit closes the app; stop or cancel recording/processing first.

## 7. Installation and privacy

The source release targets Windows x64 and requires Python 3.11 x64 and Node.js 24. Initial setup downloads packages and pinned models and verifies model hashes. Once installed, voice processing is local and uses no cloud API key or inference tokens. Recording requires your explicit action; temporary processing files are removed after the operation. Project reports come from the local status publisher, not the private ChatGPT stream.

## 8. Troubleshooting

If text is not inserted, click the destination, enable Auto insert, use the recording hotkey and keep focus until processing finishes. If Ctrl+V is needed, review the result first. If the microphone or model is unavailable, read the status, check Windows microphone permission and verify your language selection. If a project appears stuck, check the last report and use Reset if appropriate. When reporting bugs, include the version, step, Windows version and error; omit private text, audio, API keys and clipboard contents.
