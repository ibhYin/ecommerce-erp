import axios, { type AxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'

/** 后端统一响应体 {code, message, data}：成功 code=0，出错 code=HTTP 状态码 */
export interface ApiBody<T = unknown> {
  code: number
  message: string
  data: T
}

/** 分页返回结构 */
export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

const http = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
})

// 请求拦截：自动带 Authorization
http.interceptors.request.use((config) => {
  const token = localStorage.getItem('erp_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// 响应拦截：拆统一响应体；code != 0 弹错误并 reject；401 跳登录
http.interceptors.response.use(
  (resp) => {
    const body = resp.data as ApiBody
    if (body.code !== 0) {
      ElMessage.error(body.message || '请求失败')
      return Promise.reject(new Error(body.message))
    }
    return body as unknown as typeof resp
  },
  (err) => {
    const status = err.response?.status
    const body = err.response?.data as ApiBody | undefined
    if (status === 401) {
      localStorage.removeItem('erp_access_token')
      localStorage.removeItem('erp_user')
      if (router.currentRoute.value.name !== 'login') {
        router.push({ name: 'login' })
        ElMessage.error('登录已过期，请重新登录')
      }
    } else {
      ElMessage.error(body?.message || err.message || '网络错误')
    }
    return Promise.reject(err)
  },
)

export async function apiGet<T = unknown>(
  url: string,
  params?: Record<string, unknown>,
): Promise<ApiBody<T>> {
  return http.get(url, { params }) as unknown as Promise<ApiBody<T>>
}

export async function apiPost<T = unknown>(
  url: string,
  data?: unknown,
  config?: AxiosRequestConfig,
): Promise<ApiBody<T>> {
  return http.post(url, data, config) as unknown as Promise<ApiBody<T>>
}

export async function apiPut<T = unknown>(
  url: string,
  data?: unknown,
): Promise<ApiBody<T>> {
  return http.put(url, data) as unknown as Promise<ApiBody<T>>
}

export default http
