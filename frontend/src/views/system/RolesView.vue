<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  createRole,
  listPermissions,
  listRoles,
  updateRole,
  updateRolePermissions,
  type PermissionRow,
  type RoleRow,
} from '@/api/system'

const rows = ref<RoleRow[]>([])
const permissions = ref<PermissionRow[]>([])

async function load() {
  const body = await listRoles()
  rows.value = body.data
}

// ---- 新建/编辑 ----
const editDialog = ref(false)
const saving = ref(false)
const editForm = reactive({ id: 0, code: '', name: '', description: '' })

function openCreate() {
  Object.assign(editForm, { id: 0, code: '', name: '', description: '' })
  editDialog.value = true
}

function openEdit(row: RoleRow) {
  Object.assign(editForm, {
    id: row.id,
    code: row.code,
    name: row.name,
    description: row.description ?? '',
  })
  editDialog.value = true
}

async function saveEdit() {
  saving.value = true
  try {
    if (editForm.id) {
      await updateRole(editForm.id, { name: editForm.name, description: editForm.description || undefined })
    } else {
      await createRole({
        code: editForm.code,
        name: editForm.name,
        description: editForm.description || undefined,
      })
    }
    ElMessage.success('已保存')
    editDialog.value = false
    load()
  } finally {
    saving.value = false
  }
}

// ---- 分配权限（按模块分组勾选）----
const permDialog = ref(false)
const permForm = reactive({ id: 0, name: '', codes: [] as string[] })

const permModules = () => {
  const groups = new Map<string, PermissionRow[]>()
  for (const p of permissions.value) {
    if (!groups.has(p.module)) groups.set(p.module, [])
    groups.get(p.module)!.push(p)
  }
  return [...groups.entries()]
}

function openPermissions(row: RoleRow) {
  Object.assign(permForm, { id: row.id, name: row.name, codes: [...row.permission_codes] })
  permDialog.value = true
}

async function savePermissions() {
  await updateRolePermissions(permForm.id, permForm.codes)
  ElMessage.success('权限已更新（对应用户重新登录后生效）')
  permDialog.value = false
  load()
}

onMounted(async () => {
  const body = await listPermissions()
  permissions.value = body.data
  load()
})
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-button v-permission="'role:create'" type="success" @click="openCreate">新建角色</el-button>
    </div>

    <el-table :data="rows" border>
      <el-table-column prop="code" label="编码" width="140" />
      <el-table-column prop="name" label="名称" width="140" />
      <el-table-column prop="description" label="描述" min-width="160" />
      <el-table-column label="权限数" width="90">
        <template #default="{ row }">{{ row.permission_codes.length }}</template>
      </el-table-column>
      <el-table-column label="操作" width="160">
        <template #default="{ row }">
          <el-button v-permission="'role:update'" link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button v-permission="'role:update'" link type="primary" @click="openPermissions(row)">分配权限</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-card>

  <el-dialog v-model="editDialog" :title="editForm.id ? '编辑角色' : '新建角色'" width="480px">
    <el-form label-width="90px">
      <el-form-item label="编码" required>
        <el-input v-model="editForm.code" :disabled="!!editForm.id" placeholder="小写字母、数字、连字符" />
      </el-form-item>
      <el-form-item label="名称" required>
        <el-input v-model="editForm.name" />
      </el-form-item>
      <el-form-item label="描述">
        <el-input v-model="editForm.description" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="editDialog = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="saveEdit">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="permDialog" :title="`分配权限：${permForm.name}`" width="560px">
    <el-checkbox-group v-model="permForm.codes">
      <div v-for="[moduleName, perms] in permModules()" :key="moduleName" class="module">
        <div class="module-title">{{ moduleName }}</div>
        <el-checkbox v-for="p in perms" :key="p.id" :value="p.code" :label="p.code" />
      </div>
    </el-checkbox-group>
    <template #footer>
      <el-button @click="permDialog = false">取消</el-button>
      <el-button type="primary" @click="savePermissions">保存</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.toolbar {
  margin-bottom: 12px;
}
.module {
  margin-bottom: 12px;
}
.module-title {
  font-weight: 600;
  margin-bottom: 4px;
  color: #606266;
}
</style>
