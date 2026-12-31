# Gholam Suite v0.3.0 — release candidate

**Upgrade from Gholam Dictation v0.2.0.** The same independent local TinyASR utility now includes local project-progress tracking, in one Windows panel and tray.

## Highlights
- Independently collapsible Dictation and Progress, a resizable translucent window, persisted section state, one tray icon and global hotkeys.
- Complete beginner help in Persian and English, replacing the main panel until closed.
- 16 kHz overlapping recognition using the existing file API; warm path for other rates; live browser editable-target guard; opt-in toggle for protected single-step Fast paste.
- Local bilingual status publishing, archive, tracking toggle, and a cooperative global reset request mechanism.
- Portable source setup, source-built focus helper, reference guide, updated branding and checks.

## Upgrade notes
Close legacy apps, run setup, and launch the new Suite. Remove old startup shortcuts only after confirming the new installation. Existing two-language and hotkey preferences are reused. Review the new Fast paste control: it may replace clipboard content, while direct Unicode insertion does not.

## Limits
This is a local source release, not a signed Windows installer. No models, WASM binary, personal state, recordings, secrets or third-party dependency binaries are included. UI strings and existing reports are localized for Persian and English; other selected language codes can carry supplied translations. Re-reading and requesting a restart does not itself execute a project or authorize destructive commands. No automatic Send/Enter.

## Verification
Clean extraction and setup passed: isolated dependency installation, four pinned artifact checks, source-built focus helper, 40 automated tests, GUI self-test, Node syntax, real local Persian/English inference and portable status publisher. Local verification and known limitations are in [TESTING.md](TESTING.md). The workflow is ready for GitHub Actions; a new remote CI run is pending actual publication.

## فارسی
نسخه ۰٫۳٫۰ شامل پنل یکپارچه غلام، راهنمای داخلی فارسی/انگلیسی، پردازش صوت محلی بهینه، پیست سریع محافظت‌شده، پایش دوزبانه و ریست سراسری مبتنی بر درخواست است. برنامه خودکار چیزی ارسال نمی‌کند و فرمان دلخواه پروژه‌ها را اجرا نمی‌کند. برای ارتقا ابتدا نسخه قدیمی را ببندید و پس از آزمون Suite، میانبرهای اجرای خودکار قدیمی را بردارید.
