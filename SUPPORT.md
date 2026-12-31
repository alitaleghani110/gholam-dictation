# Help and troubleshooting

Open **Help / راهنما** inside Gholam Suite. The guide replaces the main sections until closed, preserving their state. The same guide is available in [English](docs/USER-GUIDE.md) and [فارسی](docs/USER-GUIDE.fa.md).

- **Missing runtime / setup error:** check Windows x64, Python 3.11 x64, Node.js 24 and .NET Framework compiler. Run setup again with a verified cache if available. Do not bypass a hash mismatch.
- **Hotkey conflict:** use Hotkeys to select distinct supported combinations; Windows checks the proposed bindings and preserves the previous ones on failure. Exit any old Dictation/Progress instance.
- **Mic blocked:** check Windows microphone permission, input device and the selected local model. The microphone turns off on Stop or Cancel; capture is opt-in.
- **No auto insert:** click the target text field before starting, use the hotkey, keep focus until completion and release modifiers. Verify Auto insert; check the status. If the target cannot be verified, use the editable transcript and manual Ctrl+V. Fast paste uses the protected clipboard; uncheck it for direct Unicode.
- **Progress empty:** publish a local status as shown in README. If Tracking is off, enable it. Reset re-reads all statuses and can queue requests for active projects; it cannot force an unavailable agent to restart a job.
- **Window hidden:** press Ctrl+Alt+F7 (or your configured Panel shortcut) or double-click the tray icon. Right-click it to show sections or Exit.
- **Upgrade:** close legacy applications before starting Suite. Remove only the two obsolete startup shortcuts after verifying the new app. No user files or historic progress need deletion.


**Linux:** follow [Linux guide](docs/LINUX.md) or [راهنمای لینوکس](docs/LINUX.fa.md). Use Ctrl+Shift+Fn on X11; do not use Ctrl+Alt+Fn. Wayland uses desktop-defined shortcuts and explicit copy/paste. Windows-specific auto insertion and tray troubleshooting above do not apply to Linux.
