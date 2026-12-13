import { mount } from '@vue/test-utils'
import { ref } from 'vue'
import { describe, expect, it, vi } from 'vitest'
import ElementPlus from 'element-plus'
import TransferTaskList from '../TransferTaskList.vue'
import { useTransferTasks } from '../useTransferTasks'

vi.mock('@/utils/responsive', () => ({ useIsMobile: () => ref(false) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ hasMultipleAccounts: false }) }))

describe('上传与下载共用任务列表', () => {
  it.each(['upload', 'download'] as const)('%s 使用同一套行选择和操作逻辑', async direction => {
    const task = { id: 'a', status: direction + 'ing', total_size: 100, speed: 10 }
    const tasks = ref([task, { ...task, id: 'b', status: 'paused' }])
    const { filters, counts } = useTransferTasks(tasks, t => t.id, () => 40)
    const wrapper = mount(TransferTaskList, {
      props: {
        direction, items: tasks.value, filters, counts: counts.value, loading: false,
        describe: () => ({
          name: '文档.zip', source: '/source/文档.zip', destination: '/target/文档.zip',
          statusText: '进行中', transferred: 40, percentage: 40, eta: 6,
        }),
      },
      global: { plugins: [ElementPlus], stubs: { AccountBadge: true, RowActionMenu: true } },
    })
    const [a, b] = wrapper.findAll('.task-row')
    expect(a.get('.task-status').text()).toContain('40.0%')
    await a.get('.filename').trigger('click')
    expect(a.classes()).toContain('is-selected')
    expect(a.get('dd:last-child').text()).toBe('/target/文档.zip')
    expect(a.get('dl').text().includes('/source/')).toBe(direction === 'upload')
    await a.get('button[aria-label="暂停"]').trigger('click')
    expect(wrapper.emitted('pause')?.[0]).toEqual([task])
    expect(a.classes()).toContain('is-selected')
    await b.get('.task-summary').trigger('click')
    expect(a.get('.task-details').attributes('aria-hidden')).toBe('true')
    expect(b.get('.filename').attributes('aria-expanded')).toBe('true')
    await b.get('.filename').trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('.task-row.is-selected').exists()).toBe(false)
    wrapper.unmount()
  })

  it('按账号统计任务，切换状态筛选不改变清理范围，排序不改变原数组', () => {
    const tasks = ref([
      { id: 'a', owner_uid: 1, status: 'encrypting', progress: 65 },
      { id: 'b', owner_uid: 2, status: 'completed', progress: 100 },
      { id: 'c', owner_uid: 1, status: 'checking_rapid', progress: 0 },
      { id: 'd', owner_uid: 1, status: 'rapid_upload_success', progress: 100 },
    ])
    const { filters, counts, displayedItems, accountFilteredItems } = useTransferTasks(tasks, t => t.id, t => t.progress)
    filters.ownerFilter = 1
    filters.statusFilter = 'active'
    filters.sortField = 'progress'
    filters.sortOrder = 'asc'
    expect(displayedItems.value.map(t => t.id)).toEqual(['c', 'a'])
    expect(accountFilteredItems.value.map(t => t.id)).toEqual(['a', 'c', 'd'])
    expect(counts.value.completed).toBe(1)
    expect(counts.value.status.active).toBe(2)
    tasks.value[0].status = 'failed'
    expect(displayedItems.value.map(t => t.id)).toEqual(['c'])
    expect(counts.value.failed).toBe(1)
    expect(tasks.value.map(t => t.id)).toEqual(['a', 'b', 'c', 'd'])
  })
})
