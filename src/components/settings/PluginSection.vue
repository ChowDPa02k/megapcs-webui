<template>
  <div class="plugin">
    <div>
      <strong>baidupcs-rust-helper</strong>
      <el-switch :model-value="plugin.enabled" :disabled="disabled" aria-label="启用插件"
                 @change="change('enabled', $event)" />
    </div>
    <div>
      <span role="status">{{ loading ? '正在连接…' : version ? '已连接 · v' + version : '未连接，请检查插件和后端服务' }}</span>
      <el-button text :loading="loading" :disabled="saving" @click="sync()">重新检测</el-button>
    </div>
    <div v-for="item in capabilities" :key="item.key">
      {{ item.label }}
      <el-switch :model-value="plugin[item.key]" :disabled="disabled || !plugin.enabled"
                 :aria-label="item.label" @change="change(item.key, $event)" />
    </div>
    <small>修改后自动保存，对连接此服务的所有用户生效。</small>
  </div>
</template>
<script setup lang="ts">
import { computed } from 'vue'
import { usePlugin } from '@/composables/usePlugin'
import type { PluginSettings } from '@/api/helper'

const capabilities = [
  { key: 'archive', label: '本地解压' },
  { key: 'rename', label: '文件重命名' },
] as const
const { plugin, version, loading, saving, sync } = usePlugin()
const disabled = computed(() => !version.value || saving.value)
function change(key: keyof PluginSettings, value: unknown) {
  void sync({ [key]: value === true })
}
</script>
<style scoped>
.plugin > div { display: flex; align-items: center; justify-content: space-between; min-height: 44px; }
small { color: var(--el-text-color-secondary); }
</style>
