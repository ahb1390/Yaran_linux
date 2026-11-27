## Downloading and extracting Yaran Linux

### Windows

1. Download every volume for the edition you want (files ending in .7z.001, .7z.002, and so on), plus both checksum files.
2. Keep all files together in the same folder and do not rename them.
3. Install or open 7-Zip. Right-click the first volume (.7z.001) and choose **7-Zip → Extract Here** or **Extract to...**. Do not open a later volume by itself.
4. To verify the extracted ISO, open Command Prompt and run:

~~~cmd
certutil -hashfile NAME.iso SHA256
~~~

Compare the displayed SHA-256 value with the value at the start of NAME.iso.sha256. Replace NAME with the filename of the edition you downloaded.

### Linux

Download all archive volumes and both checksum files into one directory. Then run:

~~~bash
sha256sum --check NAME.7z.parts.sha256
7z x NAME.7z.001
sha256sum --check NAME.iso.sha256
~~~

The first command verifies the downloaded volumes, the second extracts the ISO, and the final command verifies the extracted image. Replace NAME with the filename of your selected edition.

---

## دریافت و استخراج یاران لینوکس

### ویندوز

۱. تمام پارت‌های نسخهٔ موردنظر را دریافت کنید؛ فایل‌هایی که به .7z.001، .7z.002 و شماره‌های بعدی ختم می‌شوند، به‌همراه هر دو فایل checksum.

۲. همهٔ فایل‌ها را در یک پوشه قرار دهید و نام آن‌ها را تغییر ندهید.

۳. 7-Zip را نصب یا اجرا کنید. روی اولین پارت، یعنی فایل .7z.001، راست‌کلیک کنید و گزینهٔ **7-Zip → Extract Here** یا **Extract to...** را بزنید. استخراج را از پارت‌های بعدی آغاز نکنید.

۴. برای بررسی ISO استخراج‌شده، Command Prompt را باز کنید و اجرا کنید:

~~~cmd
certutil -hashfile NAME.iso SHA256
~~~

مقدار SHA-256 نمایش‌داده‌شده را با مقدار ابتدای فایل NAME.iso.sha256 مقایسه کنید. NAME را با نام فایل نسخه‌ای که دریافت کرده‌اید جایگزین کنید.

### لینوکس

تمام پارت‌های آرشیو و هر دو فایل checksum را در یک پوشه دریافت کنید و سپس اجرا کنید:

~~~bash
sha256sum --check NAME.7z.parts.sha256
7z x NAME.7z.001
sha256sum --check NAME.iso.sha256
~~~

دستور اول صحت پارت‌های دریافت‌شده را بررسی می‌کند، دستور دوم ISO را استخراج می‌کند و دستور آخر صحت تصویر استخراج‌شده را می‌سنجد. NAME را با نام فایل نسخهٔ موردنظر جایگزین کنید.

تمام پارت‌ها باید کنار فایل .7z.001 باشند؛ نیازی به اتصال دستی پارت‌ها نیست.
