<p align="center"><img src="assets/banner.svg" alt="Gholam Dictation — private voice typing for Windows" width="100%"></p>
<p align="center"><strong>Voice in. Text out. All on your computer.</strong></p>
<p align="center"><a href="README.fa.md">راهنمای فارسی</a> · <a href="#quick-start">Quick start</a> · <a href="#privacy-and-safety">Privacy</a> · <a href="#validation">Validation</a></p>

Gholam Dictation is a lightweight **Windows desktop voice-typing utility** built around the open-source TinyASR speech recognizer. Choose any two supported language or script options, use their keyboard shortcuts, review the result, and paste into compatible Windows text fields. It is an independent utility, not an official Telegram or OpenAI integration.

<p align="center"><img src="assets/preview.png" alt="v0.2.0 interface preview, recording disabled" width="510"></p>

## What it does

- **Offline inference** after installing the runtime and models; no API key or paid transcription service.
- Two selectable language slots from 94 official TinyASR language/dialect/script options, customizable global keyboard shortcuts, and system-tray operation.
- On-demand microphone capture with visible recording status, cancel, and a 120-second limit.
- Editable transcript and clipboard output. Optional direct Unicode insertion into an unchanged focused application; never presses Send or Enter. Known Windows password fields and terminal windows stay clipboard-only.
- Optional desktop shortcut and startup-on-login, explicitly selected during setup.

| Default shortcut | Action |
|---|---|
| Ctrl + Alt + F7 | Show / hide the panel |
| Ctrl + Alt + F9 | Start / stop language 1 (Persian by default) |
| Ctrl + Alt + F10 | Start / stop language 2 (English by default) |

## Choose two languages

Open **Languages**. Select two different options and choose **Download & apply**. The catalogue includes 94 codes (languages, dialects and script variants) from the official TinyASR demo; choices can share a model bundle. Only the chosen bundles and shared WASM/VAD are downloaded from pinned official sources, with size and SHA-256 verification. Previously downloaded verified models are reused; switching does not remove them. If the download fails, the previous active languages remain unchanged. The two choices persist per user.

<p align="center"><img src="assets/languages.png" alt="Choose two languages and download their models" width="590"></p>

The default slots are Persian and English. Use the same F9/F10 keys after changing languages. Click the intended text field and use its hotkey; the panel buttons record for manual paste. Terminal and recognized native password controls use clipboard-only mode; elevated or incompatible applications may reject input. Do not use voice typing for passwords. No auto-send or Enter.

## Customize shortcuts

Open **Hotkeys** or click a shortcut card. Choose a modifier combination (Ctrl + Alt, Ctrl + Shift, or Ctrl + Alt + Shift) and F1–F11 for each action. Each combination must be different. F12, Windows-key combinations, unmodified function keys and ordinary typing keys are deliberately excluded to reduce unintended activation. The app asks Windows to register every proposed combination before saving; if one is unavailable, it rejects the new set and attempts to restore the previous registrations. An unavailable old key is visibly flagged; the buttons remain usable. Windows may reserve shortcuts or another application might claim them. Changes are only accepted when idle, and recording hotkeys are ignored while the settings dialog is open. Successful settings are saved per user under LocalAppData/GholamDictation/hotkeys.json. Defaults restores the original combinations in the editor.

<p align="center"><img src="assets/hotkeys.png" alt="v0.2.0 shortcut dialog" width="530"></p>

## Quick start

**Prerequisites:** Windows x64, Python 3.11 x64 on PATH, Node.js 24 on PATH, a working microphone, and Internet access for the initial download. Use a standard user account; administrator privileges are not required.

1. Download/extract the project source or clone the repository.
2. Open PowerShell in its directory. Review the setup script, then run:

<pre>.\setup.ps1</pre>

The script creates an isolated .venv, installs pinned direct dependencies from PyPI, retrieves only the two chosen model bundles and shared runtime artifacts from official upstream sources, verifies their SHA-256 and exact sizes, and runs local checks. If Python 3.11 is not the default, pass -PythonExe with its path.

3. Double-click **run.cmd**, or run:

<pre>.\.venv\Scripts\pythonw.exe src\gholam_dictation.py</pre>

4. Focus the message box, press the language shortcut, speak, press it again, and review the result. If the target window changed, the transcript is copied for manual paste. Use the GUI buttons if a hotkey is occupied.

Optional: run the following to create this project's desktop and per-user Startup shortcuts:

