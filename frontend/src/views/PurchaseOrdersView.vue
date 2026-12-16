<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  approvePurchaseOrder,
  cancelPurchaseOrder,
  createPurchaseOrder,
  getPurchaseOrder,
  listPurchaseOrders,
  PO_STATUS_LABELS,
  receivePurchaseOrder,
  submitPurchaseOrder,
  type PurchaseOrderDetail,
  type PurchaseOrderRow,
} from '@/api/purchase'
import { listSkus, listSuppliers, listWarehouses, type Sku, type Supplier, type Warehouse } from '@/api/master'

// ---- 列表 ----
const rows = ref<PurchaseOrderRow[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20, po_no: '', status: '' })

const STATUS_OPTIONS = Object.entries(PO_STATUS_LABELS).map(([value, label]) => ({ value, label }))

async function load() {
  const body = await listPurchaseOrders({
    page: query.page,
    page_size: query.page_size,
    po_no: query.po_no || undefined,
    status: query.status || undefined,
  })
  rows.value = body.data.items
  total.value = body.data.total
}

function search() {
  query.page = 1
  load()
}

// ---- 新建 ----
const suppliers = ref<Supplier[]>([])
const warehouses = ref<Warehouse[]>([])
const skus = ref<Sku[]>([])
const createDialog = ref(false)
const creating = ref(false)
const form = reactive({
  supplier_id: 0,
  warehouse_id: 0,
  remark: '',
  items: [{ sku_id: 0, qty: 1, price: '' }] as { sku_id: number; qty: number; price: string }[],
})

const canSubmitForm = computed(
  () => form.supplier_id > 0 && form.warehouse_id > 0 && form.items.every((i) => i.sku_id > 0 && i.qty > 0),
)

function openCreate() {
  Object.assign(form, {
    supplier_id: suppliers.value[0]?.id ?? 0,
    warehouse_id: warehouses.value[0]?.id ?? 0,
    remark: '',
    items: [{ sku_id: 0, qty: 1, price: '' }],
  })
  createDialog.value = true
}

function addItem() {
  form.items.push({ sku_id: 0, qty: 1, price: '' })
}

function removeItem(index: number) {
  if (form.items.length > 1) form.items.splice(index, 1)
}

async function saveCreate() {
  creating.value = true
  try {
    await createPurchaseOrder({
      supplier_id: form.supplier_id,
      warehouse_id: form.warehouse_id,
      remark: form.remark || undefined,
      items: form.items.map((i) => ({
        sku_id: i.sku_id,
        qty: i.qty,
        ...(i.price !== '' ? { price: i.price } : {}),
      })),
    })
    ElMessage.success('采购单已创建')
    createDialog.value = false
    search()
  } finally {
    creating.value = false
  }
}

// ---- 详情抽屉 ----
const drawer = ref(false)
const detail = ref<PurchaseOrderDetail | null>(null)

async function openDetail(row: PurchaseOrderRow) {
  const body = await getPurchaseOrder(row.id)
  detail.value = body.data
  drawer.value = true
}

async function onSubmit() {
  if (!detail.value) return
  await submitPurchaseOrder(detail.value.id)
  ElMessage.success('已提交')
  await refreshDetail()
  load()
}

async function onApprove() {
  if (!detail.value) return
  await approvePurchaseOrder(detail.value.id)
  ElMessage.success('已审批')
  await refreshDetail()
  load()
}

async function onCancel() {
  if (!detail.value) return
  await cancelPurchaseOrder(detail.value.id)
  ElMessage.success('已取消')
  await refreshDetail()
  load()
}

async function refreshDetail() {
  if (!detail.value) return
  const body = await getPurchaseOrder(detail.value.id)
  detail.value = body.data
}

// ---- 收货弹窗 ----
const receiveDialog = ref(false)
const receiving = ref(false)
const receiveQty = reactive<Record<number, number>>({})

function openReceive() {
  if (!detail.value) return
  Object.keys(receiveQty).forEach((k) => delete receiveQty[Number(k)])
  for (const item of detail.value.items) {
    receiveQty[item.id] = item.qty - item.received_qty
  }
  receiveDialog.value = true
}

async function saveReceive() {
  if (!detail.value) return
  const items = Object.entries(receiveQty)
    .map(([id, qty]) => ({ purchase_order_item_id: Number(id), qty }))
    .filter((i) => i.qty > 0)
  if (items.length === 0) {
    ElMessage.warning('收货数量至少为 1')
    return
  }
  receiving.value = true
  try {
    await receivePurchaseOrder(detail.value.id, items)
    ElMessage.success('收货完成')
    receiveDialog.value = false
    drawer.value = false
    load()
  } finally {
    receiving.value = false
  }
}

function skuLabel(skuId: number) {
  const s = skus.value.find((x) => x.id === skuId)
  return s ? `${s.sku_code} ${s.name}` : `#${skuId}`
}

