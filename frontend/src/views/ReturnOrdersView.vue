<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  approveReturnOrder,
  getReturnOrder,
  listReturnOrders,
  RT_STATUS_LABELS,
  receiveReturnOrder,
  refundReturnOrder,
  rejectReturnOrder,
  createReturnOrder,
  type ReturnOrderDetail,
  type ReturnOrderRow,
} from '@/api/returnOrder'
import { listSalesOrders } from '@/api/sales'

// ---- 列表 ----
const rows = ref<ReturnOrderRow[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20, rt_no: '', status: '' })

const STATUS_OPTIONS = Object.entries(RT_STATUS_LABELS).map(([value, label]) => ({ value, label }))

async function load() {
  const body = await listReturnOrders({
    page: query.page,
    page_size: query.page_size,
    rt_no: query.rt_no || undefined,
    status: query.status || undefined,
  })
  rows.value = body.data.items
  total.value = body.data.total
}

function search() {
  query.page = 1
  load()
}

// ---- 新建（选一张已发货订单，填退货数量）----
const createDialog = ref(false)
const creating = ref(false)
const shippedOrders = ref<{ id: number; so_no: string }[]>([])
const createForm = reactive({
  sales_order_id: 0,
  reason: '',
  items: [] as { sales_order_item_id: number; sku_name: string; max_qty: number; qty: number }[],
})

async function openCreate() {
  const body = await listSalesOrders({ status: 'shipped', page_size: 50 })
  shippedOrders.value = body.data.items.map((o) => ({ id: o.id, so_no: o.so_no }))
  Object.assign(createForm, { sales_order_id: 0, reason: '', items: [] })
  createDialog.value = true
}

async function onPickOrder(soId: number) {
  createForm.items = []
  if (!soId) return
  const { getSalesOrder } = await import('@/api/sales')
  const detail = (await getSalesOrder(soId)).data
  createForm.items = detail.items.map((i) => ({
    sales_order_item_id: i.id,
    sku_name: `${i.sku_code} ${i.sku_name}`,
    max_qty: i.qty - i.returned_qty,
    qty: i.qty - i.returned_qty,
  }))
}

async function saveCreate() {
  if (!createForm.sales_order_id || !createForm.reason) {
    ElMessage.warning('请选择订单并填写退货原因')
    return
  }
  creating.value = true
  try {
    await createReturnOrder({
      sales_order_id: createForm.sales_order_id,
      reason: createForm.reason,
      items: createForm.items
        .filter((i) => i.qty > 0)
        .map((i) => ({ sales_order_item_id: i.sales_order_item_id, qty: i.qty })),
    })
    ElMessage.success('退货单已创建')
    createDialog.value = false
    search()
  } finally {
    creating.value = false
  }
}

// ---- 详情与操作 ----
const drawer = ref(false)
const detail = ref<ReturnOrderDetail | null>(null)

async function openDetail(row: ReturnOrderRow) {
  const body = await getReturnOrder(row.id)
  detail.value = body.data
  drawer.value = true
}

async function refreshDetail() {
  if (!detail.value) return
  const body = await getReturnOrder(detail.value.id)
  detail.value = body.data
}

async function onApprove() {
  if (!detail.value) return
  await approveReturnOrder(detail.value.id)
  ElMessage.success('退货单已审核')
  await refreshDetail()
  load()
}

async function onReceive() {
  if (!detail.value) return
  await receiveReturnOrder(detail.value.id)
  ElMessage.success('已收货，库存已回补')
  await refreshDetail()
  load()
}

async function onRefund() {
  if (!detail.value) return
  await refundReturnOrder(detail.value.id)
  ElMessage.success('已退款')
  await refreshDetail()
  load()
}

async function onReject() {
  if (!detail.value) return
  const { value } = await ElMessageBox.prompt('请输入驳回原因', '驳回退货单', {
    inputPattern: /.+/,
    inputErrorMessage: '驳回原因不能为空',
  })
  await rejectReturnOrder(detail.value.id, value)
  ElMessage.success('已驳回')
  await refreshDetail()
  load()
}

