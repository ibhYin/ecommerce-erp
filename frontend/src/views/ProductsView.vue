<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import {
  createSku,
  createSpu,
  listSkus,
  listSpus,
  updateSku,
  updateSpu,
  type Sku,
  type Spu,
} from '@/api/master'

// ---- SPU ----
const spus = ref<Spu[]>([])
const spuTotal = ref(0)
const spuQuery = reactive({ page: 1, page_size: 10, keyword: '' })

const spuDialog = ref(false)
const spuForm = reactive({ id: 0, spu_code: '', name: '', category: '', brand: '' })
const spuFormRef = ref<FormInstance>()

const spuRules: FormRules = {
  spu_code: [{ required: true, message: '请输入 SPU 编码', trigger: 'blur' }],
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
}

async function loadSpus() {
  const body = await listSpus({ ...spuQuery })
  spus.value = body.data.items
  spuTotal.value = body.data.total
}

function openSpuCreate() {
  Object.assign(spuForm, { id: 0, spu_code: '', name: '', category: '', brand: '' })
  spuDialog.value = true
}

function openSpuEdit(row: Spu) {
  Object.assign(spuForm, {
    id: row.id,
    spu_code: row.spu_code,
    name: row.name,
    category: row.category ?? '',
    brand: row.brand ?? '',
  })
  spuDialog.value = true
}

async function saveSpu() {
  const valid = await spuFormRef.value?.validate().catch(() => false)
  if (!valid) return
  if (spuForm.id) {
    await updateSpu(spuForm.id, {
      name: spuForm.name,
      category: spuForm.category || null,
      brand: spuForm.brand || null,
    })
    ElMessage.success('SPU 已更新')
  } else {
    await createSpu({
      spu_code: spuForm.spu_code,
      name: spuForm.name,
      category: spuForm.category || null,
      brand: spuForm.brand || null,
    })
    ElMessage.success('SPU 已创建')
  }
  spuDialog.value = false
  loadSpus()
}

// ---- SKU ----
const skus = ref<Sku[]>([])
const skuTotal = ref(0)
const skuQuery = reactive({ page: 1, page_size: 10, keyword: '' })

const skuDialog = ref(false)
const skuForm = reactive({
  id: 0,
  spu_id: 0,
  sku_code: '',
  name: '',
  spec: '',
  unit: '件',
  cost_price: '0',
  sale_price: '0',
  safe_stock: 0,
})
const skuFormRef = ref<FormInstance>()

const skuRules: FormRules = {
  spu_id: [{ required: true, message: '请选择 SPU', trigger: 'change' }],
  sku_code: [{ required: true, message: '请输入 SKU 编码', trigger: 'blur' }],
  name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
  sale_price: [
    { required: true, message: '请输入售价', trigger: 'blur' },
    { pattern: /^\d+(\.\d{1,4})?$/, message: '必须是大于等于 0 的数字', trigger: 'blur' },
  ],
}

async function loadSkus() {
  const body = await listSkus({ ...skuQuery })
  skus.value = body.data.items
  skuTotal.value = body.data.total
}

function openSkuCreate() {
  Object.assign(skuForm, {
    id: 0,
    spu_id: spus.value[0]?.id ?? 0,
    sku_code: '',
    name: '',
    spec: '',
    unit: '件',
    cost_price: '0',
    sale_price: '0',
    safe_stock: 0,
  })
  skuDialog.value = true
}

function openSkuEdit(row: Sku) {
  Object.assign(skuForm, {
    id: row.id,
    spu_id: row.spu_id,
    sku_code: row.sku_code,
    name: row.name,
    spec: row.spec ?? '',
    unit: row.unit,
    cost_price: row.cost_price,
    sale_price: row.sale_price,
    safe_stock: row.safe_stock,
  })
  skuDialog.value = true
}

async function saveSku() {
  const valid = await skuFormRef.value?.validate().catch(() => false)
  if (!valid) return
  const common = {
    name: skuForm.name,
    spec: skuForm.spec || null,
    unit: skuForm.unit,
    cost_price: skuForm.cost_price,
    sale_price: skuForm.sale_price,
    safe_stock: skuForm.safe_stock,
  }
  if (skuForm.id) {
    await updateSku(skuForm.id, common)
    ElMessage.success('SKU 已更新')
  } else {
    await createSku({ spu_id: skuForm.spu_id, sku_code: skuForm.sku_code, ...common })
    ElMessage.success('SKU 已创建')
  }
  skuDialog.value = false
  loadSkus()
}

function spuName(spuId: number) {
  return spus.value.find((s) => s.id === spuId)?.name ?? `#${spuId}`
}

onMounted(() => {
  loadSpus()
  loadSkus()
})
</script>

