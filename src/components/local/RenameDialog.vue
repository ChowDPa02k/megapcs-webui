<template>
  <el-dialog v-model="visible" :title="batch ? '批量重命名 · PowerRename' : '重命名'"
             width="min(660px, 94vw)" :close-on-click-modal="false" :show-close="!busy" :close-on-press-escape="!busy">
    <template v-if="batch">
      <el-input v-model="search" placeholder="查找" clearable />
      <el-input v-model="replacement" placeholder="替换为（$1 引用分组，$ddd 表示三位序号）" clearable />
      <el-checkbox v-model="options.useRegex">正则表达式</el-checkbox>
      <el-checkbox v-model="options.caseSensitive">区分大小写</el-checkbox>
      <el-checkbox v-model="options.matchAllOccurrences">匹配所有出现位置</el-checkbox>
      <div class="options">
        <el-select v-model="options.appliesTo" aria-label="匹配范围">
          <el-option label="完整文件名" value="FilenameExtension" />
          <el-option label="仅主文件名" value="Filename" />
          <el-option label="仅扩展名" value="Extension" />
        </el-select>
        起始序号
        <el-input-number v-model="options.fileEnumerationStart" :min="0" :precision="0" />
      </div>
      <el-alert v-if="error" :title="error" type="error" :closable="false" />
      <el-table :data="files.slice((page - 1) * 50, page * 50)" max-height="300" size="small">
        <el-table-column label="原文件名" show-overflow-tooltip>
          <template #default="{ row }"><span :title="row">{{ row.split('/').pop() }}</span></template>
        </el-table-column>
        <el-table-column label="新文件名" show-overflow-tooltip>
          <template #default="{ row }">{{ names[row] }}</template>
        </el-table-column>
      </el-table>
      <el-pagination v-if="files.length > 50" v-model:current-page="page" small
        :total="files.length" :page-size="50" :pager-count="5" layout="total, prev, pager, next" />
    </template>
    <el-input v-else v-model="single" aria-label="新文件名" @keyup.enter="save" />
    <template #footer>
      <el-button :disabled="busy" @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="busy" :disabled="!count" @click="save">
        确认重命名{{ batch ? ' (' + count + ')' : '' }}
      </el-button>
    </template>
  </el-dialog>
</template>
<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import { ElMessage } from 'element-plus'
import { helper } from '@/api/helper'
import type { FileEntry } from '@/api/localFiles'

const emit = defineEmits(['refresh'])
const visible = ref(false)
const batch = ref(false)
const page = ref(1)
const busy = ref(false)
const search = ref('')
const replacement = ref('')
const single = ref('')
const error = ref('')
const options = ref({ useRegex: false, caseSensitive: false, matchAllOccurrences: true, appliesTo: 'Filename', fileEnumerationStart: 1 })
const files = ref<string[]>([])
const names = ref<Record<string, string>>({})
let paths: string[] = []
const count = computed(() => files.value.filter(p => names.value[p]?.trim() && names.value[p] !== p.split('/').pop()).length)

watchEffect(cleanup => {
  if (!visible.value) return
  error.value = ''
  if (!batch.value) {
    names.value = { [files.value[0]]: single.value }
    return
  }
  names.value = {}
  const data = { paths: [...files.value], options: { ...options.value }, search: search.value, replacement: replacement.value }
  const worker = new Worker('/powerrename/worker.js')
  const timer = setTimeout(() => {
    worker.terminate()
    error.value = '匹配超时，请简化表达式'
  }, 4000)
  worker.onmessage = event => {
    clearTimeout(timer)
    names.value = event.data
  }
  worker.onerror = event => {
    event.preventDefault()
    clearTimeout(timer)
    error.value = '匹配失败，请检查正则表达式'
  }
  worker.postMessage(data)
  cleanup(() => { clearTimeout(timer); worker.terminate() })
})

async function save() {
  if (!count.value || busy.value) return
  busy.value = true
  try {
    const result = await helper('rename', { paths, names: names.value })
    ElMessage.success('已重命名 ' + result.count + ' 个文件')
    visible.value = false
    emit('refresh')
  } catch (e) {
    ElMessage.error((e as Error).message)
  } finally {
    busy.value = false
  }
}

defineExpose({
  async open(rows: FileEntry[]) {
    const selection = rows.map(row => row.path)
    try {
      const result = await helper('plan', { paths: selection })
      if (result.paths.length > 10000) throw new Error('批量重命名最多支持 10000 项')
      page.value = 1
      paths = selection
      files.value = result.paths
      single.value = rows[0].name
      batch.value = rows.length > 1 || rows[0].entryType === 'directory'
      search.value = replacement.value = ''
      visible.value = true
    } catch (e) {
      ElMessage.error((e as Error).message)
    }
  }
})
</script>
<style scoped>
.el-input { margin-bottom: 10px; }
.options { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin: 12px 0; }
.el-select { width: 150px; }
</style>
