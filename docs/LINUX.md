# Gholam Suite for Linux — source preview

This is a separate Linux entry point, built alongside the unchanged Windows application. It runs the same pinned TinyASR WASM engine and v1 status feed, with a minimalist resizable Tk panel, two selectable language slots, collapsible Dictation and Progress, archive and reset, bilingual help and local-only inference.

## Install

Tested dependency family: Debian 13 and Ubuntu 24.04 x86_64, Python 3.11–3.13, Node.js 24. Other distributions with equivalent packages may work but have not been verified. In an ordinary Linux desktop terminal, install the OS dependencies (choose your distribution's package manager):

```bash
sudo apt update
sudo apt install python3 python3-venv python3-tk libportaudio2
# Install official Node.js 24 for your distribution if node is not already available.
node --version
chmod +x install-linux.sh run-linux.sh
./install-linux.sh --languages fa en
./run-linux.sh
```

The installer creates a local virtual environment and downloads only two selected languages and shared pinned artifacts. The initial download requires internet. No root privileges are needed for application setup. The system dependency step does require your approval. The installer creates a user-local Applications menu shortcut. For automatic start on desktop login, run `./install-linux.sh --autostart`; to skip the launcher, use `--no-desktop`. The app uses user config, state and temporary directories, rather than Windows paths. Keep the extracted folder in a stable location.

## Input and desktop integration

- Under **native X11**, the default shortcuts are **Ctrl+Shift+F7** (show/hide), **Ctrl+Shift+F9** (language 1), **Ctrl+Shift+F10** (language 2). Reserve Ctrl+Alt+Fn for Linux virtual terminals. Shortcut conflicts are detected by the X server; a failed change restores the prior set where possible. If a compatible tray manager exists, the panel hides to tray. Otherwise it minimizes normally.
- Under **Wayland**, global X11 grabs are deliberately disabled. Set your desktop's **custom keyboard shortcuts** to the absolute commands `/path/to/run-linux.sh --toggle`, `/path/to/run-linux.sh --record 1`, and `/path/to/run-linux.sh --record 2`. Quote a path containing spaces in the desktop command. A private, user-owned local file mailbox forwards only those fixed actions to the existing instance. Desktop focus/panel opacity depends on the compositor.
- After recording, edit the transcript, click Copy and paste at the desired text field. Optional Auto copy copies completed transcripts without sending any keys, after explicit opt-in. For safety there is **no synthesized global paste, blind focus restoration, or automatic sending** on Linux; the Windows-specific guarded automatic insertion is not available. Clipboard managers may retain copied content. Stop recording before closing.

## Progress / Codex

The publisher below creates the same JSON v1 format as the Windows feed in `$XDG_STATE_HOME/gholam-suite/progress` (default `~/.local/state/gholam-suite/progress`). It is local and does not read other apps or private chat records.

```bash
.venv/bin/python progress/publish-linux.py publish --id example --title 'نمونه' --title-en 'Example' --done 1 --total 3 --action 'آزمون' --action-en 'Testing' --log 'ورودی تأیید شد' --log-en 'Input verified'
.venv/bin/python progress/publish-linux.py publish --id example --title 'نمونه' --title-en 'Example' --status complete
.venv/bin/python progress/publish-linux.py resets
# Resolve only an authorized, already-pending request:
.venv/bin/python progress/publish-linux.py resets --id example --request <exact-id> --resolution completed --note 'Verified safe restart'
```

For Codex, see [CODEX-LINUX.md](CODEX-LINUX.md). Remote agents without access to the state directory cannot report locally. Reset only queues a request; it never runs commands. Unknown progress stays unknown. No extra inference calls or tokens for the status publisher.

## Diagnose and test

```bash
./run-linux.sh --doctor
./run-linux.sh --transcribe-file sample-16k-mono-pcm.wav --language fa
.venv/bin/python -m unittest discover -s tests -p test_linux.py -v
xvfb-run -a env XDG_SESSION_TYPE=x11 ./run-linux.sh --self-test
```

The file transcription command accepts 16 kHz mono PCM16 WAV; it is local and only reads the file you explicitly name. No audio sample or model binaries are included. A physical microphone, X11 tray manager and native Wayland compositor must be checked on the actual target desktop. GitHub Linux CI passed all 18 tests and the Xvfb GUI check; Windows CI passed on the same commit. See [test report](../TESTING-LINUX.md). A source preview is not a signed system package.
