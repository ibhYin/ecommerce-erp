import { apiGet, type Page } from './http'

export interface InventoryRow {
  id: number
  sku_id: number
  warehouse_id: number
  sku_code: string
  sku_name: string
  unit: string
  safe_stock: number
  warehouse_name: string
  qty_available: number
  qty_locked: number
}

export interface TxnRow {
  id: number
  sku_id: number
  warehouse_id: number
  sku_code: string
  sku_name: string
  warehouse_name: string
  biz_type: string
  biz_no: string
  qty_available_change: number
  qty_locked_change: number
  qty_available_after: number
  qty_locked_after: number
  created_at: string
}

export function listInventory(params: Record<string, unknown>) {
  return apiGet<Page<InventoryRow>>('/inventory', params)
}

export function listTxns(params: Record<string, unknown>) {
  return apiGet<Page<TxnRow>>('/inventory/txns', params)
}

export const BIZ_TYPE_LABELS: Record<string, string> = {
  purchase_receipt: '采购入库',
  sales_lock: '销售锁库',
  sales_release: '销售释放',
  sales_deduct: '发货扣减',
  return_in: '退货回补',
}
