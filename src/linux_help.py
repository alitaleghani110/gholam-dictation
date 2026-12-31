"""Linux-specific beginner help replacing the Windows-specific wording."""
GUIDE={
"fa":[
("شروع کار","غلام لینوکس پنل یکپارچه تایپ صوتی و پایش پیشرفت است. روی عنوان هر بخش بزنید تا باز یا جمع شود. راهنما با همان دکمه بسته می‌شود."),
("۱. ضبط و پردازش","دکمه ضبط زبان اول یا دوم را بزنید، صحبت کنید و دوباره همان دکمه یا Stop را بزنید. پردازش محلی است. ضبط حداکثر ۱۲۰ ثانیه است. متن قابل ویرایش است."),
("۲. زبان‌ها","دو زبان یا لهجه متفاوت از فهرست انتخاب کنید. Download & apply فایل‌های پین‌شده را دانلود و هش آن‌ها را بررسی می‌کند. در صورت شکست انتخاب قبلی حفظ می‌شود."),
("۳. میانبرها","در نشست X11 میانبرهای Ctrl+Shift+F7/F9/F10 فعال‌اند؛ Ctrl+Alt+Fn در لینوکس برای ترمینال‌های مجازی رزرو است. میانبرهای مجزا را در پنل تغییر دهید. در Wayland میانبرهای محیط دسکتاپ را به run-linux.sh --toggle، --record 1 و --record 2 وصل کنید."),
("۴. درج متن و حریم خصوصی","Copy یا گزینه اختیاری کپی خودکار متن را در کلیپ‌بورد می‌گذارد و شما آن را در هر برنامه با Paste درج می‌کنید. درج خودکار بدون تأیید مقصد در لینوکس غیرفعال است؛ هیچ کلید Enter یا پیام خودکاری ارسال نمی‌شود. محتوای کلیپ‌بورد ممکن است در تاریخچه محیط دسکتاپ ذخیره شود."),
("۵. پیشرفت پروژه","کارت‌های فعال و آرشیو، درصد واقعی یا خط تیره برای نامعلوم، لاگ بازشونده، تغییر زبان و پایش محلی. Reset فقط درخواست بازخوانی و اجرای مجدد می‌سازد؛ خودکار فرمانی اجرا نمی‌کند."),
("۶. چیدمان و سینی","پنجره را از لبه‌ها تغییر اندازه دهید. Opacity وضوح را تغییر می‌دهد؛ Always on top در محیط‌های پشتیبانی‌شده. اگر X11 سینی سازگار دارد، — پنل را مخفی می‌کند؛ در غیر این صورت کوچک می‌شود. از میانبر یا launcher دوباره باز کنید."),
("۷. نصب و رفع اشکال","Linux x86_64، Python 3.11–3.13، Tk، Node 24 و PortAudio لازم‌اند. نصب اولیه فقط بسته‌ها و مدل‌ها را دانلود می‌کند. در حالت معمول پردازش کاملاً محلی است. مجوز میکروفون و تنظیم ورودی صدای سیستم را بررسی کنید؛ مدل‌ها با هش بررسی می‌شوند.")
],
"en":[
("Getting started","Gholam Linux combines dictation and project tracking. Click either section title to collapse or expand it. Help toggles back to your previous layout."),
("1. Record and process","Click Record for language 1 or 2, speak, then click again or Stop. Recognition runs locally. Recordings are limited to 120 seconds. Edit the resulting transcript before using it."),
("2. Languages","Select two distinct languages or accents. Download & apply retrieves pinned models and verifies hashes. A failed download leaves previous choices untouched."),
("3. Shortcuts","Native X11 defaults: Ctrl+Shift+F7/F9/F10. Linux reserves Ctrl+Alt+Fn for virtual terminals. Set distinct supported shortcuts. On Wayland, bind desktop shortcuts to run-linux.sh --toggle, --record 1 and --record 2."),
("4. Insertion and privacy","Click Copy and paste in your desired application. Optional Auto copy requires your explicit consent. Linux does not inject keys into an unverified destination; no automatic Enter or message sending. Desktop clipboard managers may retain copied content."),
("5. Project progress","Active and archived projects, measured or unknown percentages, collapsible logs, two-language switching and local tracking. Reset creates a cooperative restart request; it never executes project commands."),
("6. Layout and tray","Resize by dragging edges. Adjust opacity and always-on-top where your desktop supports them. With a native X11 tray manager, — hides to tray; otherwise it minimizes. Reopen via launcher or show shortcut."),
("7. Installation and troubleshooting","Linux x86_64, Python 3.11–3.13 with Tk, Node 24 and PortAudio. Initial setup retrieves packages and pinned models; inference is offline. Check desktop microphone permissions and audio input settings. Model integrity is verified.")
]}
