<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createUser,
  listRoles,
  listUsers,
  updateUser,
  updateUserPassword,
  updateUserRoles,
  type RoleRow,
  type UserRow,
} from '@/api/system'

const rows = ref<UserRow[]>([])
const total = ref(0)
const query = reactive({ page: 1, page_size: 20, keyword: '' })
const roles = ref<RoleRow[]>([])

async function load() {
  const body = await listUsers({ ...query })
  rows.value = body.data.items
  total.value = body.data.total
}

function search() {
  query.page = 1
  load()
}

const roleNames = (roleIds: number[]) =>
  roleIds.map((id) => roles.value.find((r) => r.id === id)?.name ?? `#${id}`).join('、')

// ---- 新建 ----
const createDialog = ref(false)
const creating = ref(false)
const createForm = reactive({
  username: '',
  password: '',
  real_name: '',
  phone: '',
  role_ids: [] as number[],
})

function openCreate() {
  Object.assign(createForm, { username: '', password: '', real_name: '', phone: '', role_ids: [] })
  createDialog.value = true
}

async function saveCreate() {
  creating.value = true
  try {
    await createUser({
      username: createForm.username,
      password: createForm.password,
      real_name: createForm.real_name || undefined,
      phone: createForm.phone || undefined,
      role_ids: createForm.role_ids,
    })
    ElMessage.success('用户已创建')
    createDialog.value = false
    load()
  } finally {
    creating.value = false
  }
}

// ---- 编辑 ----
const editDialog = ref(false)
const editForm = reactive({ id: 0, real_name: '', phone: '', is_active: true })

function openEdit(row: UserRow) {
  Object.assign(editForm, {
    id: row.id,
    real_name: row.real_name ?? '',
    phone: row.phone ?? '',
    is_active: row.is_active,
  })
  editDialog.value = true
}

async function saveEdit() {
  await updateUser(editForm.id, {
    real_name: editForm.real_name || undefined,
    phone: editForm.phone || undefined,
    is_active: editForm.is_active,
  })
  ElMessage.success('已保存')
  editDialog.value = false
  load()
}

// ---- 分配角色 ----
const roleDialog = ref(false)
const roleForm = reactive({ id: 0, username: '', role_ids: [] as number[] })

function openRoles(row: UserRow) {
  Object.assign(roleForm, { id: row.id, username: row.username, role_ids: [...row.role_ids] })
  roleDialog.value = true
}

async function saveRoles() {
  await updateUserRoles(roleForm.id, roleForm.role_ids)
  ElMessage.success('角色已更新')
  roleDialog.value = false
  load()
}

// ---- 重置密码 ----
async function onResetPassword(row: UserRow) {
  const { value } = await ElMessageBox.prompt(`为 ${row.username} 设置新密码（至少 6 位）`, '重置密码', {
    inputPattern: /^.{6,}$/,
    inputErrorMessage: '密码至少 6 位',
  })
  await updateUserPassword(row.id, value)
  ElMessage.success('密码已重置')
}

onMounted(async () => {
  const body = await listRoles()
  roles.value = body.data
  load()
})
</script>

<template>
  <el-card>
    <div class="toolbar">
      <el-input v-model="query.keyword" placeholder="用户名 / 姓名" clearable class="filter" @keyup.enter="search" @clear="search" />
      <el-button type="primary" @click="search">查询</el-button>
      <el-button v-permission="'user:create'" type="success" @click="openCreate">新建用户</el-button>
    </div>

    <el-table :data="rows" border>
      <el-table-column prop="username" label="用户名" width="140" />
      <el-table-column prop="real_name" label="姓名" width="120" />
      <el-table-column prop="phone" label="手机号" width="140" />
      <el-table-column label="角色" min-width="160">
        <template #default="{ row }">{{ roleNames(row.role_ids) || '-' }}</template>
      </el-table-column>
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'">{{ row.is_active ? '启用' : '停用' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220">
        <template #default="{ row }">
          <el-button v-permission="'user:update'" link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button v-permission="'user:update'" link type="primary" @click="openRoles(row)">分配角色</el-button>
          <el-button v-permission="'user:update'" link type="warning" @click="onResetPassword(row)">重置密码</el-button>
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

  <el-dialog v-model="createDialog" title="新建用户" width="480px">
    <el-form label-width="90px">
      <el-form-item label="用户名" required>
        <el-input v-model="createForm.username" placeholder="字母、数字、下划线" />
      </el-form-item>
      <el-form-item label="密码" required>
        <el-input v-model="createForm.password" type="password" show-password />
      </el-form-item>
      <el-form-item label="姓名">
        <el-input v-model="createForm.real_name" />
      </el-form-item>
      <el-form-item label="手机号">
        <el-input v-model="createForm.phone" />
      </el-form-item>
      <el-form-item label="角色">
        <el-select v-model="createForm.role_ids" multiple style="width: 100%">
          <el-option v-for="r in roles" :key="r.id" :value="r.id" :label="r.name" />
        </el-select>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="createDialog = false">取消</el-button>
      <el-button type="primary" :loading="creating" @click="saveCreate">创建</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="editDialog" title="编辑用户" width="480px">
    <el-form label-width="90px">
      <el-form-item label="姓名">
        <el-input v-model="editForm.real_name" />
      </el-form-item>
      <el-form-item label="手机号">
        <el-input v-model="editForm.phone" />
      </el-form-item>
      <el-form-item label="状态">
        <el-switch v-model="editForm.is_active" active-text="启用" inactive-text="停用" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="editDialog = false">取消</el-button>
      <el-button type="primary" @click="saveEdit">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="roleDialog" :title="`分配角色：${roleForm.username}`" width="420px">
    <el-checkbox-group v-model="roleForm.role_ids">
      <el-checkbox v-for="r in roles" :key="r.id" :value="r.id" :label="r.name" />
    </el-checkbox-group>
    <template #footer>
      <el-button @click="roleDialog = false">取消</el-button>
      <el-button type="primary" @click="saveRoles">保存</el-button>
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
  width: 200px;
}
.pager {
  margin-top: 12px;
  justify-content: flex-end;
}
</style>
