import axios from 'axios'

export interface PluginSettings {
  enabled: boolean
  archive: boolean
  rename: boolean
}

interface PluginStatus {
  version: string
  settings: PluginSettings
}

interface Results {
  status: PluginStatus
  settings: PluginStatus
  eligible: { files: Record<string, boolean> }
  'delete-check': { token: string }
  delete: { deleted_count: number, failed_paths: string[] }
  plan: { paths: string[] }
  preview: { entries: string[], truncated?: boolean }
  rename: { count: number }
  extract: { count: number }
}

export async function helper<K extends keyof Results>(action: K, data = {}): Promise<Results[K]> {
  const token = localStorage.getItem('web_auth_access_token')
  try {
    const response = await axios.post('/helper/' + action, data, {
      timeout: ['extract', 'rename', 'delete'].includes(action) ? 7200000 : 60000,
      headers: token ? { Authorization: 'Bearer ' + token } : {},
    })
    if (typeof response.data !== 'object' || !response.data) throw new Error()
    return response.data
  } catch (error) {
    throw new Error(axios.isAxiosError(error) && error.response?.data?.error || '无法连接插件，请检查服务和登录状态')
  }
}
