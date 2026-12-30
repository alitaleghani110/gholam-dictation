# Support and troubleshooting

| Symptom | What to check |
|---|---|
| Setup cannot find Python or Node | Install Python 3.11 x64 and Node.js 24 from their official sites, then open a fresh PowerShell window. Use `-PythonExe` if necessary. |
| PowerShell blocks the script | Review the source and your organization's execution policy. If allowed, use `Unblock-File -LiteralPath .\setup.ps1` for this reviewed downloaded script only; do not lower machine-wide security settings. |
| Runtime download or integrity check fails | Retry with a stable network connection. Never skip the SHA-256 check. The upstream WASM can change; a reviewed manifest update may be needed. |
| A shortcut does not work | Exit other instances; use Hotkeys to select a free modifier/function-key combination. Use panel buttons in the meantime. |
| Microphone does not record | Verify Windows microphone permissions for desktop apps and your default input device. Start recording explicitly. |
| Text appears in clipboard only | This is deliberate when the intended application's title, process or focus changes, when the destination is a known terminal or native password field, or when Windows rejects input. Paste manually with Ctrl+V. Long or control-character input also stays clipboard-only. |
| Panel is hidden | Open the desktop shortcut, use the panel hotkey, or open the tray icon. Exit from its menu to fully stop the app. |
| Startup shortcut points to an old project | Remove only the obsolete shortcut from Startup after confirming its target, then rerun the reviewed setup with `-AutoStart`. |

For a report, include the Windows version, Python and Node versions, app release, reproduction steps and a sanitized error message. Do not include private recordings, transcripts, API keys or personal file paths. See [SECURITY.md](SECURITY.md).

## راهنمای سریع فارسی
- خطای نصب: نسخهٔ Python 3.11 و Node.js 24 و اتصال اولیه را بررسی کنید؛ بررسی هش مدل را خاموش نکنید.
- میانبر اشغال: از پنل Hotkeys ترکیب دیگری انتخاب کنید.
- ضبط نشد: دسترسی میکروفون و ورودی پیش‌فرض ویندوز را بررسی کنید.
- متن خودکار درج نشد: با Ctrl+V آن را در مقصد درست وارد کنید.
- برنامه دیده نمی‌شود: از آیکون کنار ساعت یا میانبر پنل استفاده کنید.