onMounted(async () => {
  const [sup, wh, sk] = await Promise.all([
    listSuppliers({ page_size: 100 }),
    listWarehouses({ page_size: 100 }),
    listSkus({ page_size: 100 }),
  ])
  suppliers.value = sup.data.items
  warehouses.value = wh.data.items
  skus.value = sk.data.items
  load()
})
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="query.po_no" placeholder="单号" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-select v-model="query.status" placeholder="状态" clearable class="filter" @change="search">
        <el-option v-for="o in STATUS_OPTIONS" :key="o.value" :value="o.value" :label="o.label" />
      </el-select>
      <el-button type="primary" @click="search">查询</el-button>
      <el-button v-permission="'purchase_order:create'" type="success" @click="openCreate">
        新建采购单
      </el-button>
    </div>

    <el-table :data="rows" border @row-click="openDetail">
      <el-table-column prop="po_no" label="单号" width="190" />
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-tag>{{ PO_STATUS_LABELS[row.status] ?? row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="total_amount" label="总金额" width="120" />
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

  <el-dialog v-model="createDialog" title="新建采购单" width="720px">
    <el-form label-width="90px">
      <el-form-item label="供应商" required>
        <el-select v-model="form.supplier_id" style="width: 100%">
          <el-option v-for="s in suppliers" :key="s.id" :value="s.id" :label="s.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="收货仓库" required>
        <el-select v-model="form.warehouse_id" style="width: 100%">
          <el-option v-for="w in warehouses" :key="w.id" :value="w.id" :label="w.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="备注">
        <el-input v-model="form.remark" />
      </el-form-item>
      <el-form-item label="明细" required>
        <el-table :data="form.items" border size="small">
          <el-table-column label="SKU" min-width="220">
            <template #default="{ row }">
              <el-select v-model="row.sku_id" filterable>
                <el-option v-for="s in skus" :key="s.id" :value="s.id" :label="`${s.sku_code} ${s.name}`" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="130">
            <template #default="{ row }">
              <el-input-number v-model="row.qty" :min="1" />
            </template>
          </el-table-column>
          <el-table-column label="单价（留空取成本价）" width="150">
            <template #default="{ row }">
              <el-input v-model="row.price" placeholder="成本价" />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="70">
            <template #default="{ $index }">
              <el-button link type="danger" @click="removeItem($index)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-button class="add-item" link type="primary" @click="addItem">+ 加一行</el-button>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="createDialog = false">取消</el-button>
      <el-button type="primary" :loading="creating" :disabled="!canSubmitForm" @click="saveCreate">
        创建
      </el-button>
    </template>
  </el-dialog>

  <el-drawer v-model="drawer" :title="detail?.po_no" size="62%">
    <template v-if="detail">
      <div class="detail-actions">
        <el-tag>{{ PO_STATUS_LABELS[detail.status] ?? detail.status }}</el-tag>
        <el-button
          v-if="detail.status === 'draft'"
          v-permission="'purchase_order:submit'"
          type="primary"
          @click="onSubmit"
        >提交</el-button>
        <el-button
          v-if="detail.status === 'submitted'"
          v-permission="'purchase_order:approve'"
          type="primary"
          @click="onApprove"
        >审批</el-button>
        <el-button
          v-if="detail.status === 'approved' || detail.status === 'partially_received'"
          v-permission="'purchase_order:receive'"
          type="success"
          @click="openReceive"
        >收货</el-button>
        <el-button
          v-if="['draft', 'submitted', 'approved'].includes(detail.status)"
          v-permission="'purchase_order:cancel'"
          type="danger"
          @click="onCancel"
        >取消</el-button>
      </div>
      <el-descriptions :column="2" border class="detail-meta">
        <el-descriptions-item label="总金额">{{ detail.total_amount }}</el-descriptions-item>
        <el-descriptions-item label="备注">{{ detail.remark || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detail.items" border>
        <el-table-column prop="sku_code" label="SKU 编码" width="130" />
        <el-table-column prop="sku_name" label="名称" min-width="140" />
        <el-table-column prop="qty" label="采购数" width="90" />
        <el-table-column prop="received_qty" label="已收数" width="90" />
        <el-table-column prop="price" label="单价" width="100" />
      </el-table>
    </template>
  </el-drawer>

  <el-dialog v-model="receiveDialog" title="收货入库" width="480px">
    <el-table :data="detail?.items ?? []" border>
      <el-table-column prop="sku_name" label="SKU" min-width="140" />
      <el-table-column label="待收数量" width="100">
        <template #default="{ row }">{{ row.qty - row.received_qty }}</template>
      </el-table-column>
      <el-table-column label="本次收货" width="150">
        <template #default="{ row }">
          <el-input-number v-model="receiveQty[row.id]" :min="0" :max="row.qty - row.received_qty" />
        </template>
      </el-table-column>
    </el-table>
    <template #footer>
      <el-button @click="receiveDialog = false">取消</el-button>
      <el-button type="primary" :loading="receiving" @click="saveReceive">确认收货</el-button>
    </template>
  </el-dialog>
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
.add-item {
  margin-top: 8px;
}
</style>