<template>
  <el-card class="section">
    <template #header>
      <div class="card-header">
        <span>SPU（商品）</span>
        <div>
          <el-input
            v-model="spuQuery.keyword"
            placeholder="编码 / 名称"
            clearable
            class="search"
            @keyup.enter="loadSpus"
            @clear="loadSpus"
          />
          <el-button v-permission="'spu:create'" type="primary" @click="openSpuCreate">
            新建 SPU
          </el-button>
        </div>
      </div>
    </template>
    <el-table :data="spus" border>
      <el-table-column prop="spu_code" label="编码" width="140" />
      <el-table-column prop="name" label="名称" min-width="160" />
      <el-table-column prop="category" label="分类" width="120" />
      <el-table-column prop="brand" label="品牌" width="120" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'">
            {{ row.status === 'active' ? '在售' : '停售' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="90">
        <template #default="{ row }">
          <el-button v-permission="'spu:update'" link type="primary" @click="openSpuEdit(row)">
            编辑
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination
      v-model:current-page="spuQuery.page"
      class="pager"
      layout="total, prev, pager, next"
      :total="spuTotal"
      :page-size="spuQuery.page_size"
      @current-change="loadSpus"
    />
  </el-card>

  <el-card class="section">
    <template #header>
      <div class="card-header">
        <span>SKU（单品）</span>
        <div>
          <el-input
            v-model="skuQuery.keyword"
            placeholder="编码 / 名称"
            clearable
            class="search"
            @keyup.enter="loadSkus"
            @clear="loadSkus"
          />
          <el-button v-permission="'sku:create'" type="primary" @click="openSkuCreate">
            新建 SKU
          </el-button>
        </div>
      </div>
    </template>
    <el-table :data="skus" border>
      <el-table-column prop="sku_code" label="编码" width="140" />
      <el-table-column label="所属 SPU" min-width="140">
        <template #default="{ row }">{{ spuName(row.spu_id) }}</template>
      </el-table-column>
      <el-table-column prop="name" label="名称" min-width="160" />
      <el-table-column prop="spec" label="规格" width="100" />
      <el-table-column prop="unit" label="单位" width="70" />
      <el-table-column prop="cost_price" label="成本价" width="100" />
      <el-table-column prop="sale_price" label="售价" width="100" />
      <el-table-column prop="safe_stock" label="安全库存" width="90" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.status === 'active' ? 'success' : 'info'">
            {{ row.status === 'active' ? '在售' : '停售' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="90">
        <template #default="{ row }">
          <el-button v-permission="'sku:update'" link type="primary" @click="openSkuEdit(row)">
            编辑
          </el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination
      v-model:current-page="skuQuery.page"
      class="pager"
      layout="total, prev, pager, next"
      :total="skuTotal"
      :page-size="skuQuery.page_size"
      @current-change="loadSkus"
    />
  </el-card>

  <el-dialog v-model="spuDialog" :title="spuForm.id ? '编辑 SPU' : '新建 SPU'" width="480px">
    <el-form ref="spuFormRef" :model="spuForm" :rules="spuRules" label-width="90px">
      <el-form-item label="编码" prop="spu_code">
        <el-input v-model="spuForm.spu_code" :disabled="!!spuForm.id" placeholder="创建后不可修改" />
      </el-form-item>
      <el-form-item label="名称" prop="name">
        <el-input v-model="spuForm.name" />
      </el-form-item>
      <el-form-item label="分类">
        <el-input v-model="spuForm.category" />
      </el-form-item>
      <el-form-item label="品牌">
        <el-input v-model="spuForm.brand" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="spuDialog = false">取消</el-button>
      <el-button type="primary" @click="saveSpu">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="skuDialog" :title="skuForm.id ? '编辑 SKU' : '新建 SKU'" width="520px">
    <el-form ref="skuFormRef" :model="skuForm" :rules="skuRules" label-width="90px">
      <el-form-item label="SPU" prop="spu_id">
        <el-select v-model="skuForm.spu_id" :disabled="!!skuForm.id" style="width: 100%">
          <el-option v-for="s in spus" :key="s.id" :value="s.id" :label="`${s.spu_code} ${s.name}`" />
        </el-select>
      </el-form-item>
      <el-form-item label="编码" prop="sku_code">
        <el-input v-model="skuForm.sku_code" :disabled="!!skuForm.id" placeholder="创建后不可修改" />
      </el-form-item>
      <el-form-item label="名称" prop="name">
        <el-input v-model="skuForm.name" />
      </el-form-item>
      <el-form-item label="规格">
        <el-input v-model="skuForm.spec" />
      </el-form-item>
      <el-form-item label="单位">
        <el-input v-model="skuForm.unit" />
      </el-form-item>
      <el-form-item label="成本价">
        <el-input v-model="skuForm.cost_price" />
      </el-form-item>
      <el-form-item label="售价" prop="sale_price">
        <el-input v-model="skuForm.sale_price" />
      </el-form-item>
      <el-form-item label="安全库存">
        <el-input-number v-model="skuForm.safe_stock" :min="0" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="skuDialog = false">取消</el-button>
      <el-button type="primary" @click="saveSku">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.section {
  margin-bottom: 16px;
}
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.search {
  width: 200px;
  margin-right: 8px;
}
.pager {
  margin-top: 12px;
  justify-content: flex-end;
}
</style>
