<template>
  <TransferTaskList
      direction="upload"
      :items="displayedItems" :describe="describeTask" :loading="loading"
      :filters="filters" :counts="counts"
      @refresh="refreshTasks" @batch="handleBatchCommand"
      @pause="handlePause" @resume="handleResume" @delete="handleDelete"
  >
    <template #after-actions="{ item }">
      <el-dropdown-item
          title="在网盘管理中打开上传目录并定位该文件"
          :icon="Location" :disabled="locatingIds.has(item.id)"
          @click="handleLocate(item)"
      >定位</el-dropdown-item>
    </template>
  </TransferTaskList>
</template>

<script setup lang="ts">
import TransferTaskList from '@/components/transfer/TransferTaskList.vue'
import { useTransferTasks, type TransferDetails } from '@/components/transfer/useTransferTasks'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRouter } from 'vue-router'
import { dirname, locateNetdiskFile, type LocateFileResult } from '@/api/file'
import {
  getAllUploads,
  pauseUpload,
  resumeUpload,
  deleteUpload,
  clearCompleted,
  clearFailed,
  batchPauseUploads,
  batchResumeUploads,
  calculateProgress,
  calculateETA,
  getStatusText,
  extractFilename,
  type UploadTask,
  type UploadTaskStatus,
} from '@/api/upload'
import { Location } from '@element-plus/icons-vue'
import {createAdaptivePoller} from '@/utils/backendHealth'
// 🔥 WebSocket 相关导入
import { getWebSocketClient, connectWebSocket, type ConnectionState } from '@/utils/websocket'
import type { UploadEvent } from '@/types/events'
// 多账号集成
import { useAuthStore } from '@/stores/auth'
// 状态
const loading = ref(false)
const uploadItems = ref<UploadTask[]>([])

const router = useRouter()
// 正在检查网盘文件的任务（「定位」按钮 loading）
const locatingIds = ref(new Set<string>())

// 多账号状态
const authStore = useAuthStore()
const { filters, counts, displayedItems, accountFilteredItems } =
  useTransferTasks(uploadItems, uploadName, uploadProgress)

function uploadName(item: UploadTask) {
  return extractFilename(item.local_path)
}

function uploadProgress(item: UploadTask) {
  if (item.status === 'completed' || item.status === 'rapid_upload_success') return 100
  if (item.status === 'encrypting') return Math.min(100, Math.max(0, item.encrypt_progress || 0))
  return calculateProgress(item)
}

function describeTask(item: UploadTask): TransferDetails {
  return {
    name: uploadName(item),
    source: item.local_path,
    destination: item.remote_path,
    transferred: item.uploaded_size,
    percentage: uploadProgress(item),
    statusText: getStatusText(item.status),
    eta: item.status === 'uploading' ? calculateETA(item) : undefined,
    encrypted: item.encrypt_enabled || item.status === 'encrypting',
    rapid: item.is_rapid_upload && item.status === 'completed',
  }
}

// 自适应轮询器：WS 未连接时兜底刷新；后端断开后阶梯式退避重连，避免高频刷屏
const refreshPoller = createAdaptivePoller(() => { refreshTasks() }, { baseDelayMs: 1000, maxDelayMs: 30000 })
// 🔥 WebSocket 事件订阅清理函数
let unsubscribeUpload: (() => void) | null = null
let unsubscribeConnectionState: (() => void) | null = null
// 🔥 WebSocket 连接状态
const wsConnected = ref(false)
// 🔥 是否已成功加载过一次任务列表，用于初始加载失败时保持重试
let initialLoadDone = false

// 是否有活跃任务（需要实时刷新）
const hasActiveTasks = computed(() => {
  return uploadItems.value.some(item =>
      item.status === 'uploading' || item.status === 'pending' || item.status === 'encrypting' || item.status === 'checking_rapid'
  )
})

// 刷新任务列表
async function refreshTasks() {
  // 如果正在加载中，跳过本次请求，避免并发请求
  if (loading.value) {
    return
  }

  loading.value = true
  try {
    uploadItems.value = await getAllUploads()
    initialLoadDone = true
  } catch (error: any) {
    console.error('刷新任务列表失败:', error)
    // 🔥 不清空列表：保留现有数据，避免临时失败导致页面变空 + 轮询停止的死锁
  } finally {
    loading.value = false
    // 无论成功还是失败，都要检查并更新自动刷新状态
    updateAutoRefresh()
  }
}

