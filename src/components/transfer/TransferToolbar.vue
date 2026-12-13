<template>
  <!-- 顶部工具栏 -->
  <PageToolbar>
    <template v-if="isMobile && authStore.hasMultipleAccounts" #filters>
      <AccountFilter
          v-model="ownerFilter"
          :counts="counts.owners"
          block
          class="account-filter-slot"
      />
    </template>
    <template #context>
      <el-tag :type="activeCountType" size="large">
        {{ counts.active }} 个任务进行中
      </el-tag>
      <!-- 多账号过滤器 -->
      <AccountFilter
          v-if="authStore.hasMultipleAccounts && !isMobile"
          v-model="ownerFilter"
          :counts="counts.owners"
          size="large"
          class="account-filter-slot"
      />
    </template>
    <!-- 手机端：排序收进一个下拉（字段 + 升降序），避免挤出屏幕 -->
    <el-dropdown v-if="isMobile" trigger="click" @command="handleSortCommand">
      <el-button circle :aria-label="sortAriaLabel" :title="sortAriaLabel">
        <el-icon><SortUp v-if="sortOrder === 'asc'"/><SortDown v-else/></el-icon>
      </el-button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item
              v-for="opt in sortOptions"
              :key="opt.value"
              :command="`field:${opt.value}`"
              :class="{ 'is-active': sortField === opt.value }"
          >
            <el-icon><Check v-if="sortField === opt.value"/></el-icon>
            {{ opt.label }}
          </el-dropdown-item>
          <el-dropdown-item command="order:asc" divided :class="{ 'is-active': sortOrder === 'asc' }">
            <el-icon><SortUp/></el-icon>
            升序
          </el-dropdown-item>
          <el-dropdown-item command="order:desc" :class="{ 'is-active': sortOrder === 'desc' }">
            <el-icon><SortDown/></el-icon>
            降序
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
    <!-- 排序控件 -->
    <div v-else class="sort-control">
      <ListFilterSelect
          v-model="sortField"
          size="default"
          class="sort-select"
          aria-label="排序字段"
          :teleported="false" :options="sortOptions" />
      <el-button
          class="sort-direction"
          :aria-label="sortAriaLabel"
          :title="sortOrder === 'asc' ? '升序' : '降序'"
          @click="toggleSortOrder"
      >
        <el-icon><SortUp v-if="sortOrder === 'asc'"/><SortDown v-else/></el-icon>
      </el-button>
    </div>
    <el-button @click="$emit('refresh')" :circle="isMobile" aria-label="刷新" :title="isMobile ? '刷新' : undefined">
      <el-icon><Refresh/></el-icon>
      <span v-if="!isMobile">刷新</span>
    </el-button>
    <el-dropdown @command="$emit('batch', $event)" trigger="click">
      <el-button v-if="isMobile" circle aria-label="批量操作" title="批量操作">
        <el-icon><MoreFilled/></el-icon>
      </el-button>
      <el-button v-else>
        批量操作
        <el-icon class="el-icon--right"><ArrowDown/></el-icon>
      </el-button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item command="pause" :disabled="counts.active === 0">
            <el-icon><VideoPause/></el-icon>
            全部暂停 ({{ counts.active }})
          </el-dropdown-item>
          <el-dropdown-item command="resume" :disabled="counts.paused === 0">
            <el-icon><VideoPlay/></el-icon>
            全部继续 ({{ counts.paused }})
          </el-dropdown-item>
          <el-dropdown-item command="clearCompleted" :disabled="counts.completed === 0" divided>
            <el-icon><Delete/></el-icon>
            清除已完成 ({{ counts.completed }})
          </el-dropdown-item>
          <el-dropdown-item command="clearFailed" :disabled="counts.failed === 0">
            <el-icon><Delete/></el-icon>
            清除失败 ({{ counts.failed }})
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>
  </PageToolbar>

  <div :class="{ 'is-mobile': isMobile }">
    <!-- 状态筛选栏 -->
    <div class="status-filter-bar">
      <div class="status-filter-scroll">
        <ListFilterGroup v-model="statusFilter" size="default">
          <el-radio-button
              v-for="opt in statusFilterOptions"
              :key="opt.value"
              :value="opt.value"
          >
            {{ opt.label }}
            <span class="status-count">{{ counts.status[opt.value] }}</span>
          </el-radio-button>
        </ListFilterGroup>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, toRefs } from 'vue'
import { ArrowDown, Check, Delete, MoreFilled, Refresh, SortDown, SortUp, VideoPause, VideoPlay } from '@element-plus/icons-vue'
import PageToolbar from '@/components/PageToolbar.vue'
import ListFilterGroup from '@/components/ListFilterGroup.vue'
import ListFilterSelect from '@/components/ListFilterSelect.vue'
import AccountFilter from '@/components/AccountFilter.vue'
import { useAuthStore } from '@/stores/auth'
import { useIsMobile } from '@/utils/responsive'
import type { SortField, StatusFilter, TransferCounts, TransferFilters } from './useTransferTasks'

const props = defineProps<{
  direction: 'upload' | 'download'
  filters: TransferFilters
  counts: TransferCounts
}>()
defineEmits<{ refresh: [], batch: [command: string] }>()
const authStore = useAuthStore()
const isMobile = useIsMobile()
const { ownerFilter, statusFilter, sortField, sortOrder } = toRefs(props.filters)
const activeCountType = computed(() => props.counts.active === 0 ? 'info' : props.counts.active <= 3 ? 'success' : 'warning')

const sortOptions: { label: string; value: SortField }[] = [
  { label: '创建时间', value: 'created_at' },
  { label: '名称', value: 'name' },
  { label: '大小', value: 'size' },
  { label: '进度', value: 'progress' },
  { label: '状态', value: 'status' },
  { label: '速度', value: 'speed' },
]
function toggleSortOrder() {
  sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
}
// 手机端排序下拉：`field:<字段>` 切换排序字段，`order:<asc|desc>` 切换方向
function handleSortCommand(command: string) {
  const [kind, value] = command.split(':')
  if (kind === 'field' && sortOptions.some(o => o.value === value)) {
    sortField.value = value as SortField
  } else if (kind === 'order' && (value === 'asc' || value === 'desc')) {
    sortOrder.value = value
  }
}
const sortAriaLabel = computed(() => {
  const label = sortOptions.find(o => o.value === sortField.value)?.label ?? ''
  return `排序：${label}，${sortOrder.value === 'asc' ? '升序' : '降序'}`
})

// 状态筛选控件
const statusFilterOptions: { label: string; value: StatusFilter }[] = [
  { label: '全部', value: 'all' },
  { label: props.direction === 'upload' ? '上传中' : '下载中', value: 'active' },
  { label: '等待中', value: 'waiting' },
  { label: '已完成', value: 'completed' },
  { label: '失败', value: 'failed' },
]
</script>

<style scoped lang="scss">
@use '@/styles/mobile-toolbar' as mt;
.sort-control {
  display: flex;
  align-items: center;
  gap: 6px;
  .sort-direction { width: 40px; font-size: 18px; }
  .sort-select { width: 110px; }
}

.status-filter-bar {
  background: white;
  padding: 10px var(--drive-page-inset);
  overflow-x: auto;
  white-space: nowrap;

  .status-count {
    display: inline-block;
    margin-left: 4px;
    padding: 0 5px;
    border-radius: 8px;
    font-size: 11px;
    line-height: 16px;
    background: rgba(0, 0, 0, 0.06);
    color: inherit;
  }
}

.is-mobile { @include mt.mobile-status-filter; }
</style>
