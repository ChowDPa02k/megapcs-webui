import { computed, reactive, type Ref } from 'vue'

export interface TransferTask {
  id?: string
  status?: string
  owner_uid?: number | null
  total_size?: number
  speed?: number
  created_at?: number
  error?: string
}

export interface TransferDetails {
  name: string
  transferred: number
  source?: string
  destination?: string
  statusText: string
  percentage: number
  eta?: number | null
  folder?: boolean
  encrypted?: boolean
  rapid?: boolean
}

export type SortField = 'created_at' | 'name' | 'size' | 'progress' | 'status' | 'speed'
export type StatusFilter = 'all' | 'active' | 'waiting' | 'completed' | 'failed'
export interface TransferFilters {
  ownerFilter: number | null
  sortField: SortField
  sortOrder: 'asc' | 'desc'
  statusFilter: StatusFilter
}

const rank: Record<string, number> = {
  downloading: 0, uploading: 0, scanning: 1, checking_rapid: 1, decrypting: 2, encrypting: 2,
  pending: 3, paused: 4, failed: 5, completed: 6, rapid_upload_success: 6, skipped: 6,
}

function statusGroup(status?: string): Exclude<StatusFilter, 'all'> | undefined {
  switch (status) {
    case 'downloading':
    case 'uploading':
    case 'scanning':
    case 'checking_rapid':
    case 'encrypting':
    case 'decrypting': return 'active'
    case 'pending':
    case 'paused': return 'waiting'
    case 'completed':
    case 'rapid_upload_success':
    case 'skipped': return 'completed'
    case 'failed': return 'failed'
  }
}

export function useTransferTasks<T extends TransferTask>(
  tasks: Ref<T[]>, name: (task: T) => string, progress: (task: T) => number,
) {
  const filters = reactive<TransferFilters>({
    ownerFilter: null, statusFilter: 'all', sortField: 'created_at', sortOrder: 'desc',
  })
  const accountFilteredItems = computed(() => filters.ownerFilter === null
    ? tasks.value : tasks.value.filter(task => task.owner_uid === filters.ownerFilter))

  // 暂停和继续作用于整个队列，清理按账号执行，不受可见状态筛选影响。
  const counts = computed(() => {
    const owners: Record<number, number> = {}
    const status = { all: 0, active: 0, waiting: 0, completed: 0, failed: 0 }
    let active = 0, paused = 0, completed = 0
    for (const task of tasks.value) {
      const uid = task.owner_uid
      if (typeof uid === 'number') owners[uid] = (owners[uid] || 0) + 1
      const group = statusGroup(task.status)
      if (group === 'active') active++
      if (task.status === 'paused') paused++
      if (filters.ownerFilter !== null && uid !== filters.ownerFilter) continue
      status.all++
      if (group) status[group]++
      if (task.status === 'completed' || task.status === 'rapid_upload_success') completed++
    }
    return { owners, status, active, paused, completed, failed: status.failed }
  })

  function sortValue(item: T) {
    switch (filters.sortField) {
      case 'name': return name(item).toLowerCase()
      case 'size': return item.total_size || 0
      case 'progress': return progress(item)
      case 'speed': return item.speed || 0
      case 'status': return rank[item.status ?? ''] ?? 99
      case 'created_at': return item.created_at || 0
    }
  }
  const displayedItems = computed(() => {
    const visible = accountFilteredItems.value.filter(item =>
      filters.statusFilter === 'all' || statusGroup(item.status) === filters.statusFilter)
    const direction = filters.sortOrder === 'asc' ? 1 : -1
    return visible.sort((a, b) => {
      const x = sortValue(a), y = sortValue(b)
      const diff = typeof x === 'string' ? x.localeCompare(String(y), 'zh-Hans-CN') : x - Number(y)
      return diff * direction || (b.created_at || 0) - (a.created_at || 0)
    })
  })
  return { filters, counts, displayedItems, accountFilteredItems }
}

export type TransferCounts = ReturnType<typeof useTransferTasks>['counts']['value']
