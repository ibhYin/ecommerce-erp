import { apiGet } from './http'

export interface DashboardSummary {
  today_order_count: number
  today_sales_amount: string
  pending_ship_count: number
  low_stock_count: number
}

export interface TrendPoint {
  date: string
  order_count: number
  sales_amount: string
}

export function fetchSummary() {
  return apiGet<DashboardSummary>('/dashboard/summary')
}

export function fetchTrend(days: number) {
  return apiGet<{ days: number; points: TrendPoint[] }>('/dashboard/trend', { days })
}
