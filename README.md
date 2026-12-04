# Belend — Digital Twin سه‌بعدی

بازسازی سه‌بعدِ واقع‌گرایانه از یک شخص، بر اساس تصویر مرجع، با اولویت مطلقِ
**شباهت هویتی** (نه زیبایی‌شناسی، نه اغراق هنری).

> وضعیت: **زیرساخت ساخته و اعتبارسنجی شد؛ در انتظار تصویر مرجع.**
> هیچ عکس مرجعی هنوز به فضای کار نرسیده است. برای شروع، لطفاً عکس‌ها را
> آپلود کنید — جزئیات در [`docs/PHOTO_REQUIREMENTS.md`](docs/PHOTO_REQUIREMENTS.md).

## خط لوله (ترکیبی و صادقانه)

| ابزار | نقش | چرا |
|---|---|---|
| **Forma** (`forma-3d`) | اعتبارسنجی هندسی، LOD/decimate، پیش‌نمایش چهارجهته، blueprint | موتور B-rep سریع و watertight؛ برای انسانِ ارگانیک/ریگ‌شده کافی نیست |
| **Blender 4.5 (bpy, headless)** | رندر Cycles CPU، متریال SSS، خروجی GLB/blend، ریگ | path tracer واقعی + skinning + morph target |
| **MPFB2 + MakeHuman (CC0)** | مش پایهٔ انسانی، ۱۲۸۰ morph target، اسکلت ۱۶۳ استخوانی، پوست/چشم | هندسهٔ آناتومیک واقعی، نه کره/استوانه |

جزئیات کامل و محدودیت‌ها: [`docs/CAPABILITY_AUDIT.md`](docs/CAPABILITY_AUDIT.md).

## راه‌اندازی محیط (بازتولیدپذیر)

```bash
bash scripts/setup_env.sh
```
این اسکریپت: venv + `bpy` را نصب می‌کند، MPFB2/MakeHuman را کلون می‌کند،
`forma-3d` را از npm می‌گیرد، stubهای کتابخانهٔ X11/GL را می‌سازد (چون apt
مسدود است)، و MPFB2 را به‌عنوان extension بلندر نصب می‌کند.

اجرای اسکریپت‌های Blender:
```bash
scripts/run_blender.sh scripts/<script>.py
```

## خروجی‌های نهایی (پس از دریافت عکس)
`human.glb` · `human.blend` · `human_preview.png` · `human_front.png` ·
`human_side.png` · `human_back.png` · `human_quad.png` · `rigged_human.glb`

- `human.glb` / `human.blend`: ریگ پیش‌فرض MPFB (۱۶۳ استخوان) + ۷ morph حالت چهره.
- `rigged_human.glb`: کنترل‌ریگ Rigify (IK/FK + صورت) برای انیمیشن‌سازی.
- `human_quad.png`: بازبینی چهارجهتهٔ سر (روبه‌رو/پهلو/پشت/سه‌رخ).

## صداقت در مورد دقت
خروجی یک **شباهت تقریبیِ best-effort** از روی عکس است، نه اسکن فتوگرامتری.
بخش‌های پنهان بدن بدون عکس تمام‌قد، «عمومیِ plausible» و صریحاً برچسب‌گذاری‌شده
خواهند بود. هیچ مدل عمومی به‌عنوان «بازسازی دقیق» معرفی نمی‌شود.
