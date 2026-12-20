# Case study: Olist dashboard, 98,207 orders with the cleaning shown

**Live.** https://moamen-altanahy.github.io/olist-marketplace-sales-dashboard/ ·
**Code.** https://github.com/moamen-altanahy/olist-marketplace-sales-dashboard

Numbers below come from `status.json` (19 December 2026) and from the pipeline output in `data/cube.json`.

## The problem

A marketplace seller can download order data and still not know what is happening: revenue, freight and payments sit
in three files, cancellations hide inside the order status, and every dashboard quietly drops rows. The useful version
shows the money split correctly, keeps freight out of item revenue, and says exactly how many rows it removed and why.

## What was built

A dashboard over 98,207 real Olist orders (2017-01 to 2018-08) from 99,441 raw rows, with the 1,234 cancelled or
unavailable orders and the 297 outside the window counted. In the window: item revenue R$13,449,529.68, freight
R$2,234,177.06, payments R$15,687,157.17, average order R$137, 8.1% of deliveries late, 12.5 days average delivery.
Four views — overview, states, delivery and payments — with state, category and month filters, a sortable table and CSV
export.

## How it is put together

`pipeline.py` joins the six CSVs into a cube; the dashboard is a static page under `docs/` on GitHub Pages; a FastAPI
app serves the same numbers and stores per-state notes. Detail in `docs/ARCHITECTURE.md`; the reasoning in
`docs/DECISIONS.md`.

## The hard parts, and what was done about them

**Three money totals that do not reconcile, on purpose.** Payments include vouchers and instalment rows recorded at
order level, so they cannot be forced to equal item revenue plus freight without inventing an allocation per order. The
cube reports all three and a test checks the payment total against the payments CSV.

**A cleaning trail instead of a filter.** The dashboard shows how many rows it dropped and why; a reader can add the
numbers back up to 99,441.

**Tests that skip rather than lie.** The raw CSVs are Kaggle downloads and are not in the repo, so source-level tests
skip themselves when the files are absent, while the invariants (totals, index ranges, late <= delivered) always run.
The README says which is which.

**A name that was corrected.** The repository is named after the data it uses (Olist), not the store whose name it
started with; the README says so explicitly.

## Numbers, measured

| Measure | Number | Where it came from |
| --- | --- | --- |
| Tests | 53 (44 unit, 9 end-to-end), 0 failed | `status.json`, 19 December 2026 |
| Coverage | 81.1% statements, branches, functions and lines | the coverage summary of that run |
| Response time | p95 34.4 ms over 200 requests, 0 errors | the load test in that run |
| Data | 98,207 orders kept from 99,441 raw | `pipeline.py` output and the README |
| Money in the window | R$13,449,529.68 items, R$2,234,177.06 freight, R$15,687,157.17 payments | `data/cube.json` |

## What is deliberately not there

No forecast and no recommendation engine: the request was a review. No reconciliation that would require inventing an
allocation. No restore drill recorded, and no staging deployment with its own database.

---

# دراسة حالة: داشبورد Olist — 98,207 طلب والتنضيف ظاهر

**النسخة الشغالة.** https://moamen-altanahy.github.io/olist-marketplace-sales-dashboard/ ·
**الكود.** https://github.com/moamen-altanahy/olist-marketplace-sales-dashboard

الأرقام تحت من `status.json` (19 ديسمبر 2026) ومن مخرجات الـpipeline في `data/cube.json`.

## المشكلة

بائع على ماركت بليس يقدر ينزّل بيانات طلباته ولسه مش عارف إيه اللي بيحصل: الإيراد والشحن والمدفوعات في تلات ملفات،
والملغي مخفي جوه حالة الطلب، وكل داشبورد بيشيل سطور في الهدوء. النسخة المفيدة بتوضح الفلوس مقسّمة صح، وبتحافظ على
الشحن بره إيراد الأصناف، وبتقول بالظبط شالت كام سطر وليه.

## إيه اللي اتبنى

داشبورد على 98,207 طلب Olist حقيقي (2017-01 لِـ2018-08) من 99,441 سطر خام، والـ1,234 طلب الملغي أو غير المتاح
والـ297 اللي بره المدى محسوبين. جوه المدى: إيراد أصناف R$13,449,529.68، وشحن R$2,234,177.06، ومدفوعات
R$15,687,157.17، ومتوسط طلب R$137، و8.1% توصيل متأخر، ومتوسط توصيل 12.5 يوم. أربع شاشات — نظرة عامة، الولايات،
التوصيل، الدفع — بفلاتر ولاية وفئة ومدى شهور، وجدول بترتيب وتصدير CSV.

## إزاي مبني

`pipeline.py` بيوصل الملفات الستة في مكعب؛ والداشبورد صفحة ثابتة في `docs/` على GitHub Pages؛ وتطبيق FastAPI بيقدم
نفس الأرقام وبيخزن ملاحظات الولايات. التفاصيل في `docs/ARCHITECTURE.md` والقرارات في `docs/DECISIONS.md`.

## أصعب الحاجات، وإيه اللي اتعمل فيها

**تلات إجماليات مش متطابقة، بالقصد.** المدفوعات فيها قسائم وأقساط مسجلة على مستوى الطلب، فمستحيل تتساوى مع إيراد
الأصناف + الشحن غير لو اخترعنا توزيع لكل طلب. المكعب بيعرض التلاتة واختبار بيتأكد من إجمالي المدفوعات على ملف
المدفوعات.

**أثر تنضيف بدل فلتر.** الداشبورد بيقول شال كام سطر وليه؛ والمراجع يقدر يجمع الأرقام ويرجع لـ99,441.

**اختبارات بتتخطى بدل ما تكدب.** الملفات الخام من Kaggle ومش في الريبو، فاختبارات المصدر بتتخطى نفسها لو الملفات مش
موجودة، والثوابت (الإجماليات، المدى، late ≤ delivered) بتشتغل دايمًا. والـREADME بيقول مين فيهم إيه.

**اسم اتصحّح.** الريبو مسمّى على الداتا اللي بيستخدمها (Olist) مش على اسم المتجر اللي بدأ بيه؛ والـREADME بيقول ده
بالنص.

## الأرقام، مقاسة

| المقياس | الرقم | مصدره |
| --- | --- | --- |
| الاختبارات | 53 (44 unit و9 end-to-end)، صفر فاشل | `status.json`، 19 ديسمبر 2026 |
| التغطية | 81.1% في statements وbranches وfunctions وlines | ملخص التغطية لنفس التشغيل |
| زمن الاستجابة | p95 = 34.4 مللي على 200 طلب، صفر أخطاء | اختبار الضغط في نفس التشغيل |
| البيانات | 98,207 طلب من 99,441 خام | مخرجات `pipeline.py` والـREADME |
| الفلوس في المدى | R$13,449,529.68 أصناف، R$2,234,177.06 شحن، R$15,687,157.17 مدفوعات | `data/cube.json` |

## اللي مش موجود بالقصد

مفيش تنبؤ ولا محرك توصيات: الطلب كان مراجعة. مفيش تسوية كانت هتحتاج اختراع توزيع. مفيش اختبار استعادة مسجل، ومفيش
بيئة staging بقاعدة بيانات خاصة.
