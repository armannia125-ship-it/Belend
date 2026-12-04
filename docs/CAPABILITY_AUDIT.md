# گزارش بررسی قابلیت‌ها — Forma و خط لولهٔ جایگزین

این سند دقیقاً همان چیزی است که در «مرحلهٔ ششم» خواسته شده: بررسی قابلیت‌های واقعی
Forma، استفاده از آن فقط در بخش‌هایی که واقعاً توانش را دارد، و اعلام صریح محدودیت‌ها
به‌همراه راهکار جایگزین. همهٔ موارد زیر در همین محیط **اجرا و اعتبارسنجی** شده‌اند.

---

## ۱) Forma واقعاً چه کاری می‌تواند بکند؟ (بررسی‌شده)

منبع: `vendor/forma` (کلون‌شده از `github.com/wrong-nebula/forma`)، نسخهٔ npm
`forma-3d@0.4.5` (موتور WASM)، فایل‌های `README.md` / `SKILL.md` / `llms.txt` و
`crates/forma-lang/src/lib.rs`. یک تست واقعی هم اجرا شد (`work/forma_test.*`).

Forma یک **موتور مدل‌سازی چندوجهیِ B-rep به زبان Rust** است، ساخته‌شده برای ایجنت‌های
هوش مصنوعی — نه یک ابزار بازسازی انسان. قابلیت‌های تأییدشده:

- زبان اعلانی `Forma-Pipe`: 프리미تیوهای `box/cyl/cone/sphere/torus/pipe/gear/revolve/
  loft/sweep/tube/text3d/extrude2d`.
- عملگرها: بولین (`add/cut/intersect`)، `bevel/shell/extrude/inset`، `subsurf`
  (Catmull-Clark)، `mirror/pattern_linear/pattern_radial`، `decimate` (QEM)،
  `remesh` (voxel)، و `deform` شامل `bend/twist/taper/curve/lattice` (FFD).
- ورودی: `load("*.glb|obj|stl")`. خروجی: `glb` (PBR + UV)، `obj/stl/step/3mf/svg/png`
  و `blend` (از طریق پل Blender).
- رندر داخلی **بدون GPU**: نمای چهارجهته (`quad`) یا تک‌نما با SSAO-lite و
  silhouette عمق — سریع ولی **غیرواقع‌گرایانه** (بدون path tracing، بدون SSS،
  بدون نورپردازی تصویری، بدون بافت روی سطح ارگانیک).
- کنترل کیفیت: بررسی watertight/manifold، genus، `clearance`، `section`، و
  blueprint مهندسی SVG. سرور MCP با ۴ ابزار.

### محدودیت‌های Forma برای این پروژه (صریح)

- ❌ اسکلت/Armature، Skinning، ریگ، IK/FK ندارد.
- ❌ Shape Key / Blend Shape / Morph Target ندارد.
- ❌ سیستم مو/ذرات، براش sculpt، و بازسازی از عکس ندارد.
- ❌ رندر آن preview استودیویی است، نه فوتورئال؛ SSS و بافت پوست ندارد.
- ❌ هندسهٔ هویتیِ چهره را نمی‌توان با این 프리미تیوها/بولین‌ها از یک عکس ساخت؛
  این موتور برای solids مکانیکیِ watertight طراحی شده است.

**نتیجهٔ صریح:** Forma به‌تنهایی **نمی‌تواند** یک انسان فوتورئالِ منطبق‌بر‌هویت و
ریگ‌شده بسازد. دقیقاً همان محدودیتی که خواسته بودید اعلام شود.

### نقش واقعی Forma در این پروژه (جایی که واقعاً قوی است)

- **اعتبارسنجی خروجی**: واردکردن `human.glb` تولیدشده → lint هندسی، بررسی
  watertight/manifold، genus، bbox و تماس قطعات.
- **کاهش چندوجهی / LOD**: `decimate` برای ساخت نسخه‌های سبک‌تر.
- **پیش‌نمایش سریع چهارجهته + blueprint**: برای بررسی سریع تناسبات و ابعاد.
- (در صورت نیاز) ساخت اکسسوری‌های hard-surface مثل عینک/پایه با بولین دقیق.

---

## ۲) خط لولهٔ جایگزین (ساخته و اعتبارسنجی‌شده)

چون ابزارهای بازسازی فوتورئالِ هویتی (فتوگرامتری چندنمایی، 3DMM/DECA/FLAME،
MetaHuman) در این سندباکس قابل نصب نیستند (وزن‌های مدل روی هاست‌های غیرمجاز،
بدون GPU)، یک خط لولهٔ کاملاً متن‌باز و قابل‌اجرا ساخته شد:

### الف) Blender 4.5 LTS به‌صورت headless
- ماژول `bpy` از PyPI (نسخهٔ 4.5.17، چرخ cp311).
- چون `apt` مسدود است و کتابخانه‌های X11/GL سیستم وجود ندارند،
  `scripts/make_headless_stubs.py` کتابخانه‌های stub حداقلی می‌سازد
  (`libXrender/libXfixes/libXi/libxkbcommon/libSM/libICE/libGL`) تا لینکر
  dynamic بتواند `bpy` را بارگذاری کند. در مسیر headlessِ Cycles-CPU + glTF
  هیچ تابع X11/GL واقعاً فراخوانی نمی‌شود؛ این روش با **رندر واقعی Cycles و
  خروجی GLB** اعتبارسنجی شد.