// 更新自动刷新状态
function updateAutoRefresh() {
  // 🔥 如果 WebSocket 已连接，不使用轮询（由 WebSocket 推送更新）
  if (wsConnected.value) {
    if (refreshPoller.isRunning()) {
      console.log('[UploadsView] WebSocket 已连接，停止轮询')
      refreshPoller.stop()
    }
    return
  }

  // 🔥 WebSocket 未连接时，回退到轮询模式
  // 有活跃任务 或 初始加载尚未成功时，启动或保持定时刷新
  if (hasActiveTasks.value || !initialLoadDone) {
    if (!refreshPoller.isRunning()) {
      console.log('[UploadsView] WebSocket 未连接，启动轮询模式，活跃任务数:', counts.value.active)
      refreshPoller.start()
    }
  } else {
    if (refreshPoller.isRunning()) {
      console.log('[UploadsView] 停止轮询，当前任务数:', uploadItems.value.length)
      refreshPoller.stop()
    }
  }
}

// 暂停任务
async function handlePause(item: UploadTask) {
  try {
    await pauseUpload(item.id)
    ElMessage.success('任务已暂停')
    refreshTasks()
  } catch (error: any) {
    console.error('暂停任务失败:', error)
  }
}

// 恢复任务
async function handleResume(item: UploadTask) {
  try {
    await resumeUpload(item.id)
    ElMessage.success(item.status === 'failed' ? '任务正在重试' : '任务已继续')
    refreshTasks()
  } catch (error: any) {
    console.error('恢复任务失败:', error)
  }
}

// 定位到网盘：先按任务所属账号检查文件是否还在（不切换账号），确实能定位才跳转网盘管理并高亮；
// 目录已不存在时留在本页提示，文件不在但目录还在时询问是否打开目录。
// 任务属于其他账号时，跳转前需切换到该账号（网盘管理只浏览当前账号）。
async function handleLocate(item: UploadTask) {
  if (!item.remote_path) {
    ElMessage.warning('该任务缺少网盘路径，无法定位')
    return
  }
  if (locatingIds.value.has(item.id)) return

  const ownerUid = typeof item.owner_uid === 'number' && item.owner_uid > 0 ? item.owner_uid : null
  const needSwitch = ownerUid !== null && ownerUid !== authStore.activeUid
  const owner = needSwitch ? authStore.accounts.find((a) => a.uid === ownerUid) : null
  if (needSwitch && !owner) {
    ElMessage.warning('该任务所属账号已不存在，无法定位')
    return
  }
  const ownerName = owner ? owner.nickname || owner.username || `UID:${ownerUid}` : ''

  const dir = dirname(item.remote_path)
  const uploaded = item.status === 'completed' || item.status === 'rapid_upload_success'

  let result: LocateFileResult
  locatingIds.value.add(item.id)
  try {
    result = await locateNetdiskFile(item.remote_path, ownerUid)
  } catch (err: any) {
    ElMessage.error(`定位失败：${err?.message || '获取网盘文件列表失败'}`)
    return
  } finally {
    locatingIds.value.delete(item.id)
  }

  if (result === 'dir_not_found') {
    ElMessage.warning(
        uploaded
            ? `上传目录「${dir}」在网盘中已不存在（可能已被移动、重命名或删除），无法定位`
            : `上传目录「${dir}」在网盘中还不存在（任务尚未上传完成），暂时无法定位`,
    )
    return
  }

  const switchHint = needSwitch ? `（将切换到账号「${ownerName}」）` : ''
  try {
    if (result === 'file_not_found') {
      await ElMessageBox.confirm(
          `${uploaded ? '网盘中未找到该文件（可能已被重命名、移动或删除）' : '该文件尚未上传完成'}，是否打开上传目录「${dir}」${switchHint}？`,
          '未找到文件',
          { confirmButtonText: '打开目录', cancelButtonText: '取消', type: 'warning' },
      )
    } else if (needSwitch) {
      await ElMessageBox.confirm(
          `该任务属于账号「${ownerName}」，需要切换到该账号才能在网盘中定位，是否切换？`,
          '切换账号',
          { confirmButtonText: '切换并定位', cancelButtonText: '取消', type: 'info' },
      )
    }
  } catch {
    return
  }

  if (needSwitch && ownerUid !== null) {
    try {
      await authStore.switchAccount(ownerUid)
    } catch (err: any) {
      ElMessage.error(err?.response?.data?.message || err?.message || '切换账号失败')
      return
    }
  }
  router.push({
    path: '/files',
    query: result === 'found' ? { path: dir, highlight: item.remote_path } : { path: dir },
  })
}

