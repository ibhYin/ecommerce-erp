<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { fetchSummary, type DashboardSummary } from '@/api/dashboard'

const summary = ref<DashboardSummary | null>(null)

onMounted(async () => {
  const body = await fetchSummary()
  summary.value = body.data
})

const cards = [
  { key: 'today_order_count', label: '今日订单数', value: () => String(summary.value?.today_order_count ?? '-') },
  { key: 'today_sales_amount', label: '今日销售额', value: () => summary.value?.today_sales_amount ?? '-' },
  { key: 'pending_ship_count', label: '待发货订单', value: () => String(summary.value?.pending_ship_count ?? '-') },
  { key: 'low_stock_count', label: '低库存 SKU', value: () => String(summary.value?.low_stock_count ?? '-') },
]
</script>

<template>
  <el-row :gutter="16">
    <el-col v-for="c in cards" :key="c.key" :span="6">
      <el-card class="stat-card">
        <div class="stat-label">{{ c.label }}</div>
        <div class="stat-value">{{ c.value() }}</div>
      </el-card>
    </el-col>
  </el-row>
  <el-card class="tip-card">
    <el-empty description="近 7 天趋势图在 Phase 5 补全" :image-size="80" />
  </el-card>
</template>

<style scoped>
.stat-card {
  margin-bottom: 16px;
}
.stat-label {
  color: #909399;
  font-size: 13px;
}
.stat-value {
  font-size: 28px;
  font-weight: 600;
  margin-top: 8px;
}
</style>
