import { apiGet, apiPost, type Page } from './http'

export interface ReturnOrderRow {
  id: number
  rt_no: string
  sales_order_id: number
  status: string
  reason: string
  refund_amount: string
  total_qty: number
  created_at: string
}

export interface ReturnOrderDetail extends ReturnOrderRow {
  shop_id: number
  warehouse_id: number
  reject_reason: string | null
  approved_at: string | null
  received_at: string | null
  refunded_at: string | null
  closed_at: string | null
  rejected_at: string | null
  items: { id: number; sales_order_item_id: number; sku_id: number; qty: number }[]
}

export const RT_STATUS_LABELS: Record<string, string> = {
  applied: '待审核',
  approved: '已审核',
  received: '已收货',
  refunded: '已退款',
  closed: '已关闭',
  rejected: '已驳回',
}

export function listReturnOrders(params: Record<string, unknown>) {
  return apiGet<Page<ReturnOrderRow>>('/return-orders', params)
}

export function getReturnOrder(id: number) {
  return apiGet<ReturnOrderDetail>(`/return-orders/${id}`)
}

export function createReturnOrder(data: {
  sales_order_id: number
  reason: string
  items: { sales_order_item_id: number; qty: number }[]
}) {
  return apiPost<ReturnOrderDetail>('/return-orders', data)
}

export function approveReturnOrder(id: number) {
  return apiPost<ReturnOrderDetail>(`/return-orders/${id}/approve`)
}

export function receiveReturnOrder(id: number) {
  return apiPost<ReturnOrderDetail>(`/return-orders/${id}/receive`)
}

export function refundReturnOrder(id: number) {
  return apiPost<ReturnOrderDetail>(`/return-orders/${id}/refund`)
}

export function rejectReturnOrder(id: number, reason: string) {
  return apiPost<ReturnOrderDetail>(`/return-orders/${id}/reject`, { reason })
}
