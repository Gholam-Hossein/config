# telegram-mirror

## راه‌اندازی
1. در GitHub یک مخزن **Public** بسازید.
2. همهٔ فایل‌ها را آپلود کنید. مسیر `.github/workflows/mirror.yml` باید دقیقاً همین باشد
   (اگر پوشه آپلود نشد: Add file > Create new file و همین مسیر را بنویسید).
3. Settings > Actions > General > Workflow permissions > **Read and write permissions**
4. Actions > mirror > **Run workflow**

## آدرس‌ها برای برنامهٔ گوشی
USER و REPO را عوض کنید:

    https://raw.githubusercontent.com/USER/REPO/main/configs.txt   (هر خط یک کانفیگ)
    https://raw.githubusercontent.com/USER/REPO/main/sub.txt       (Base64، لینک Subscription)
    https://raw.githubusercontent.com/USER/REPO/main/posts/CHANNEL.json   (متن و لینک عکس و ویدیو)

فایل هر کانال:

    https://raw.githubusercontent.com/USER/REPO/main/configs/CHANNEL.txt

## نمونهٔ Kotlin (داخل Dispatchers.IO)
    val configs = java.net.URL(CONFIGS_URL).readText().lines().filter { it.isNotBlank() }

## اجرا روی سرور شخصی (VPS)
    pip install -r requirements.txt
    python mirror.py --loop 30
