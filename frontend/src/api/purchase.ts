import { apiGet, apiPost, type Page } from './http'

export interface PurchaseOrderItem {
  id: number
  sku_id: number
  sku_code: string
  sku_name: string
  qty: number
  received_qty: number
  price: string
}

export interface PurchaseOrderRow {
  id: number
  po_no: string
  supplier_id: number
  warehouse_id: number
  status: string
  total_amount: string
  created_at: string
}

export interface PurchaseOrderDetail extends PurchaseOrderRow {
  remark: string | null
  submitted_at: string | null
  approved_at: string | null
  completed_at: string | null
  items: PurchaseOrderItem[]
}

export const PO_STATUS_LABELS: Record<string, string> = {
  draft: '草稿',
  submitted: '已提交',
  approved: '已审批',
  partially_received: '部分收货',
  completed: '已完成',
  cancelled: '已取消',
}

export function listPurchaseOrders(params: Record<string, unknown>) {
  return apiGet<Page<PurchaseOrderRow>>('/purchase-orders', params)
}

export function getPurchaseOrder(id: number) {
  return apiGet<PurchaseOrderDetail>(`/purchase-orders/${id}`)
}

export function createPurchaseOrder(data: Record<string, unknown>) {
  return apiPost<PurchaseOrderDetail>('/purchase-orders', data)
}

export function submitPurchaseOrder(id: number) {
  return apiPost<PurchaseOrderDetail>(`/purchase-orders/${id}/submit`)
}

export function approvePurchaseOrder(id: number) {
  return apiPost<PurchaseOrderDetail>(`/purchase-orders/${id}/approve`)
}

export function cancelPurchaseOrder(id: number) {
  return apiPost<PurchaseOrderDetail>(`/purchase-orders/${id}/cancel`)
}

export function receivePurchaseOrder(id: number, items: { purchase_order_item_id: number; qty: number }[]) {
  return apiPost(`/purchase-orders/${id}/receipts`, { items })
}
