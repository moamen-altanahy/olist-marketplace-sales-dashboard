# Multi-market e-commerce sales dashboard (Olist, Brazil)

A sales dashboard built on **98,207 real orders** from the Olist Brazilian e-commerce public dataset (2017-01 to 2018-08). No generated rows, no placeholder numbers: every figure on the page is computed from the published CSVs by `pipeline.py`.

**Live:** https://olist-marketplace-sales-dashboard.vercel.app — the dashboard served by the API over the PostgreSQL fact tables. Every figure is a SQL aggregate, and the status page at /status is rendered by the same service.

**Static copy (fallback only):** https://moamen-altanahy.github.io/olist-marketplace-sales-dashboard/ reads the published JSON cube, so it can drift from the database. Use it only if the app is unreachable.

> Note on naming: this is not the "Noor Store" project. It uses Olist data, so it is named after what it actually is.

## Dataset

- Source: Olist Brazilian E-Commerce Public Dataset, published on Kaggle by Olist — https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
- Licence: CC BY-NC-SA 4.0
- Files used: `olist_orders_dataset.csv`, `olist_order_items_dataset.csv`, `olist_order_payments_dataset.csv`, `olist_products_dataset.csv`, `product_category_name_translation.csv`, `olist_customers_dataset.csv`
- Size: 99,441 orders, 27 states, 74 product categories; 111,752 order items inside the cube

## What the dashboard does

| Tab | What it shows | Computed from |
| --- | --- | --- |
| Overview (نظرة عامة) | Orders, item revenue, average order value, monthly revenue trend, top 10 categories, top 10 states | `cube.json` built by `pipeline.py` |
| States (الولايات) | Revenue and orders per state, late-delivery rate per state | orders + customers |
| Delivery (التوصيل) | Late-delivery share per month, average delivery days, review score trend | order delivered vs estimated dates, reviews |
| Payments (الدفع) | Payment value by type (boleto, credit card, debit card, voucher) and month | payments table |

Filters: state, category, month range. Every KPI, chart and table recomputes from the filtered slice; the table is sortable and exports CSV.

## Cleaning rules (all counted, none hidden)

- 99,441 raw orders; 1,234 dropped for status `canceled` (625) or `unavailable` (609) because they carry no delivered value
- 297 kept-status orders fall outside the 2017-01 to 2018-08 window (2016 orders and 2018-09+) and are excluded from the cube
- **98,207 orders** kept, **97,910** inside the window
- Item revenue = sum of `price`; freight kept separate so the two never mix
- Payment totals are checked against the payments CSV directly in the tests (R$15,687,157.17); they are not forced to equal item revenue + freight, because vouchers and installment rows are recorded at order level

Headline numbers in the window: item revenue **R$13,449,529.68**, freight **R$2,234,177.06**, payments **R$15,687,157.17**, average order value **R$137**, late deliveries **8.1%**, average delivery **12.5 days**.

## Run it

```bash
# 1. download the Olist CSVs into ./olist/ (links above)
# 2. build the cube
python3 pipeline.py          # writes data/cube.json and docs/data/cube.json
# 3. tests
python3 -m unittest tests.test_olist -v
# 4. open the site
python3 -m http.server 8000 --directory docs
```

Tests that need the raw CSVs skip themselves when `./olist/` is absent; the invariants (totals, index ranges, late <= delivered) always run.

## Files

```
pipeline.py            builds the cube from the CSVs
data/cube.json         pre-aggregated cube used by the page
docs/                  the published site (GitHub Pages)
docs/app.js            all rendering + filtering logic, no framework
tests/test_olist.py    9 tests
```

## العربية

لوحة مبيعات سوق إلكتروني متعدد البائعين (بيانات Olist البرازيلية الحقيقية) — 98,207 طلب حقيقي من يناير 2017 إلى أغسطس 2018، و27 ولاية و74 فئة منتجات.

كل رقم في الصفحة محسوب من ملفات البيانات المنشورة عبر `pipeline.py`، ولا توجد صفوف تجريبية ولا أرقام مُختلقة. التبويبات: نظرة عامة، الولايات، التوصيل، الدفع. الفلاتر (الولاية، الفئة، المدى الزمني) تعيد حساب كل المؤشرات والرسوم والجدول، والجدول قابل للترتيب ويصدّر CSV.

قواعد التنظيف مذكورة كلها بالأرقام: استبعاد 625 طلب ملغي و609 غير متاح، واستبعاد 297 طلب خارج النافذة الزمنية. الإيراد = مجموع أسعار المنتجات، والشحن محسوب منفصلًا.

**الرابط المباشر:** https://olist-marketplace-sales-dashboard.vercel.app — اللوحة يقدّمها الـ API من جداول الحقيقة في PostgreSQL، وكل رقم تجميع بـ SQL، وصفحة الحالة على /status يقدّمها نفس الخدمة.

**نسخة ثابتة للاحتياط فقط:** https://moamen-altanahy.github.io/olist-marketplace-sales-dashboard/ تقرأ ملف JSON المنشور، فقد تختلف عن قاعدة البيانات. استخدمها فقط إذا تعذّر الوصول للتطبيق.

المصدر: Olist Brazilian E-Commerce Public Dataset (Kaggle)، رخصة CC BY-NC-SA 4.0.

## Screenshots

`screenshots/s_ov.png`, `s_ge.png`, `s_de.png`, `s_pa.png` — captured at 390px wide.

## Live API
The live app (FastAPI on Vercel) serves the cube from `pipeline.py` with a state filter and CSV downloads under `/api/*.csv`; docs at `/docs`.