- رندر: **Cycles CPU** + OpenImageDenoise (CPU). خروجی: GLB (با skinning و
  morph target)، فایل `.blend`، و PNG.

### ب) MPFB2 (MakeHuman Plugin For Blender) به‌عنوان extension
- منبع: `github.com/makehumancommunity/mpfb2`، نصب‌شده به‌صورت extension در
  ریپوی `user_default` بلندر (`scripts/install_mpfb_extension.py`).
- مش پایهٔ انسانی CC0: **۱۹٬۱۵۸ رأس / ۱۸۴۸۶ وجه**، توپولوژی quad تمیز، با
  گوش/بینی/لب/پلک/دست/پای واقعی (نه کره و استوانه).
- **۱۲۸۰ morph target** شامل اجزای چهره، عدم‌تقارن (`asym`)، حالت‌های چهره
  (`expression`)، و تناسبات بدن (`macrodetails`).
- اسکلت پیش‌فرض **۱۶۳ استخوان** (+ گزینهٔ rigify برای IK/FK).
- بافت‌های پوست همراه (`mpfb_face/lips/ears/eyelids/...`، `sss.png`) و
  نودتری‌های `makeskin` / `enhanced_skin` (SSS) + چشم procedural.
- سرویس‌های مو: `haircardservice` / `hairbakeservice`.

### ج) دارایی‌های هستهٔ MakeHuman (CC0)
- `vendor/makehuman/makehuman/data`: چشم‌ها (high/low-poly + متریال)،
  targetها و rigهای اضافی. (مش‌های مو/ابرو در هسته bundle نشده‌اند؛ از
  سرویس‌های موی MPFB یا تولید procedural استفاده می‌شود.)

### د) تست دود (smoke test) — تأییدشده
`scripts/mpfb_enable_test.py` یک انسان واقعی ساخت: مش ۱۹۱۵۸ رأسی، ریگ ۱۶۳
استخوانی، shape key، خروجی GLB با skinning+morph، و رندر Cycles.
تصویر: `work/smoke_human_front.png`. **این انسانِ پیش‌فرض، شبیه‌سازیِ هویت
هیچ شخص خاصی نیست** — فقط اثبات می‌کند خط لوله هندسهٔ آناتومیک واقعی تولید
می‌کند.

---

## ۳) محدودیت‌های صداقت‌محورِ دقت (بسیار مهم)

طبق خواستهٔ صریح شما («هیچ‌وقت یک مدل عمومی را به‌عنوان بازسازی دقیق من
معرفی نکن»):

1. **یک عکس تک‌نما بازسازی هم‌سطحِ اسکن نمی‌دهد.** این خط لوله مش پایهٔ MPFB را
   با morph targetها و بر اساس تحلیل عکس شکل می‌دهد — یک **شباهتِ best-effort**،
   نه بازسازی فتوگرامتری/3DMM. مدل نهایی صادقانه به‌عنوان «شباهت تقریبی»
   برچسب می‌خورد، نه «بازسازی دقیق».
2. **بخش‌های پنهان بدن** (پشت، پهلو، پاها، جزئیات عضله) از عکس چهره/بالاتنه
   قابل بازیابی نیست. برای دقت بدن، عکس تمام‌قدِ جلو/پهلو/پشت لازم است؛
   در غیر این صورت تناسبات بدن «عمومیِ plausible» و صریحاً برچسب‌گذاری‌شده
   خواهد بود.
3. **فوتورئالیسم کامل** (منافذ پوست، micro-displacement، تُن دقیق پوست، تارهای
   مو) محدود است به: نبود GPU (Cycles CPU)، بافت‌های CC0 همراه (نه پوست واقعی
   فرد)، و شکل‌دهی morph-based. خروجی یک انسانِ واقع‌گرا خواهد بود، نه دوقلوی
   کاملاً فوتورئال.
4. برای دقت هم‌سطح اسکن، ابزار درست فتوگرامتری چندنمایی یا fit مدل 3DMM
   (DECA/FLAME) یا workflow مانند MetaHuman است که اینجا قابل نصب نیست.

---

## ۴) وضعیت فعلی

- [x] کلون و بررسی Forma + تست CLI (GLB/PNG/lint).
- [x] نصب و اعتبارسنجی Blender headless (stubها) + Cycles CPU + GLB.
- [x] نصب MPFB2 به‌عنوان extension + ساخت انسان واقعی + ریگ + خروجی.
- [x] اسکریپت‌های بازتولیدپذیر: `setup_env.sh`, `make_headless_stubs.py`,
      `install_mpfb_extension.py`, `run_blender.sh`, `blender_headless.py`.
- [ ] **تصویر مرجع دریافت نشده** — فضای کار خالی است. برای شروع تحلیل هویت
      (مرحلهٔ اول) باید عکس آپلود شود. به `docs/PHOTO_REQUIREMENTS.md` نگاه کنید.
