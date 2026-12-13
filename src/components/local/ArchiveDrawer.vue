<template>
  <el-drawer v-model="visible" title="压缩包" append-to-body size="min(400px, 100vw)" @closed="reset">
    <strong>{{ file?.name }}</strong>
    <p>{{ formatFileSize(file?.size ?? 0) }}</p>
    <el-divider />
    <div v-loading="loading" class="contents">
      <h4>文件树</h4>
      <template v-if="error">
        <p>{{ error }}</p>
        <el-input v-model="password" type="password" show-password placeholder="输入密码后重试" @keyup.enter="preview" />
        <el-button text type="primary" @click="preview">重新预览</el-button>
      </template>
      <el-tree v-else :data="tree" empty-text="没有文件" :default-expand-all="false">
        <template #default="{ data }">
          <el-icon><Folder v-if="data.directory" /><Document v-else /></el-icon>
          <span :title="data.label">{{ data.label }}</span>
        </template>
      </el-tree>
    </div>
    <template #footer>
      <el-button class="extract" type="primary" :disabled="loading || !!error" @click="dialog = true">解压</el-button>
    </template>
  </el-drawer>
  <el-dialog v-model="dialog" title="解压到" width="min(440px, 94vw)" :close-on-click-modal="false"
             :close-on-press-escape="!busy" :show-close="!busy" append-to-body>
    <el-form label-position="top" :disabled="busy" @submit.prevent>
      <el-radio-group v-model="nested">
        <el-radio :value="false">原地解压</el-radio>
        <el-radio :value="true">新建子目录</el-radio>
      </el-radio-group>
      <el-form-item v-if="nested" label="子目录名">
        <el-input v-model="folder" maxlength="80" placeholder="文字、数字、下划线或连字符" />
      </el-form-item>
      <el-form-item label="解压密码（可选）">
        <el-input v-model="password" type="password" show-password autocomplete="off" />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button :disabled="busy" @click="dialog = false">取消</el-button>
      <el-button type="primary" :loading="busy" :disabled="nested && !valid" @click="extract">确认解压</el-button>
    </template>
  </el-dialog>
</template>
<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { formatFileSize, type FileEntry } from '@/api/filesystem'
import { helper } from '@/api/helper'

type Node = { label: string, directory: boolean, children: Node[] }
const emit = defineEmits(['refresh'])
const visible = ref(false)
const dialog = ref(false)
const nested = ref(true)
const folder = ref('')
const valid = computed(() => /^[\p{L}\p{N}_-]{1,80}$/u.test(folder.value))
const file = ref<FileEntry>()
const tree = ref<Node[]>([])
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const password = ref('')
let generation = 0

function buildTree(entries: string[]) {
  const roots: Node[] = []
  const nodes = new Map<string, Node>()
  for (const entry of entries) {
    let children = roots
    let key = ''
    for (const label of entry.split('/').filter(Boolean)) {
      key += label
      let node = nodes.get(key)
      if (!node) {
        node = { label, children: [], directory: key !== entry }
        nodes.set(key, node)
        children.push(node)
      }
      children = node.children
      key += '/'
    }
  }
  return roots
}

function reset() {
  generation++
  password.value = error.value = ''
  tree.value = []
  file.value = undefined
}

async function preview() {
  const id = ++generation
  loading.value = true
  try {
    const result = await helper('preview', { paths: [file.value?.path], password: password.value })
    if (id !== generation) return
    tree.value = buildTree(result.entries)
    error.value = ''
  } catch (e) {
    if (id === generation) error.value = (e as Error).message
  } finally {
    if (id === generation) loading.value = false
  }
}

async function extract() {
  busy.value = true
  try {
    await helper('extract', { paths: [file.value?.path], password: password.value, folder: nested.value ? folder.value : '' })
    ElMessage.success('解压完成')
    dialog.value = visible.value = false
    emit('refresh')
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    busy.value = false
  }
}

defineExpose({
  open(row: FileEntry) {
    reset()
    file.value = row
    nested.value = true
    folder.value = row.name.replace(/(?:\.tar)?\.[^.]+(?:\.0+1)?$/i, '').replace(/[^\p{L}\p{N}_-]/gu, '_').slice(0, 80)
    visible.value = true
    preview()
  },
})
</script>
<style scoped>
strong, p { overflow-wrap: anywhere; }
p { color: var(--el-text-color-secondary); }
.contents { min-height: 100px; overflow: auto; }
.contents span { margin-left: 6px; }
.el-tree { min-width: max-content; }
.extract { width: 100%; }
</style>
