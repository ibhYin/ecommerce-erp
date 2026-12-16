import { apiGet, apiPost, type Page } from './http'

export interface SalesOrderItem {
  id: number
  sku_id: number
  sku_code: string
  sku_name: string
  qty: number
  price: string
  returned_qty: number
}

export interface SalesOrderRow {
  id: number
  so_no: string
  shop_id: number
  warehouse_id: number
  status: string
  source: string
  platform_order_no: string | null
  total_amount: string
  total_qty: number
  created_at: string
}

export interface SalesOrderDetail extends SalesOrderRow {
  receiver_name: string | null
  receiver_phone: string | null
  receiver_address: string | null
  remark: string | null
  logistics_company: string | null
  tracking_no: string | null
  audited_at: string | null
  shipped_at: string | null
  completed_at: string | null
  cancelled_at: string | null
  items: SalesOrderItem[]
}

export const SO_STATUS_LABELS: Record<string, string> = {
  pending: '待审核',
  audited: '已审核',
  shipped: '已发货',
  completed: '已完成',
  cancelled: '已取消',
}

export function listSalesOrders(params: Record<string, unknown>) {
  return apiGet<Page<SalesOrderRow>>('/sales-orders', params)
}

export function getSalesOrder(id: number) {
  return apiGet<SalesOrderDetail>(`/sales-orders/${id}`)
}

export function createSalesOrder(data: Record<string, unknown>, idempotencyKey: string) {
  return apiPost<SalesOrderDetail>('/sales-orders', data, {
    headers: { 'Idempotency-Key': idempotencyKey },
  })
}

export function auditSalesOrder(id: number) {
  return apiPost<SalesOrderDetail>(`/sales-orders/${id}/audit`)
}

export function shipSalesOrder(id: number, data: { logistics_company: string; tracking_no: string }) {
  return apiPost<SalesOrderDetail>(`/sales-orders/${id}/ship`, data)
}

export function completeSalesOrder(id: number) {
  return apiPost<SalesOrderDetail>(`/sales-orders/${id}/complete`)
}

export function cancelSalesOrder(id: number, reason: string) {
  return apiPost<SalesOrderDetail>(`/sales-orders/${id}/cancel`, { reason })
}
