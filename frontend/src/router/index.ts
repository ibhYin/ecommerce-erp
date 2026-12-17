import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { title: '登录' },
    },
    {
      path: '/',
      component: () => import('@/layouts/AdminLayout.vue'),
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/DashboardView.vue'),
          meta: { title: '工作台' },
        },
        {
          path: 'products',
          name: 'products',
          component: () => import('@/views/ProductsView.vue'),
          meta: { title: '商品管理' },
        },
        {
          path: 'inventory',
          name: 'inventory',
          component: () => import('@/views/InventoryView.vue'),
          meta: { title: '库存查询' },
        },
        {
          path: 'purchase-orders',
          name: 'purchase-orders',
          component: () => import('@/views/PurchaseOrdersView.vue'),
          meta: { title: '采购单' },
        },
        {
          path: 'sales-orders',
          name: 'sales-orders',
          component: () => import('@/views/SalesOrdersView.vue'),
          meta: { title: '销售订单' },
        },
        {
          path: 'return-orders',
          name: 'return-orders',
          component: () => import('@/views/ReturnOrdersView.vue'),
          meta: { title: '售后单' },
        },
        {
          path: 'platform-orders',
          name: 'platform-orders',
          component: () => import('@/views/PlatformOrdersView.vue'),
          meta: { title: '平台订单' },
        },
        {
          path: 'system/users',
          name: 'system-users',
          component: () => import('@/views/system/UsersView.vue'),
          meta: { title: '用户管理' },
        },
        {
          path: 'system/roles',
          name: 'system-roles',
          component: () => import('@/views/system/RolesView.vue'),
          meta: { title: '角色管理' },
        },
        {
          path: 'system/audit-logs',
          name: 'system-audit-logs',
          component: () => import('@/views/system/AuditLogsView.vue'),
          meta: { title: '操作日志' },
        },
      ],
    },
  ],
})

// 路由守卫：未登录跳 /login；已登录访问 /login 跳工作台
router.beforeEach((to) => {
  const auth = useAuthStore()
  if (to.name !== 'login' && !auth.isLoggedIn) {
    return { name: 'login' }
  }
  if (to.name === 'login' && auth.isLoggedIn) {
    return { name: 'dashboard' }
  }
  document.title = to.meta.title ? `${to.meta.title} - 电商ERP` : '电商ERP'
})

export default router
