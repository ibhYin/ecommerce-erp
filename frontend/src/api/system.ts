import { apiGet, apiPost, apiPut, type Page } from './http'

export interface UserRow {
  id: number
  username: string
  real_name: string | null
  phone: string | null
  is_active: boolean
  role_ids: number[]
}

export interface RoleRow {
  id: number
  code: string
  name: string
  description: string | null
  permission_codes: string[]
}

export interface PermissionRow {
  id: number
  code: string
  name: string
  module: string
}

export interface AuditLogRow {
  id: number
  user_id: number
  username: string
  action: string
  resource_type: string
  resource_id: string | null
  request_id: string | null
  method: string
  path: string
  status_code: number
  created_at: string
}

export function listUsers(params: Record<string, unknown>) {
  return apiGet<Page<UserRow>>('/users', params)
}

export function createUser(data: Record<string, unknown>) {
  return apiPost<UserRow>('/users', data)
}

export function updateUser(id: number, data: Record<string, unknown>) {
  return apiPut<UserRow>(`/users/${id}`, data)
}

export function updateUserRoles(id: number, roleIds: number[]) {
  return apiPut<UserRow>(`/users/${id}/roles`, { role_ids: roleIds })
}

export function updateUserPassword(id: number, newPassword: string) {
  return apiPut(`/users/${id}/password`, { new_password: newPassword })
}

export function listRoles() {
  return apiGet<RoleRow[]>('/roles')
}

export function createRole(data: Record<string, unknown>) {
  return apiPost<RoleRow>('/roles', data)
}

export function updateRole(id: number, data: Record<string, unknown>) {
  return apiPut<RoleRow>(`/roles/${id}`, data)
}

export function updateRolePermissions(id: number, codes: string[]) {
  return apiPut<RoleRow>(`/roles/${id}/permissions`, { permission_codes: codes })
}

export function listPermissions() {
  return apiGet<PermissionRow[]>('/permissions')
}

export function listAuditLogs(params: Record<string, unknown>) {
  return apiGet<Page<AuditLogRow>>('/audit-logs', params)
}