onMounted(load)
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="query.rt_no" placeholder="单号" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-select v-model="query.status" placeholder="状态" clearable class="filter" @change="search">
        <el-option v-for="o in STATUS_OPTIONS" :key="o.value" :value="o.value" :label="o.label" />
      </el-select>
      <el-button type="primary" @click="search">查询</el-button>
      <el-button v-permission="'return_order:create'" type="success" @click="openCreate">
        新建退货单
      </el-button>
    </div>

    <el-table :data="rows" border @row-click="openDetail">
      <el-table-column prop="rt_no" label="单号" width="190" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'rejected' ? 'danger' : 'primary'">
            {{ RT_STATUS_LABELS[row.status] ?? row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="reason" label="原因" min-width="160" />
      <el-table-column prop="total_qty" label="退货数" width="90" />
      <el-table-column prop="refund_amount" label="退款金额" width="120" />
      <el-table-column label="创建时间" min-width="170">
        <template #default="{ row }">{{ row.created_at.replace('T', ' ').slice(0, 19) }}</template>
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

  <el-dialog v-model="createDialog" title="新建退货单" width="680px">
    <el-form label-width="90px">
      <el-form-item label="已发货订单" required>
        <el-select
          v-model="createForm.sales_order_id"
          filterable
          placeholder="选择已发货订单"
          style="width: 100%"
          @change="onPickOrder"
        >
          <el-option v-for="o in shippedOrders" :key="o.id" :value="o.id" :label="o.so_no" />
        </el-select>
      </el-form-item>
      <el-form-item label="退货原因" required>
        <el-input v-model="createForm.reason" placeholder="质量问题 / 七天无理由…" />
      </el-form-item>
      <el-form-item label="退货明细">
        <el-table :data="createForm.items" border size="small">
          <el-table-column prop="sku_name" label="SKU" min-width="200" />
          <el-table-column label="可退数量" width="100">
            <template #default="{ row }">{{ row.max_qty }}</template>
          </el-table-column>
          <el-table-column label="本次退货" width="160">
            <template #default="{ row }">
              <el-input-number v-model="row.qty" :min="0" :max="row.max_qty" />
            </template>
          </el-table-column>
        </el-table>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="createDialog = false">取消</el-button>
      <el-button type="primary" :loading="creating" @click="saveCreate">创建</el-button>
    </template>
  </el-dialog>

  <el-drawer v-model="drawer" :title="detail?.rt_no" size="52%">
    <template v-if="detail">
      <div class="detail-actions">
        <el-tag>{{ RT_STATUS_LABELS[detail.status] ?? detail.status }}</el-tag>
        <el-button
          v-if="detail.status === 'applied'"
          v-permission="'return_order:approve'"
          type="primary"
          @click="onApprove"
        >审核</el-button>
        <el-button
          v-if="detail.status === 'approved'"
          v-permission="'return_order:receive'"
          type="success"
          @click="onReceive"
        >收货</el-button>
        <el-button
          v-if="detail.status === 'received'"
          v-permission="'return_order:refund'"
          type="warning"
          @click="onRefund"
        >退款</el-button>
        <el-button
          v-if="detail.status === 'applied' || detail.status === 'approved'"
          v-permission="'return_order:reject'"
          type="danger"
          @click="onReject"
        >驳回</el-button>
      </div>
      <el-descriptions :column="2" border class="detail-meta">
        <el-descriptions-item label="关联订单">#{{ detail.sales_order_id }}</el-descriptions-item>
        <el-descriptions-item label="退款金额">{{ detail.refund_amount }}</el-descriptions-item>
        <el-descriptions-item label="退货原因">{{ detail.reason }}</el-descriptions-item>
        <el-descriptions-item label="驳回原因">{{ detail.reject_reason || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detail.items" border>
        <el-table-column prop="sales_order_item_id" label="订单明细" width="110" />
        <el-table-column prop="qty" label="退货数量" width="110" />
      </el-table>
    </template>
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
.detail-actions {
  display: flex;
  gap: 12px;
  align-items: center;
  margin-bottom: 12px;
}
.detail-meta {
  margin-bottom: 12px;
}
</style>
