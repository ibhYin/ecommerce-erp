<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import * as echarts from 'echarts'
import { fetchSummary, fetchTrend, type DashboardSummary } from '@/api/dashboard'
import { listInventory, type InventoryRow } from '@/api/inventory'

const summary = ref<DashboardSummary | null>(null)
const lowStockRows = ref<InventoryRow[]>([])
const chartEl = ref<HTMLDivElement>()
let chart: echarts.ECharts | null = null

onMounted(async () => {
  const summaryBody = await fetchSummary()
  summary.value = summaryBody.data

  // 近 7 天趋势折线图
  const trendBody = await fetchTrend(7)
  const points = trendBody.data.points
  chart = echarts.init(chartEl.value!)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: points.map((p) => p.date) },
    yAxis: [{ type: 'value', name: '订单数' }, { type: 'value', name: '销售额' }],
    series: [
      { name: '订单数', type: 'line', smooth: true, data: points.map((p) => p.order_count) },
      {
        name: '销售额',
        type: 'line',
        smooth: true,
        yAxisIndex: 1,
        data: points.map((p) => Number(p.sales_amount)),
      },
    ],
  })

  // 低库存列表
  const lowBody = await listInventory({ low_stock: 1, page_size: 10 })
  lowStockRows.value = lowBody.data.items
})

onBeforeUnmount(() => {
  chart?.dispose()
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

  <el-row :gutter="16">
    <el-col :span="14">
      <el-card>
        <template #header>近 7 天趋势</template>
        <div ref="chartEl" class="chart"></div>
      </el-card>
    </el-col>
    <el-col :span="10">
      <el-card>
        <template #header>低库存预警（可用 &lt; 安全库存）</template>
        <el-table :data="lowStockRows" size="small" border>
          <el-table-column prop="sku_code" label="SKU 编码" width="130" />
          <el-table-column prop="sku_name" label="名称" min-width="120" />
          <el-table-column prop="qty_available" label="可用" width="80" />
          <el-table-column prop="safe_stock" label="安全库存" width="90" />
        </el-table>
        <el-empty v-if="lowStockRows.length === 0" description="暂无低库存商品" :image-size="60" />
      </el-card>
    </el-col>
  </el-row>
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
.chart {
  height: 320px;
}
</style>