// 删除任务
async function handleDelete(item: UploadTask) {
  try {
    await ElMessageBox.confirm(
        '确定要删除此上传任务吗？',
        '删除确认',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning',
        }
    )

    await deleteUpload(item.id)
    ElMessage.success('任务已删除')
    refreshTasks()
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('删除任务失败:', error)
    }
  }
}

// 按列表中实际出现的归属账号逐个清除（后端 clear 接口按 owner_uid 严格过滤，
// 不带 uid 时只清活跃账号，跨账号聚合列表下会漏清其他账号的任务）
async function clearByOwners(status: 'completed' | 'failed', clearFn: (uid?: number) => Promise<number>) {
  const uids = new Set<number | undefined>()
  for (const item of accountFilteredItems.value) {
    if (item.status !== status && !(status === 'completed' && item.status === 'rapid_upload_success')) continue
    // 归属缺失的任务交给后端按活跃账号兜底
    uids.add(typeof item.owner_uid === 'number' && item.owner_uid > 0 ? item.owner_uid : undefined)
  }
  let count = 0
  let failed = 0
  for (const uid of uids) {
    try {
      count += await clearFn(uid)
    } catch (error) {
      failed++
      console.error(`清除任务失败 (uid=${uid ?? 'active'}):`, error)
    }
  }
  if (failed > 0) {
    ElMessage.warning(`已清除 ${count} 个任务，${failed} 个账号清除失败`)
  } else {
    ElMessage.success(`已清除 ${count} 个任务`)
  }
}

// 清除已完成
async function handleClearCompleted() {
  try {
    await ElMessageBox.confirm(
        `确定要清除所有已完成的任务吗？（共${counts.value.completed}个）`,
        '批量清除',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning',
        }
    )
    await clearByOwners('completed', clearCompleted)
    refreshTasks()
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('清除已完成任务失败:', error)
    }
  }
}

// 清除失败
async function handleClearFailed() {
  try {
    await ElMessageBox.confirm(
        `确定要清除所有失败的任务吗？（共${counts.value.failed}个）`,
        '批量清除',
        {
          confirmButtonText: '确定',
          cancelButtonText: '取消',
          type: 'warning',
        }
    )
    await clearByOwners('failed', clearFailed)
    refreshTasks()
  } catch (error: any) {
    if (error !== 'cancel') {
      console.error('清除失败任务失败:', error)
    }
  }
}

// 批量操作命令分发
function handleBatchCommand(command: string) {
  switch (command) {
    case 'pause': handleBatchPause(); break
    case 'resume': handleBatchResume(); break
    case 'clearCompleted': handleClearCompleted(); break
    case 'clearFailed': handleClearFailed(); break
  }
}

// 全部暂停
async function handleBatchPause() {
  try {
    const res = await batchPauseUploads({ all: true })
    ElMessage.success(`已暂停 ${res.success_count} 个任务`)
    refreshTasks()
  } catch (error: any) {
    console.error('批量暂停失败:', error)
  }
}

// 全部继续
async function handleBatchResume() {
  try {
    const res = await batchResumeUploads({ all: true })
    ElMessage.success(`已恢复 ${res.success_count} 个任务`)
    refreshTasks()
  } catch (error: any) {
    console.error('批量恢复失败:', error)
  }
}

