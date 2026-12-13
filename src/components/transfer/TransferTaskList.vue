<template>
  <div class="transfer-task-list drive-list-page" :class="{ 'is-mobile': isMobile }">
    <TransferToolbar :direction="direction" :filters="filters" :counts="counts"
                     @refresh="$emit('refresh')" @batch="$emit('batch', $event)" />
    <div class="task-container" @click.self="selectedTaskId = null" @keydown.esc="selectedTaskId = null">
      <el-empty v-if="!loading && !items.length">
        <template #image><el-icon><Upload v-if="upload" /><Download v-else /></el-icon></template>
        <template #description>
          <p>{{ filtered ? '当前过滤条件下' : '' }}暂无{{ label }}任务</p>
          <p v-if="upload && !filtered" class="empty-hint">前往「网盘管理」页面点击“上传”按钮</p>
        </template>
      </el-empty>

      <div v-else class="task-list" role="list" :aria-label="label + '任务'">
        <div class="task-columns" aria-hidden="true">
          <span>名称</span>
          <span>已{{ label }} / 总大小</span>
          <span>速度</span>
          <span>状态</span>
          <span>剩余时间</span>
        </div>
        <div
            v-for="{ item, info } in rows"
            :key="item.id"
            :data-task-id="item.id"
            class="task-row"
            role="listitem"
            :data-status="item.status"
            :class="{ 'task-highlighted': highlightIds?.has(item.id ?? ''), 'is-selected': selectedTaskId === item.id }"
        >
          <div class="task-summary" @click="toggleTask(item.id)">
            <div class="task-info">
              <div class="task-title" :title="info.source">
                <el-icon v-if="info.folder" class="folder-chevron" aria-hidden="true"><ArrowDown /></el-icon>
                <el-icon :size="20" class="file-icon">
                  <Folder v-if="info.folder"/>
                  <Document v-else/>
                </el-icon>
                <button type="button" class="filename" :aria-expanded="selectedTaskId === item.id"
                        :aria-controls="`${direction}-details-${item.id}`">
                  {{ info.name }}
                </button>
                <el-icon v-if="info.encrypted" title="加密文件" aria-label="加密文件"><Lock /></el-icon>
                <span v-if="info.rapid" class="rapid">秒传</span>
                <AccountBadge :owner-uid="item.owner_uid" size="small" />
              </div>
              <el-progress
                  v-if="!finished(item.status)"
                  :percentage="info.percentage"
                  :indeterminate="indeterminate(item.status)"
                  :stroke-width="2"
                  :show-text="false"
                  aria-label="任务进度"
              />
            </div>
            <div class="task-size">
              {{ formatFileSize(info.transferred) }} / {{ formatFileSize(item.total_size || 0) }}
              <slot name="size-note" :item="item" />
            </div>
            <span v-if="canPause(item.status)" class="task-speed">
              {{ formatSpeed(item.speed || 0) }}
            </span>
            <span v-else class="placeholder">—</span>
            <div class="task-status">
              {{ info.statusText }}
              <span v-if="!indeterminate(item.status) && !finished(item.status)">
                {{ info.percentage.toFixed(1) }}%
              </span>
            </div>
            <span v-if="info.eta !== undefined" class="task-eta">{{ formatETA(info.eta) }}</span>
            <span v-else class="placeholder">—</span>
            <div class="task-actions" @click.stop>
              <el-button v-if="canPause(item.status)"
                         text :icon="VideoPause" aria-label="暂停" title="暂停" @click="$emit('pause', item)" />
              <el-button v-else-if="item.status === 'paused'"
                         text :icon="VideoPlay" aria-label="继续" title="继续" @click="$emit('resume', item)" />
              <RowActionMenu :label="label + '任务操作'">
                <slot name="before-actions" :item="item" />
                <el-dropdown-item v-if="canPause(item.status)" :icon="VideoPause" @click="$emit('pause', item)">
                  暂停
                </el-dropdown-item>
                <el-dropdown-item v-if="item.status === 'paused' || item.status === 'failed'"
                                  :icon="item.status === 'failed' ? RefreshRight : VideoPlay" @click="$emit('resume', item)">
                  {{ item.status === 'failed' ? '重试' : '继续' }}
                </el-dropdown-item>
                <slot name="after-actions" :item="item" />
                <el-dropdown-item divided class="destructive-action" :icon="Delete"
                                  :disabled="deletingIds?.has(item.id ?? '')" @click="$emit('delete', item)">
                  {{ deletingIds?.has(item.id ?? '') ? '删除中...' : '删除' }}
                </el-dropdown-item>
              </RowActionMenu>
            </div>

            <div v-if="item.error" class="task-error">{{ item.error }}</div>
          </div>
          <div :id="`${direction}-details-${item.id}`" class="task-details" :aria-hidden="selectedTaskId !== item.id">
            <div>
              <dl>
                <dt>{{ info.folder ? '文件夹名' : '文件名' }}</dt>
                <dd>{{ info.name }}</dd>
                <template v-if="upload">
                  <dt>本地路径</dt>
                  <dd>{{ info.source || '暂无路径' }}</dd>
                </template>
                <dt>{{ upload ? '网盘路径' : '保存路径' }}</dt>
                <dd>{{ info.destination || '暂无路径' }}</dd>
              </dl>
              <slot name="details" :item="item" />
            </div>
          </div>
        </div>
      </div>
    </div>
    <slot name="dialogs" />
  </div>
