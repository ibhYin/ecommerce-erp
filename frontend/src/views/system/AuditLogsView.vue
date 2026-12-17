<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { listAuditLogs, type AuditLogRow } from '@/api/system'

const rows = ref<AuditLogRow[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20, user_id: undefined as number | undefined, action: '' })

async function load() {
  const body = await listAuditLogs({
    page: query.page,
    page_size: query.page_size,
    user_id: query.user_id,
    action: query.action || undefined,
  })
  rows.value = body.data.items
  total.value = body.data.total
}

function search() {
  query.page = 1
  load()
}

onMounted(load)
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="query.user_id" placeholder="用户 ID" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-input v-model="query.action" placeholder="动作（如 user:create）" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-button type="primary" @click="search">查询</el-button>
    </div>

    <el-table :data="rows" border>
      <el-table-column label="时间" width="170">
        <template #default="{ row }">{{ row.created_at.replace('T', ' ').slice(0, 19) }}</template>
      </el-table-column>
      <el-table-column prop="username" label="操作人" width="110" />
      <el-table-column prop="action" label="动作" width="190" />
      <el-table-column label="对象" width="140">
        <template #default="{ row }">{{ row.resource_type }}#{{ row.resource_id ?? '-' }}</template>
      </el-table-column>
      <el-table-column label="请求" min-width="220">
        <template #default="{ row }">{{ row.method }} {{ row.path }}</template>
      </el-table-column>
      <el-table-column prop="status_code" label="状态码" width="90" />
      <el-table-column prop="request_id" label="request_id" min-width="180" />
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
  margin-bottom: 12px;
}
.filter {
  width: 200px;
}
.pager {
  margin-top: 12px;
  justify-content: flex-end;
}
</style>
