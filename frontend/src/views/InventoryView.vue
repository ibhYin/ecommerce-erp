<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import {
  BIZ_TYPE_LABELS,
  listInventory,
  listTxns,
  type InventoryRow,
  type TxnRow,
} from '@/api/inventory'
import { listWarehouses, type Warehouse } from '@/api/master'

const rows = ref<InventoryRow[]>([])
const total = ref(0)
const query = reactive({
  page: 1,
  page_size: 20,
  sku_code: '',
  sku_name: '',
  warehouse_id: undefined as number | undefined,
  low_stock: false,
})
const warehouses = ref<Warehouse[]>([])

async function load() {
  const body = await listInventory({
    page: query.page,
    page_size: query.page_size,
    sku_code: query.sku_code || undefined,
    sku_name: query.sku_name || undefined,
    warehouse_id: query.warehouse_id,
    low_stock: query.low_stock ? 1 : undefined,
  })
  rows.value = body.data.items
  total.value = body.data.total
}

function search() {
  query.page = 1
  load()
}

// ---- 流水抽屉 ----
const drawer = ref(false)
const current = ref<InventoryRow | null>(null)
const txns = ref<TxnRow[]>([])
const txnTotal = ref(0)
const txnQuery = reactive({ page: 1, page_size: 10 })

async function openTxns(row: InventoryRow) {
  current.value = row
  txnQuery.page = 1
  drawer.value = true
  await loadTxns()
}

async function loadTxns() {
  if (!current.value) return
  const body = await listTxns({
    page: txnQuery.page,
    page_size: txnQuery.page_size,
    sku_id: current.value.sku_id,
    warehouse_id: current.value.warehouse_id,
  })
  txns.value = body.data.items
  txnTotal.value = body.data.total
}

function isLow(row: InventoryRow) {
  return row.qty_available < row.safe_stock
}

onMounted(async () => {
  const body = await listWarehouses({ page_size: 100 })
  warehouses.value = body.data.items
  load()
})
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="query.sku_code" placeholder="SKU 编码" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-input v-model="query.sku_name" placeholder="SKU 名称" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-select
        v-model="query.warehouse_id"
        placeholder="仓库"
        clearable
        class="filter"
        @change="search"
      >
        <el-option v-for="w in warehouses" :key="w.id" :value="w.id" :label="w.name" />
      </el-select>
      <el-checkbox v-model="query.low_stock" label="只看低库存" @change="search" />
      <el-button type="primary" @click="search">查询</el-button>
    </div>

    <el-table :data="rows" border @row-click="openTxns">
      <el-table-column prop="sku_code" label="SKU 编码" width="140" />
      <el-table-column prop="sku_name" label="名称" min-width="160" />
      <el-table-column prop="warehouse_name" label="仓库" width="140" />
      <el-table-column prop="unit" label="单位" width="70" />
      <el-table-column label="可用库存" width="110">
        <template #default="{ row }">
          <span :class="{ low: isLow(row) }">{{ row.qty_available }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="qty_locked" label="锁定库存" width="110" />
      <el-table-column prop="safe_stock" label="安全库存" width="100" />
    </el-table>
    <el-pagination
      v-model:current-page="query.page"
      class="pager"
      layout="total, prev, pager, next"
      :total="total"
      :page-size="query.page_size"
      @current-change="load"
    />
    <p class="hint">点击行查看该 SKU 在此仓库的库存流水</p>
  </el-card>

  <el-drawer v-model="drawer" :title="current ? `${current.sku_name} · ${current.warehouse_name} 流水` : '库存流水'" size="60%">
    <el-table :data="txns" border>
      <el-table-column label="时间" width="170">
        <template #default="{ row }">{{ row.created_at.replace('T', ' ').slice(0, 19) }}</template>
      </el-table-column>
      <el-table-column label="业务类型" width="110">
        <template #default="{ row }">{{ BIZ_TYPE_LABELS[row.biz_type] ?? row.biz_type }}</template>
      </el-table-column>
      <el-table-column prop="biz_no" label="业务单号" width="180" />
      <el-table-column label="可用变动" width="90">
        <template #default="{ row }">
          <span :class="row.qty_available_change < 0 ? 'neg' : 'pos'">
            {{ row.qty_available_change > 0 ? '+' : '' }}{{ row.qty_available_change }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="锁定变动" width="90">
        <template #default="{ row }">
          <span :class="row.qty_locked_change < 0 ? 'neg' : 'pos'">
            {{ row.qty_locked_change > 0 ? '+' : '' }}{{ row.qty_locked_change }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="变动后（可用/锁定）" min-width="130">
        <template #default="{ row }">{{ row.qty_available_after }} / {{ row.qty_locked_after }}</template>
      </el-table-column>
    </el-table>
    <el-pagination
      v-model:current-page="txnQuery.page"
      class="pager"
      layout="total, prev, pager, next"
      :total="txnTotal"
      :page-size="txnQuery.page_size"
      @current-change="loadTxns"
    />
  </el-drawer>
</template>

<style scoped>
.toolbar {
  display: flex;
  gap: 12px;
  margin-bottom: 12px;
}
.filter {
  width: 180px;
}
.pager {
  margin-top: 12px;
  justify-content: flex-end;
}
.hint {
  color: #909399;
  font-size: 12px;
}
.low {
  color: #f56c6c;
  font-weight: 600;
}
.pos {
  color: #67c23a;
}
.neg {
  color: #f56c6c;
}
</style>
