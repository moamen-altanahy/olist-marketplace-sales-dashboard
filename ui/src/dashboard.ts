import { byId, fmt, type Fmt } from "./format.js";
import type { CategoryRow, Overview, PaymentRow, StateRow } from "./types.js";

interface KpiDef {
  label: string;
  fmt: Fmt;
  value: (d: Overview) => number | string;
}

interface ColDef<R> {
  k: keyof R & string;
  label: string;
  fmt: Fmt;
}

interface TableDef<R> {
  title: string;
  rows: (d: Overview) => R[];
  limit: number;
  cols: ColDef<R>[];
}

interface DownloadDef {
  label: string;
  href: () => string;
}

const stateValue = (): string => byId<HTMLSelectElement>("state").value;

const kpis: KpiDef[] = [
  { label: "الطلبات", fmt: "num", value: (d) => d.kpi.orders },
  { label: "إيراد المنتجات R$", fmt: "money", value: (d) => d.kpi.item_revenue },
  { label: "متوسط قيمة الطلب R$", fmt: "money", value: (d) => d.kpi.avg_order_value },
  { label: "نسبة التأخير", fmt: "pct", value: (d) => d.kpi.late_rate },
  { label: "متوسط أيام التوصيل", fmt: "", value: (d) => d.kpi.avg_delivery_days },
  { label: "متوسط التقييم", fmt: "", value: (d) => d.kpi.avg_review },
];

const tables: (TableDef<CategoryRow> | TableDef<StateRow> | TableDef<PaymentRow>)[] = [
  {
    title: "أعلى 10 فئات إيرادا",
    rows: (d) => d.categories,
    limit: 10,
    cols: [
      { k: "category", label: "الفئة", fmt: "" },
      { k: "revenue", label: "الإيراد R$", fmt: "money" },
      { k: "items", label: "القطع", fmt: "num" },
    ],
  },
  {
    title: "أعلى الولايات",
    rows: (d) => d.states,
    limit: 10,
    cols: [
      { k: "state", label: "الولاية", fmt: "" },
      { k: "orders", label: "الطلبات", fmt: "num" },
      { k: "revenue", label: "الإيراد R$", fmt: "money" },
      { k: "late_rate", label: "التأخير", fmt: "pct" },
    ],
  },
  {
    title: "طرق الدفع",
    rows: (d) => d.payments,
    limit: 6,
    cols: [
      { k: "type", label: "الطريقة", fmt: "" },
      { k: "value", label: "القيمة R$", fmt: "money" },
    ],
  },
];

const downloads: DownloadDef[] = [
  { label: "تنزيل الولايات (CSV)", href: () => `/api/states.csv?state=${encodeURIComponent(stateValue())}` },
  { label: "تنزيل الفئات (CSV)", href: () => `/api/categories.csv?state=${encodeURIComponent(stateValue())}` },
  { label: "تنزيل الشهري (CSV)", href: () => `/api/monthly.csv?state=${encodeURIComponent(stateValue())}` },
];

function renderError(): void {
  byId("kpis").innerHTML = '<div class="kpi"><b>!</b><span>تعذر تحميل البيانات</span></div>';
  byId("tables").innerHTML = '<p style="padding:12px">تعذر تحميل الجداول، جرّب تحديث الصفحة.</p>';
}

function renderKpis(data: Overview): void {
  const host = byId("kpis");
  host.innerHTML = "";
  for (const def of kpis) {
    const el = document.createElement("div");
    el.className = "kpi";
    el.innerHTML = `<b>${fmt(def.value(data), def.fmt)}</b><span>${def.label}</span>`;
    host.appendChild(el);
  }
}

function renderTables(data: Overview): void {
  const host = byId("tables");
  host.innerHTML = "";
  for (const def of tables) {
    const heading = document.createElement("h2");
    heading.textContent = def.title;
    host.appendChild(heading);

    const rows = (def.rows(data) ?? []).slice(0, def.limit);
    const table = document.createElement("table");
    let html = "<tr>" + def.cols.map((c) => `<th>${c.label}</th>`).join("") + "</tr>";
    for (const row of rows) {
      const cells = def.cols.map((c) => {
        const value = (row as unknown as Record<string, unknown>)[c.k];
        return `<td>${fmt(value, c.fmt)}</td>`;
      });
      html += "<tr>" + cells.join("") + "</tr>";
    }
    table.innerHTML = html;
    host.appendChild(table);
  }
}

function renderDownloads(): void {
  const host = byId("dls");
  host.innerHTML = "";
  for (const def of downloads) {
    const a = document.createElement("a");
    a.className = "dl";
    a.textContent = def.label;
    a.href = def.href();
    host.appendChild(a);
  }
}

export async function load(): Promise<void> {
  let data: Overview;
  try {
    const response = await fetch(`/api/overview?state=${encodeURIComponent(stateValue())}`);
    if (!response.ok) throw new Error(String(response.status));
    data = (await response.json()) as Overview;
  } catch {
    renderError();
    return;
  }
  renderKpis(data);
  renderTables(data);
  renderDownloads();
}

export function bind(): void {
  byId<HTMLSelectElement>("state").addEventListener("change", () => {
    void load();
  });
}
