/** The shapes the API actually returns, so a renamed field is a compile error rather than a blank cell. */

export interface Kpis {
  orders: number;
  item_revenue: number;
  avg_order_value: number;
  late_rate: number;
  avg_delivery_days: number;
  avg_review: number;
}

export interface CategoryRow {
  category: string;
  revenue: number;
  items: number;
}

export interface StateRow {
  state: string;
  orders: number;
  revenue: number;
  late_rate: number;
}

export interface PaymentRow {
  type: string;
  value: number;
}

/** One answer from /api/overview. */
export interface Overview {
  kpi: Kpis;
  categories: CategoryRow[];
  states: StateRow[];
  payments: PaymentRow[];
}

/** One row from /api/state-notes. */
export interface StateNote {
  state: string;
  orders: number;
  revenue: number;
  body: string;
  created_at: string;
}

export interface StateNotesResponse {
  notes: StateNote[];
}

/** The shape a failed request answers with. */
export interface ErrorBody {
  detail?: string;
}
