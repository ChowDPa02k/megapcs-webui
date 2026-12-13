import { onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { helper, type PluginSettings } from '@/api/helper'

export function usePlugin() {
  const plugin = reactive<PluginSettings>({ enabled: false, archive: false, rename: false })
  const version = ref('')
  const loading = ref(false)
  const saving = ref(false)
  let requestId = 0
  let checking = false
  let timer: number

  async function sync(patch?: Partial<PluginSettings>) {
    if (saving.value || (checking && !patch)) return
    const id = ++requestId
    checking = true
    saving.value = !!patch
    loading.value = !version.value
    try {
      const result = patch ? await helper('settings', patch) : await helper('status')
      if (id !== requestId) return
      if (!result.version || !result.settings) throw new Error('请升级 helper')
      Object.assign(plugin, result.settings)
      version.value = result.version
    } catch (error) {
      if (id !== requestId) return
      if (patch) {
        ElMessage.error((error as Error).message)
      } else {
        plugin.enabled = false
        version.value = ''
      }
    } finally {
      if (id === requestId) checking = loading.value = saving.value = false
    }
  }

  function refresh() {
    if (!document.hidden) void sync()
  }

  onMounted(() => {
    void sync()
    timer = window.setInterval(refresh, 15000)
    document.addEventListener('visibilitychange', refresh)
  })
  onUnmounted(() => {
    window.clearInterval(timer)
    document.removeEventListener('visibilitychange', refresh)
  })
  return { plugin, version, loading, saving, sync }
}