// 🔥 处理上传事件
function handleUploadEvent(event: UploadEvent) {
  console.log('[UploadsView] 收到上传事件:', event.event_type, event.task_id)

  switch (event.event_type) {
    case 'created':
      // 新任务创建，刷新列表
      refreshTasks()
      break
    case 'progress': {
      // 进度更新
      const progressIdx = uploadItems.value.findIndex(t => t.id === event.task_id)
      if (progressIdx !== -1) {
        uploadItems.value[progressIdx].uploaded_size = event.uploaded_size
        uploadItems.value[progressIdx].total_size = event.total_size
        uploadItems.value[progressIdx].speed = event.speed
        if (event.completed_chunks !== undefined) {
          uploadItems.value[progressIdx].completed_chunks = event.completed_chunks
        }
        if (event.total_chunks !== undefined) {
          uploadItems.value[progressIdx].total_chunks = event.total_chunks
        }
        // 🔥 如果当前是加密状态，收到传输进度后自动切换为上传状态
        if (uploadItems.value[progressIdx].status === 'encrypting') {
          uploadItems.value[progressIdx].status = 'uploading'
        }
      }
      break
    }
    case 'encrypt_progress': {
      // 🔥 加密进度更新
      const encryptIdx = uploadItems.value.findIndex(t => t.id === event.task_id)
      if (encryptIdx !== -1) {
        uploadItems.value[encryptIdx].encrypt_progress = event.encrypt_progress
        uploadItems.value[encryptIdx].status = 'encrypting'
      }
      break
    }
    case 'encrypt_completed': {
      // 🔥 加密完成
      const encryptCompletedIdx = uploadItems.value.findIndex(t => t.id === event.task_id)
      if (encryptCompletedIdx !== -1) {
        uploadItems.value[encryptCompletedIdx].encrypt_progress = 100
        uploadItems.value[encryptCompletedIdx].original_size = event.original_size
        // 🔥 直接更新状态为 uploading，避免依赖 status_changed 事件导致状态不同步
        uploadItems.value[encryptCompletedIdx].status = 'uploading'
      }
      break
    }
    case 'status_changed': {
      // 状态变更
      const statusIdx = uploadItems.value.findIndex(t => t.id === event.task_id)
      if (statusIdx !== -1) {
        uploadItems.value[statusIdx].status = event.new_status as UploadTaskStatus
      }
      break
    }
    case 'completed':
    case 'failed':
      // 完成或失败，刷新列表获取最终状态
      refreshTasks()
      break
    case 'paused': {
      // 任务暂停，直接更新状态
      const pausedIdx = uploadItems.value.findIndex(t => t.id === event.task_id)
      if (pausedIdx !== -1) {
        uploadItems.value[pausedIdx].status = 'paused'
        uploadItems.value[pausedIdx].speed = 0
      }
      break
    }
    case 'resumed': {
      // 任务恢复，直接更新状态为 uploading
      const resumedIdx = uploadItems.value.findIndex(t => t.id === event.task_id)
      if (resumedIdx !== -1) {
        // 🔥 设为 uploading 而不是 pending，这样 UI 会显示速度和剩余时间
        // 后续的 progress 事件会更新实际的速度值
        uploadItems.value[resumedIdx].status = 'uploading'
      }
      break
    }
    case 'deleted':
      uploadItems.value = uploadItems.value.filter(t => t.id !== event.task_id)
      break
  }
}

// 🔥 设置 WebSocket 订阅
function setupWebSocketSubscriptions() {
  const wsClient = getWebSocketClient()

  // 🔥 订阅服务端上传事件
  wsClient.subscribe(['upload:*'])

  unsubscribeUpload = wsClient.onUploadEvent(handleUploadEvent)

  unsubscribeConnectionState = wsClient.onConnectionStateChange((state: ConnectionState) => {
    const wasConnected = wsConnected.value
    wsConnected.value = state === 'connected'

    console.log('[UploadsView] WebSocket 状态变化:', state, ', 是否连接:', wsConnected.value)

    // 🔥 任何状态变化都检查轮询策略（包括 connecting 状态）
    updateAutoRefresh()

    // 🔥 WebSocket 重新连接成功时，刷新一次获取最新数据
    if (!wasConnected && wsConnected.value) {
      refreshTasks()
    }
  })

  connectWebSocket()
  console.log('[UploadsView] WebSocket 订阅已设置')
}

// 🔥 清理 WebSocket 订阅
function cleanupWebSocketSubscriptions() {
  const wsClient = getWebSocketClient()

  // 🔥 取消服务端订阅
  wsClient.unsubscribe(['upload:*'])

  if (unsubscribeUpload) {
    unsubscribeUpload()
    unsubscribeUpload = null
  }
  if (unsubscribeConnectionState) {
    unsubscribeConnectionState()
    unsubscribeConnectionState = null
  }
  console.log('[UploadsView] WebSocket 订阅已清理')
}

// 多账号切换处理器
function handleActiveChanged() {
  refreshTasks()
}

// 组件挂载时加载任务列表
onMounted(() => {
  refreshTasks()
  setupWebSocketSubscriptions()
  window.addEventListener('multi-account:active-changed', handleActiveChanged)
})

// 组件卸载时清除定时器
onUnmounted(() => {
  refreshPoller.stop()
  cleanupWebSocketSubscriptions()
  window.removeEventListener('multi-account:active-changed', handleActiveChanged)
})
</script>
