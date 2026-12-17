<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  listPlatformOrders,
  RAW_STATUS_LABELS,
  retryPlatformOrder,
  type PlatformOrderRow,
} from '@/api/platform'

const rows = ref<PlatformOrderRow[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20, status: '' })

const STATUS_OPTIONS = Object.entries(RAW_STATUS_LABELS).map(([value, label]) => ({
  value,
  label,
}))

async function load() {
  const body = await listPlatformOrders({
    page: query.page,
    page_size: query.page_size,
    status: query.status || undefined,
  })
  rows.value = body.data.items
  total.value = body.data.total
}

function search() {
  query.page = 1
  load()
}

async function onRetry(row: PlatformOrderRow) {
  const body = await retryPlatformOrder(row.id)
  if (body.data.status === 'audited') {
    ElMessage.success('重试成功：订单已审核入库')
  } else {
    ElMessage.success('重试成功：订单已导入')
  }
  load()
}

onMounted(load)
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-select v-model="query.status" placeholder="状态" clearable class="filter" @change="search">
        <el-option v-for="o in STATUS_OPTIONS" :key="o.value" :value="o.value" :label="o.label" />
      </el-select>
      <el-button type="primary" @click="search">查询</el-button>
      <span class="hint">Celery worker 每 60 秒自动拉取平台新订单；导入失败的单可人工重试</span>
    </div>

    <el-table :data="rows" border>
      <el-table-column prop="platform_order_no" label="平台单号" width="210" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag :type="row.status === 'failed' ? 'danger' : 'success'">
            {{ RAW_STATUS_LABELS[row.status] ?? row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="销售订单" width="110">
        <template #default="{ row }">
          <span v-if="row.sales_order_id">#{{ row.sales_order_id }}</span>
          <span v-else>-</span>
        </template>
      </el-table-column>
      <el-table-column prop="error_msg" label="失败原因" min-width="200" />
      <el-table-column label="拉取时间" min-width="170">
        <template #default="{ row }">
          {{ row.pulled_at ? row.pulled_at.replace('T', ' ').slice(0, 19) : '-' }}
        </template>
      </el-table-column>
      <el-table-column label="操作" width="100">
        <template #default="{ row }">
          <el-button
            v-if="row.status === 'failed' || !row.sales_order_id"
            v-permission="'platform_order:retry'"
            link
            type="primary"
            @click="onRetry(row)"
          >
            重试
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination
      v-model:current-page="query.page"
      class="pager"
      layout="total, prev, pager, next"
      :total="total"
      :page-size="query.page_size"
      @current-change="load"
    />
  </el-card>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 12px;
}
.filter {
  width: 180px;
}
.hint {
  color: #909399;
  font-size: 12px;
}
.pager {
  margin-top: 12px;
  justify-content: flex-end;
}
</style>
