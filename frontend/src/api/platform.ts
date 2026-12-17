import { apiGet, apiPost, type Page } from './http'

export interface PlatformOrderRow {
  id: number
  shop_id: number
  platform_order_no: string
  status: string
  sales_order_id: number | null
  error_msg: string | null
  pulled_at: string | null
  imported_at: string | null
  created_at: string
}

export const RAW_STATUS_LABELS: Record<string, string> = {
  imported: '已导入',
  failed: '导入失败',
}

export function listPlatformOrders(params: Record<string, unknown>) {
  return apiGet<Page<PlatformOrderRow>>('/platform-orders', params)
}

export function retryPlatformOrder(id: number) {
  return apiPost<{ status: string }>(`/platform-orders/${id}/retry`)
}
