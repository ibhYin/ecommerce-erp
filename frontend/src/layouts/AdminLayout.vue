<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import http from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const menus = [
  { path: '/', title: '工作台', permission: 'dashboard:read' },
  { path: '/products', title: '商品管理', permission: 'sku:read' },
  { path: '/inventory', title: '库存查询', permission: 'inventory:read' },
  { path: '/purchase-orders', title: '采购单', permission: 'purchase_order:read' },
  { path: '/sales-orders', title: '销售订单', permission: 'sales_order:read' },
  { path: '/return-orders', title: '售后单', permission: 'return_order:read' },
  { path: '/platform-orders', title: '平台订单', permission: 'platform_order:read' },
  { path: '/system/users', title: '用户管理', permission: 'user:read' },
  { path: '/system/roles', title: '角色管理', permission: 'role:read' },
  { path: '/system/audit-logs', title: '操作日志', permission: 'audit_log:read' },
]
const visibleMenus = computed(() => menus.filter((m) => auth.hasPermission(m.permission)))
const activeMenu = computed(() => route.path)

async function onLogout() {
  try {
    await http.post('/auth/logout') // 无状态 JWT，成功即可
  } catch {
    // 忽略登出接口失败，本地状态照样清
  }
  auth.logout()
  ElMessage.success('已退出登录')
  router.push({ name: 'login' })
}
</script>

<template>
  <el-container class="layout">
    <el-aside width="200px">
      <div class="brand">电商ERP</div>
      <el-menu :default-active="activeMenu" router class="menu">
        <el-menu-item v-for="m in visibleMenus" :key="m.path" :index="m.path">
          {{ m.title }}
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="header">
        <span class="title">{{ route.meta.title }}</span>
        <el-dropdown>
          <span class="user">{{ auth.user?.real_name || auth.user?.username }}</span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="onLogout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.layout {
  height: 100vh;
}
.brand {
  height: 56px;
  line-height: 56px;
  text-align: center;
  font-size: 18px;
  font-weight: 600;
  color: #fff;
  background: #1f2d3d;
}
.menu {
  border-right: none;
}
.header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #e4e7ed;
}
.title {
  font-size: 16px;
  font-weight: 600;
}
.user {
  cursor: pointer;
  color: #409eff;
}
.main {
  background: #f5f7fa;
}
</style>