<pre>.\setup.ps1 -DesktopShortcut -AutoStart</pre>

Right-click the tray icon and choose Exit to stop it. To disable autostart, remove only the Gholam Dictation shortcut from your Windows Startup folder. If another TinyASR/Gholam instance is running, exit it before launching this project.

## Architecture

<pre>
 Hotkey / GUI ───► explicit microphone capture ───► 16 kHz PCM WAV
       │                                                     │
       │                                              Node + TinyASR WASM
       │                                                     │
 Windows tray ◄──── status ◄──── editable transcript ◄──── JSON
                                        │
                                 clipboard / paste only
</pre>

Python handles the Windows UI, tray, and recording; the Node.js bridge loads the verified, on-device TinyASR weights and WebAssembly runtime. The runtime manifest pins the model revision and expected artifacts; a changed or corrupted download fails closed. The upstream hosted WASM URL is mutable, so an upstream change may require a reviewed manifest refresh, not skipping the hash check.

## Privacy and safety

No microphone activation until a user button or recording hotkey. Recording audio is kept in memory and a temporary local WAV is normally removed after recognition or error. Abrupt termination can leave temporary files; clipboard text may remain until overwritten. No telemetry or remote inference is implemented. Setup uses PyPI, Hugging Face and the upstream WASM site. Successful automatic insertion does not overwrite the clipboard. Fallback and Copy text use Microsoft’s per-item clipboard exclusion format, which requests exclusion from Windows history and device sync; if the marker cannot be set, the text stays in the panel. The ordinary local clipboard can still be read by other local apps and may retain text. Automatic insertion checks foreground-window identity, process, title and focus handle, not the semantic identity of a text field; observed focus changes during recording or processing cancel automatic paste. Click the intended destination first, or disable this checkbox and manually paste. Known native password fields and terminal windows are excluded; browser-rendered or custom secure fields cannot always be identified. Do not dictate sensitive credentials. Never sends a chat message automatically. Avoid dictating confidential content into the wrong focused field.

## Validation

- 28 automated tests and the GUI preview self-test passed for v0.2.0 locally. Default public English/Persian speech samples passed; an official shared French/German bundle downloaded and loaded using both codes. Focus protection and Unicode SendInput are unit-tested; synthetic Persian/English text was also inserted into a separate Windows test textbox. Not every language or application has been live-tested. See [testing notes](TESTING.md).
- Smoke tests on the original local installation: English public JFK sample, 11 s audio in 2.32 s recognition; Persian public Rhasspy welcome, 1.404 s in 0.775 s. The times exclude model loading and do not establish comparative accuracy or throughput for longer audio. Different computers and microphones vary.
- Run the core checks with:

<pre>.\.venv\Scripts\python.exe -m unittest discover -s tests -v</pre>

- For a model smoke test with your own 16 kHz mono PCM16 WAV:

<pre>.\.venv\Scripts\python.exe src\gholam_dictation.py --transcribe-file fa sample.wav</pre>

- For a no-microphone, no-hotkeys interface preview:

<pre>.\.venv\Scripts\python.exe src\gholam_dictation.py --preview</pre>

Optional real Windows hotkey test (no microphone; needs four free Ctrl+Shift+F-key combinations): <code>.\.venv\Scripts\python.exe scripts\check_windows_hotkeys.py</code>. [GitHub Actions Windows checks](https://github.com/alitaleghani110/gholam-dictation/actions/runs/52783382438) passed (dependency installation, pip check, unit tests and Node syntax). The workflow does not download the models, test live audio or simulate an actual chat composer.

## Help and troubleshooting

See [troubleshooting](SUPPORT.md) for missing runtime files, unavailable hotkeys, microphone access and startup issues. To propose a change, see [contributing](CONTRIBUTING.md). The first release is a source distribution, not a signed Windows executable or MSI.

## Upstream & licensing

Thanks to the [TinyASR project](https://github.com/dkaraush/tinyasr), [TelegramMessenger/TinyASR models](https://huggingface.co/TelegramMessenger/TinyASR), and their upstream contributors. See [third-party notices](THIRD_PARTY_NOTICES.md) and the included TinyASR Apache-2.0 license. Model weights and WASM binaries are downloaded, not committed. The original project source is licensed under the [Apache License 2.0](LICENSE); separately distributed upstream components retain their own licenses. See [NOTICE](NOTICE). No affiliation or endorsement is implied.

This is an early pre-release. Review [known validation limits](TESTING.md) before relying on it for important work.
