# Gholam Suite v0.4.0 — Linux preview and Windows

The existing Windows v0.3.0 functionality is preserved. This source pre-release introduces a separate Linux entry point and user-level installation.

## Highlights
- Linux installer, user-local desktop launcher and optional startup; XDG configuration and state.
- Same pinned TinyASR models and warmed/overlapping local speech processing; two selected languages.
- Bilingual collapsible Dictation and Progress, help, archive, cooperative global reset, and local publisher.
- Native X11 Ctrl+Shift+F7/F9/F10 shortcuts with conflict detection; Wayland desktop shortcuts with a private fixed-command mailbox. Explicit clipboard copy/paste or opt-in auto copy; no global input injection on Linux.
- Local Codex progress publisher instructions for Linux. No additional inference service or token expenditure for progress updates.

## Install and verification
See [Linux guide](docs/LINUX.md), [راهنمای لینوکس](docs/LINUX.fa.md), [Windows guide](docs/USER-GUIDE.md), and [Linux test report](TESTING-LINUX.md). Source-only package; models download separately and are SHA-256 verified. Linux 18/18 automated tests, X11 GUI/self-test and Windows regression CI passed. Clean Linux installation and both language engines were tested. Physical microphone, desktop tray and real Wayland require testing on the target device.

## فارسی
نسخه ۰٫۴٫۰ علاوه بر نسخه ویندوز، نصب‌کننده و مسیر اجرای جداگانه لینوکس، راهنمای دوزبانه، پنل یکپارچه و پایش محلی دارد. آزمون‌های لینوکس و ویندوز موفق شدند؛ در لینوکس برای جلوگیری از درج ناامن، متن با Copy/Paste یا کپی خودکار اختیاری منتقل می‌شود. هیچ پیامی خودکار ارسال نمی‌شود. رابط Wayland و میکروفون واقعی نیازمند بررسی روی سیستم مقصد هستند.

Licensed under Apache-2.0.
