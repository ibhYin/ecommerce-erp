<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  auditSalesOrder,
  cancelSalesOrder,
  completeSalesOrder,
  createSalesOrder,
  getSalesOrder,
  listSalesOrders,
  SO_STATUS_LABELS,
  shipSalesOrder,
  type SalesOrderDetail,
  type SalesOrderRow,
} from '@/api/sales'
import { listShops, listSkus, listWarehouses, type Shop, type Sku, type Warehouse } from '@/api/master'

// ---- 列表 ----
const rows = ref<SalesOrderRow[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20, so_no: '', status: '' })

const STATUS_OPTIONS = Object.entries(SO_STATUS_LABELS).map(([value, label]) => ({ value, label }))

async function load() {
  const body = await listSalesOrders({
    page: query.page,
    page_size: query.page_size,
    so_no: query.so_no || undefined,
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
const shops = ref<Shop[]>([])
const warehouses = ref<Warehouse[]>([])
const skus = ref<Sku[]>([])
const createDialog = ref(false)
const creating = ref(false)
const form = reactive({
  shop_id: 0,
  warehouse_id: 0,
  receiver_name: '',
  receiver_phone: '',
  receiver_address: '',
  remark: '',
  items: [{ sku_id: 0, qty: 1 }] as { sku_id: number; qty: number }[],
})

function formValid() {
  return (
    form.shop_id > 0 &&
    form.warehouse_id > 0 &&
    form.items.length > 0 &&
    form.items.every((i) => i.sku_id > 0 && i.qty > 0)
  )
}

function openCreate() {
  Object.assign(form, {
    shop_id: shops.value[0]?.id ?? 0,
    warehouse_id: warehouses.value[0]?.id ?? 0,
    receiver_name: '',
    receiver_phone: '',
    receiver_address: '',
    remark: '',
    items: [{ sku_id: 0, qty: 1 }],
  })
  createDialog.value = true
}

function addItem() {
  form.items.push({ sku_id: 0, qty: 1 })
}

function removeItem(index: number) {
  if (form.items.length > 1) form.items.splice(index, 1)
}

async function saveCreate() {
  creating.value = true
  try {
    // 幂等键由前端生成：网络重试/重复点击不会重复建单
    await createSalesOrder(
      {
        shop_id: form.shop_id,
        warehouse_id: form.warehouse_id,
        receiver_name: form.receiver_name || undefined,
        receiver_phone: form.receiver_phone || undefined,
        receiver_address: form.receiver_address || undefined,
        remark: form.remark || undefined,
        items: form.items,
      },
      crypto.randomUUID(),
    )
    ElMessage.success('销售订单已创建')
    createDialog.value = false
    search()
  } finally {
    creating.value = false
  }
}

// ---- 详情与操作 ----
const drawer = ref(false)
const detail = ref<SalesOrderDetail | null>(null)

async function openDetail(row: SalesOrderRow) {
  const body = await getSalesOrder(row.id)
  detail.value = body.data
  drawer.value = true
}

async function refreshDetail() {
  if (!detail.value) return
  const body = await getSalesOrder(detail.value.id)
  detail.value = body.data
}

async function onAudit() {
  if (!detail.value) return
  await auditSalesOrder(detail.value.id)
  ElMessage.success('审核完成，库存已锁定')
  await refreshDetail()
  load()
}

const shipDialog = ref(false)
const shipForm = reactive({ logistics_company: '', tracking_no: '' })

function openShip() {
  Object.assign(shipForm, { logistics_company: '', tracking_no: '' })
  shipDialog.value = true
}

async function saveShip() {
  if (!detail.value) return
  if (!shipForm.logistics_company || !shipForm.tracking_no) {
    ElMessage.warning('请填写物流公司与运单号')
    return
  }
  await shipSalesOrder(detail.value.id, { ...shipForm })
  ElMessage.success('发货完成，锁定库存已扣减')
  shipDialog.value = false
  await refreshDetail()
  load()
}

async function onComplete() {
  if (!detail.value) return
  await completeSalesOrder(detail.value.id)
  ElMessage.success('订单已完成')
  await refreshDetail()
  load()
}

async function onCancel() {
  if (!detail.value) return
  const { value } = await ElMessageBox.prompt('请输入取消原因', '取消订单', {
    inputPattern: /.+/,
    inputErrorMessage: '取消原因不能为空',
  })
  await cancelSalesOrder(detail.value.id, value)
  ElMessage.success('订单已取消，锁定的库存已释放')
  await refreshDetail()
  load()
}

onMounted(async () => {
  const [sh, wh, sk] = await Promise.all([
    listShops({ page_size: 100 }),
    listWarehouses({ page_size: 100 }),
    listSkus({ page_size: 100 }),
  ])
  shops.value = sh.data.items
  warehouses.value = wh.data.items
  skus.value = sk.data.items
  load()
})
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="query.so_no" placeholder="单号" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-select v-model="query.status" placeholder="状态" clearable class="filter" @change="search">
        <el-option v-for="o in STATUS_OPTIONS" :key="o.value" :value="o.value" :label="o.label" />
      </el-select>
      <el-button type="primary" @click="search">查询</el-button>
      <el-button v-permission="'sales_order:create'" type="success" @click="openCreate">
        新建销售订单
      </el-button>
    </div>

    <el-table :data="rows" border @row-click="openDetail">
      <el-table-column prop="so_no" label="单号" width="190" />
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag :type="row.status === 'cancelled' ? 'danger' : 'primary'">
            {{ SO_STATUS_LABELS[row.status] ?? row.status }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="来源" width="90">
        <template #default="{ row }">{{ row.source === 'platform' ? '平台' : '手工' }}</template>
      </el-table-column>
      <el-table-column prop="total_qty" label="件数" width="80" />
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

  <el-dialog v-model="createDialog" title="新建销售订单" width="720px">
    <el-form label-width="90px">
      <el-form-item label="店铺" required>
        <el-select v-model="form.shop_id" style="width: 100%">
          <el-option v-for="s in shops" :key="s.id" :value="s.id" :label="s.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="发货仓库" required>
        <el-select v-model="form.warehouse_id" style="width: 100%">
          <el-option v-for="w in warehouses" :key="w.id" :value="w.id" :label="w.name" />
        </el-select>
      </el-form-item>
      <el-form-item label="收件人">
        <el-input v-model="form.receiver_name" />
      </el-form-item>
      <el-form-item label="电话">
        <el-input v-model="form.receiver_phone" />
      </el-form-item>
      <el-form-item label="地址">
        <el-input v-model="form.receiver_address" />
      </el-form-item>
      <el-form-item label="明细" required>
        <el-table :data="form.items" border size="small">
          <el-table-column label="SKU" min-width="260">
            <template #default="{ row }">
              <el-select v-model="row.sku_id" filterable>
                <el-option v-for="s in skus" :key="s.id" :value="s.id" :label="`${s.sku_code} ${s.name}`" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="150">
            <template #default="{ row }">
              <el-input-number v-model="row.qty" :min="1" />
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
      <el-button type="primary" :loading="creating" :disabled="!formValid()" @click="saveCreate">
        创建
      </el-button>
    </template>
  </el-dialog>

  <el-drawer v-model="drawer" :title="detail?.so_no" size="62%">
    <template v-if="detail">
      <div class="detail-actions">
        <el-tag>{{ SO_STATUS_LABELS[detail.status] ?? detail.status }}</el-tag>
        <el-button
          v-if="detail.status === 'pending'"
          v-permission="'sales_order:audit'"
          type="primary"
          @click="onAudit"
        >审核</el-button>
        <el-button
          v-if="detail.status === 'audited'"
          v-permission="'sales_order:ship'"
          type="success"
          @click="openShip"
        >发货</el-button>
        <el-button
          v-if="detail.status === 'shipped'"
          v-permission="'sales_order:complete'"
          type="primary"
          @click="onComplete"
        >完成</el-button>
        <el-button
          v-if="detail.status === 'pending' || detail.status === 'audited'"
          v-permission="'sales_order:cancel'"
          type="danger"
          @click="onCancel"
        >取消</el-button>
      </div>
      <el-descriptions :column="2" border class="detail-meta">
        <el-descriptions-item label="收件人">{{ detail.receiver_name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="电话">{{ detail.receiver_phone || '-' }}</el-descriptions-item>
        <el-descriptions-item label="地址" :span="2">{{ detail.receiver_address || '-' }}</el-descriptions-item>
        <el-descriptions-item label="物流公司">{{ detail.logistics_company || '-' }}</el-descriptions-item>
        <el-descriptions-item label="运单号">{{ detail.tracking_no || '-' }}</el-descriptions-item>
        <el-descriptions-item label="总金额">{{ detail.total_amount }}（{{ detail.total_qty }} 件）</el-descriptions-item>
        <el-descriptions-item label="备注">{{ detail.remark || '-' }}</el-descriptions-item>
      </el-descriptions>
      <el-table :data="detail.items" border>
        <el-table-column prop="sku_code" label="SKU 编码" width="130" />
        <el-table-column prop="sku_name" label="名称" min-width="140" />
        <el-table-column prop="qty" label="数量" width="80" />
        <el-table-column prop="price" label="单价" width="100" />
        <el-table-column prop="returned_qty" label="已退货" width="80" />
      </el-table>
    </template>
  </el-drawer>

  <el-dialog v-model="shipDialog" title="发货" width="420px">
    <el-form label-width="90px">
      <el-form-item label="物流公司" required>
        <el-input v-model="shipForm.logistics_company" placeholder="顺丰 / 中通 / 圆通…" />
      </el-form-item>
      <el-form-item label="运单号" required>
        <el-input v-model="shipForm.tracking_no" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="shipDialog = false">取消</el-button>
      <el-button type="primary" @click="saveShip">确认发货</el-button>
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
