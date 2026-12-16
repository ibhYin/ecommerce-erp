import { apiGet } from './http'

export interface DashboardSummary {
  today_order_count: number
  today_sales_amount: string
  pending_ship_count: number
  low_stock_count: number
}

export function fetchSummary() {
  return apiGet<DashboardSummary>('/dashboard/summary')
}