</template>

<script setup lang="ts" generic="T extends TransferTask">
import { computed } from 'vue'
import { ArrowDown, Delete, Document, Download, Folder, Lock, RefreshRight, Upload, VideoPause, VideoPlay } from '@element-plus/icons-vue'
import { formatETA, formatFileSize, formatSpeed } from '@/api/utils'
import { useIsMobile } from '@/utils/responsive'
import AccountBadge from '@/components/AccountBadge.vue'
import RowActionMenu from '@/components/RowActionMenu.vue'
import TransferToolbar from './TransferToolbar.vue'
import type { TransferCounts, TransferDetails, TransferFilters, TransferTask } from './useTransferTasks'

const props = defineProps<{
  direction: 'upload' | 'download'
  items: T[]
  describe: (item: T) => TransferDetails
  filters: TransferFilters
  counts: TransferCounts
  loading: boolean
  highlightIds?: Set<string>
  deletingIds?: Set<string>
}>()
defineEmits<{
  refresh: []
  batch: [command: string]
  pause: [item: T]
  resume: [item: T]
  delete: [item: T]
}>()
const selectedTaskId = defineModel<string | null>('selected', { default: null })
const isMobile = useIsMobile()
const upload = computed(() => props.direction === 'upload')
const label = computed(() => upload.value ? '上传' : '下载')
const filtered = computed(() => props.filters.ownerFilter !== null || props.filters.statusFilter !== 'all')
const rows = computed(() => props.items.map(item => ({ item, info: props.describe(item) })))

function toggleTask(id?: string) {
  if (id) selectedTaskId.value = selectedTaskId.value === id ? null : id
}

function canPause(status?: string) {
  return status === 'uploading' || status === 'downloading' || status === 'scanning'
}
function finished(status?: string) {
  return status === 'completed' || status === 'rapid_upload_success' || status === 'skipped'
}
function indeterminate(status?: string) {
  return status === 'scanning' || status === 'checking_rapid'
}
</script>

