<template>
  <div class="plugin">
    <div>
      <strong>baidupcs-rust-helper</strong>
      <el-switch v-model="plugin.enabled" aria-label="启用插件" />
    </div>
    <div v-if="plugin.enabled">
      <span role="status">{{ status }}</span>
      <el-button text :loading="loading" @click="check">重新检测</el-button>
    </div>
    <div>本地解压<el-switch v-model="plugin.archive" :disabled="!plugin.enabled" aria-label="本地解压" /></div>
    <div>文件重命名<el-switch v-model="plugin.rename" :disabled="!plugin.enabled" aria-label="文件重命名" /></div>
    <small>开关仅在当前浏览器生效，修改后自动保存。</small>
  </div>
</template>
<script setup lang="ts">
import { ref, watch } from 'vue'
import { helper, plugin } from '@/api/helper'

const loading = ref(false)
const status = ref('')
async function check() {
  loading.value = true
  status.value = '正在连接…'
  try {
    const { version } = await helper('status')
    status.value = version ? '已连接 · v' + version : '未连接'
  } catch {
    status.value = '未连接，请检查插件和后端服务'
  } finally {
    loading.value = false
  }
}
watch(() => plugin.enabled, enabled => { if (enabled) check() }, { immediate: true })
</script>
<style scoped>
.plugin > div { display: flex; align-items: center; justify-content: space-between; min-height: 44px; }
small { color: var(--el-text-color-secondary); }
</style>
