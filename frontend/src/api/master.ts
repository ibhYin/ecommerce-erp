import { apiGet, apiPost, apiPut, type Page } from './http'

export interface Spu {
  id: number
  spu_code: string
  name: string
  category: string | null
  brand: string | null
  status: string
}

export interface Sku {
  id: number
  spu_id: number
  sku_code: string
  name: string
  spec: string | null
  unit: string
  cost_price: string
  sale_price: string
  safe_stock: number
  status: string
}

export interface Warehouse {
  id: number
  code: string
  name: string
  is_active: boolean
}

export interface Supplier {
  id: number
  code: string
  name: string
  contact: string | null
  phone: string | null
}

export function listSpus(params: Record<string, unknown>) {
  return apiGet<Page<Spu>>('/spus', params)
}

export function createSpu(data: Record<string, unknown>) {
  return apiPost<Spu>('/spus', data)
}

export function updateSpu(id: number, data: Record<string, unknown>) {
  return apiPut<Spu>(`/spus/${id}`, data)
}

export function listSkus(params: Record<string, unknown>) {
  return apiGet<Page<Sku>>('/skus', params)
}

export function createSku(data: Record<string, unknown>) {
  return apiPost<Sku>('/skus', data)
}

export function updateSku(id: number, data: Record<string, unknown>) {
  return apiPut<Sku>(`/skus/${id}`, data)
}

export function listWarehouses(params?: Record<string, unknown>) {
  return apiGet<Page<Warehouse>>('/warehouses', params)
}

export function listSuppliers(params?: Record<string, unknown>) {
  return apiGet<Page<Supplier>>('/suppliers', params)
}

export function listShops(params?: Record<string, unknown>) {
  return apiGet<Page<Shop>>('/shops', params)
}

export interface Shop {
  id: number
  code: string
  name: string
  platform: string
  is_active: boolean
}
