import type { Directive } from 'vue'
import { useAuthStore } from '@/stores/auth'

/**
 * 按钮级权限：v-permission="'sku:create'" 或 v-permission="['sku:create', 'sku:update']"。
 * 无权限时直接移除元素（挂载时判断一次，权限变更需刷新页面）。
 */
const permission: Directive<HTMLElement, string | string[]> = {
  mounted(el, binding) {
    const auth = useAuthStore()
    const required = Array.isArray(binding.value) ? binding.value : [binding.value]
    if (!required.some((code) => auth.hasPermission(code))) {
      el.parentElement?.removeChild(el)
    }
  },
}

export default permission