<style lang="scss">
// 子文件和任务行使用同一套列宽与响应式断点，包含页面通过插槽传入的内容。
.transfer-task-list {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: var(--el-bg-color);
  .rapid { flex: none; font-size: 12px; color: var(--status-color); }
  .task-container {
    flex: 1;
    min-height: 0;
    overflow: auto;
    // 展开行时保持可用列宽和滚动位置，不让浏览器重新锚定后面的行。
    scrollbar-gutter: stable;
    overflow-anchor: none;
    overscroll-behavior: contain;
    container-type: inline-size;
  }

  .task-columns, .task-summary, .child-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 160px 86px 102px 88px 68px;
    align-items: center;
    gap: 6px 12px;
    padding: 9px var(--drive-page-inset);
    font-size: 13px;
  }

  .task-columns, .task-row { border-bottom: 1px solid var(--drive-divider); }

  .task-columns {
    position: sticky;
    top: 0;
    z-index: 2;
    min-height: 42px;
    color: var(--drive-table-header-text);
    background: var(--drive-table-header);
  }

  .task-summary {
    min-height: 53px;
    cursor: pointer;
  }

  .task-row, .child-row {
    color: var(--el-text-color-primary);
    font-variant-numeric: tabular-nums;
    --status-color: var(--drive-table-header-text);
    &[data-status="uploading"], &[data-status="rapid_upload_success"], &[data-status="downloading"], &[data-status="completed"] { --status-color: #008044; }
    &[data-status="encrypting"], &[data-status="checking_rapid"], &[data-status="scanning"], &[data-status="decrypting"] { --status-color: #096ba3; }
    &[data-status="failed"] { --status-color: var(--el-color-primary); }
  }
  .task-row {
    &:hover, &:focus-within { background: var(--drive-table-hover); }
    &.task-highlighted, &.is-selected {
      background: var(--drive-sidebar);
      box-shadow: inset 3px 0 var(--el-color-primary);
    }
  }

  .task-row.is-selected > .task-details { grid-template-rows: 1fr; }
  .task-row.is-selected .folder-chevron { transform: none; }
  .task-details {
    display: grid;
    grid-template-rows: 0fr;
    transition: grid-template-rows 220ms ease;

    > div { min-height: 0; overflow: hidden; }
    dl {
      display: grid;
      grid-template-columns: max-content minmax(0, 1fr);
      gap: 4px 12px;
      padding: 0 var(--drive-page-inset) 14px calc(var(--drive-page-inset) + 29px);
      font-size: 13px;
      line-height: 1.5;
    }
    dt { color: var(--drive-table-header-text); }
    dd { overflow-wrap: anywhere; white-space: pre-wrap; }
  }

  .children-leave-active { transition: opacity 220ms ease; }
  .children-leave-to { opacity: 0; }
  .child-list {
    background: var(--el-bg-color);
    border-top: 1px solid var(--drive-divider);
  }
  .child-heading, .child-message {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px var(--drive-page-inset) 6px calc(var(--drive-page-inset) + 29px);
    font-size: 12px;
    color: var(--drive-table-header-text);
  }
  .child-heading { justify-content: space-between; }
  .child-scroll {
    max-height: min(40dvh, 420px);
    overflow: auto;
    overflow-anchor: none;
  }
  .child-row {
    border-top: 1px solid var(--drive-divider);
    font-size: 12px;
    .task-info, .task-error { padding-left: 29px; }
  }
  .child-name {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .task-info { min-width: 0; }
  .task-title, .task-actions {
    display: flex;
    align-items: center;
    gap: 9px;
  }
  .folder-chevron {
    transform: rotate(-90deg);
    transition: transform 220ms ease;
  }
  .file-icon { color: var(--drive-table-header-text); }
  .filename {
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    cursor: pointer;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .task-info .el-progress {
    margin-top: 6px;
    --el-color-primary: var(--status-color);
  }
  .task-status { color: var(--status-color); }
  .task-note, .placeholder {
    color: var(--drive-table-header-text);
    font-size: 12px;
  }
  .task-note { margin-top: 3px; }
  .task-actions {
    gap: 4px;
    justify-content: flex-end;
    .el-button { width: 32px; height: 32px; padding: 0; font-size: 18px; }
  }
  .task-error {
    grid-column: 1 / -1;
    color: var(--el-color-primary);
    overflow-wrap: anywhere;
  }

  // 侧栏展开或窄屏时，让统计信息在名称下方自然换行。
  @container (max-width: 780px) {
    .task-columns, .placeholder { display: none; }
    .task-details dl { padding-left: var(--drive-page-inset); }
    .task-summary, .child-row {
      display: flex;
      flex-wrap: wrap;
      font-size: 12px;
      gap: 6px 12px;
      position: relative;
      padding-block: 12px;
    }
    .task-info { flex: 0 0 100%; padding-right: 76px; font-size: 14px; }
    .child-heading, .child-message { padding-left: var(--drive-page-inset); }
    .child-row {
      padding-left: calc(var(--drive-page-inset) + 16px);
      .task-info, .task-error { padding: 0; font-size: 13px; }
      .child-name { white-space: normal; overflow-wrap: anywhere; }
    }
    .task-actions { position: absolute; top: 8px; right: var(--drive-page-inset); }
    .task-size { display: flex; flex-wrap: wrap; gap: 4px 10px; }
    .task-note { margin: 0; }
    .task-eta::before { content: '剩余 '; }
    .task-error { width: 100%; }
  }

}
</style>
