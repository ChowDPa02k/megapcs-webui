<template>
  <div class="files-container drive-list-page" :class="{ 'is-mobile': isMobile }">
    <!-- 面包屑导航 -->
    <PageToolbar class="breadcrumb-bar">
      <template #context>
        <el-breadcrumb separator="/">
          <el-breadcrumb-item :class="{ 'is-last': pathParts.length === 0 }">
            <span class="crumb-link" @click="navigateToDir('')">
              <el-icon>
                <HomeFilled/>
              </el-icon>
              <span v-if="!isMobile">下载目录</span>
            </span>
          </el-breadcrumb-item>
          <el-breadcrumb-item
              v-for="(part, index) in pathParts"
              :key="getPathUpTo(index)"
              :class="{ 'is-last': index === pathParts.length - 1 }"
          >
            <span class="crumb-link" @click="navigateToDir(getPathUpTo(index))">{{ part }}</span>
          </el-breadcrumb-item>
        </el-breadcrumb>
        <SelectionBar v-if="!isMobile" :count="selectedFiles.length" @clear="fileTableRef?.clearSelection()">
          <el-button v-if="canRename" :disabled="!allowed(selectedFiles)" @click="renameDialog?.open(selectedFiles)">重命名</el-button>
          <el-button
              type="danger"
              :loading="batchDeleting"
              :disabled="!deletionToken"
              :title="deletionHint"
              @click="handleBatchDelete"
          >
            <el-icon><Delete /></el-icon>
            删除 ({{ selectedFiles.length }})
          </el-button>
        </SelectionBar>
      </template>

      <!-- PC端工具栏 -->
      <div v-if="!isMobile" class="toolbar-buttons drive-action-group">

        <el-button aria-label="刷新" @click="refreshFileList">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>

      <!-- 移动端工具栏 -->
      <div v-else class="toolbar-buttons-mobile drive-action-group">
        <el-button circle aria-label="刷新" @click="refreshFileList">
          <el-icon><Refresh /></el-icon>
        </el-button>
      </div>
    </PageToolbar>

    <el-pagination v-if="paged" class="local-pages" small :disabled="loading"
        :layout="isMobile ? 'prev, pager, next' : 'total, prev, pager, next, jumper'"
        :pager-count="5" :page-size="pageSize" :total="total" :current-page="currentPage + 1"
        @current-change="changePage" />
    <!-- 文件列表 -->
    <div
        class="file-list"
        :class="{ 'has-mobile-batch-bar': isMobile && selectedFiles.length > 0 }"
        ref="fileListRef"
        @scroll="handleScroll"
    >
      <!-- PC端表格视图 -->
      <el-table
          ref="fileTableRef"
          v-if="!isMobile"
          v-loading="loading"
          :data="tableRows"
          style="width: 100%"
          @row-contextmenu="context"
          @row-click="handleRowClick"
          @selection-change="handleSelectionChange"
          @sort-change="handleSortChange"
          :default-sort="{ prop: 'name', order: 'ascending' }"
          :row-class-name="getRowClassName"
      >
        <el-table-column type="selection" width="55" :selectable="isSelectable" />
        <el-table-column label="文件名" min-width="400" prop="name" sortable="custom">
          <template #default="{ row }">
            <ParentDirectoryLink v-if="row === parentRow" :disabled="!pathParts.length" @navigate="goUp" />
            <div v-else class="file-name">
              <el-icon :size="20" class="file-icon">
                <Folder v-if="row.entryType === 'directory'"/>
                <Document v-else/>
              </el-icon>
              <span>{{ row.name }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="大小" width="120" prop="size" sortable="custom">
          <template #default="{ row }">
            <span v-if="row.entryType === 'file'">{{ formatFileSize(row.size) }}</span>
            <span v-else-if="row !== parentRow">-</span>
          </template>
        </el-table-column>

        <el-table-column label="修改时间" width="180" prop="updatedAt" sortable="custom">
          <template #default="{ row }">
            {{ row === parentRow ? '' : formatTime(row.updatedAt) }}
          </template>
        </el-table-column>
      </el-table>

      <!-- 移动端卡片视图 -->
      <div v-else class="mobile-file-list" v-loading="loading">
        <ParentDirectoryLink :disabled="!pathParts.length" @navigate="goUp" />
        <div
            v-for="item in fileList"
            :key="item.id"
            class="mobile-file-card"
            :class="{
              'is-folder': item.entryType === 'directory',
              'is-selected': isFileSelected(item),
            }"
            @click="handleRowClick(item)"
        >
          <el-checkbox
              class="file-card-checkbox"
              :model-value="isFileSelected(item)"
              @click.stop
              @change="() => toggleMobileSelect(item)"
          />
          <div class="file-card-main">
            <el-icon :size="36" class="file-card-icon" :color="item.entryType === 'directory' ? '#e6a23c' : '#409eff'">
              <Folder v-if="item.entryType === 'directory'"/>
              <Document v-else/>
            </el-icon>
            <div class="file-card-info">
              <div class="file-card-name">{{ item.name }}</div>
              <div class="file-card-meta">
                <span v-if="item.entryType === 'file'">{{ formatFileSize(item.size) }}</span>
                <span v-else>文件夹</span>
                <span class="meta-divider">·</span>
                <span>{{ formatTime(item.updatedAt) }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 加载更多提示 -->
      <div v-if="loadingMore" class="loading-more">
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>加载中...</span>
      </div>
      <div v-else-if="!paged && !hasMore && fileList.length > 0" class="no-more">
        没有更多了
      </div>

      <!-- 空状态 -->
      <el-empty v-if="!loading && fileList.length === 0" description="当前目录为空">
        <template #image><el-icon><Folder /></el-icon></template>
      </el-empty>
    </div>

    <div
        v-if="isMobile && selectedFiles.length > 0"
        class="mobile-batch-bar"
    >
      <div class="mobile-batch-bar__meta">
        <span class="mobile-batch-bar__count">已选 {{ selectedFiles.length }} 项</span>
        <el-button class="mobile-batch-bar__select-all" text type="primary" size="small" @click="selectAllLoaded">全选</el-button>
        <el-button class="mobile-batch-bar__clear" text size="small" @click="clearMobileSelection">取消</el-button>
      </div>
      <div class="mobile-batch-bar__actions">
        <el-button v-if="canRename" :disabled="!allowed(selectedFiles)" @click="renameDialog?.open(selectedFiles)">重命名</el-button>
        <el-button
            class="mobile-batch-bar__delete"
            size="small"
            type="danger"
            :loading="batchDeleting"
            :disabled="!deletionToken"
            :title="deletionHint"
            @click="handleBatchDelete"
        >删除</el-button>
      </div>
    </div>
    <ArchiveDrawer v-if="canArchive" ref="drawer" @refresh="refreshFileList" />
    <template v-if="canRename">
      <FileContextMenu v-model="menu.visible" :x="menu.x" :y="menu.y"
        :items="[{ key: 'rename', label: menu.rows.length > 1 || menu.rows[0]?.entryType === 'directory' ? '批量重命名' : '重命名',
                   disabled: !allowed(menu.rows), disabledReason: '所选文件缺少下载记录' }]"
        @select="renameDialog?.open(menu.rows)" />
      <RenameDialog ref="renameDialog" @refresh="refreshFileList" />
    </template>
  </div>
</template>

<script setup lang="ts">
import type { TableInstance } from 'element-plus'
import ParentDirectoryLink, { parentRow } from '@/components/ParentDirectoryLink.vue'
import SelectionBar from '@/components/SelectionBar.vue'
import PageToolbar from '@/components/PageToolbar.vue'
import FileContextMenu from '@/components/FileContextMenu.vue'
import ArchiveDrawer from '@/components/local/ArchiveDrawer.vue'
import RenameDialog from '@/components/local/RenameDialog.vue'
import { helper } from '@/api/helper'
import { usePlugin } from '@/composables/usePlugin'
import { ref, onMounted, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listLocalFiles, checkLocalDeletion, deleteLocalFiles, type FileEntry, type SortField, type SortOrder } from '@/api/localFiles'
import { formatFileSize, formatTime } from '@/api/filesystem'
import { useIsMobile } from '@/utils/responsive'

const isMobile = useIsMobile()

const loading = ref(false)
const loadingMore = ref(false)
const fileList = ref<FileEntry[]>([])
// 返回项仅用于表格展示，不加入分页数据和批量操作。
const tableRows = computed(() => [parentRow, ...fileList.value])
const isSelectable = (row: FileEntry | typeof parentRow): row is FileEntry => row !== parentRow
const currentPath = ref('')
const rootPath = ref('')
const pageSize = 100
const total = ref(0)
const paged = computed(() => total.value > 500)
let requestId = 0
const currentPage = ref(0)
const hasMore = ref(true)
// 排序状态（服务端排序：name/size/updated_at + 升降序）
const sortField = ref<SortField>('name')
const sortOrder = ref<SortOrder>('asc')
const fileListRef = ref<HTMLElement | null>(null)
const selectedFiles = ref<FileEntry[]>([])
const batchDeleting = ref(false)

// 本地路径的分隔符随系统而定：Windows 是 \，类 Unix 是 /，两种都要能拆
const PATH_SEPARATOR_RE = /[\\/]/

const pathParts = computed(() => {
  if (!currentPath.value || currentPath.value === rootPath.value) return []
  const relative = currentPath.value.startsWith(rootPath.value)
      ? currentPath.value.slice(rootPath.value.length)
      : currentPath.value
  return relative.split(PATH_SEPARATOR_RE).filter(p => p)
})

function getPathUpTo(index: number): string {
  const parts = pathParts.value.slice(0, index + 1)
  // 沿用根目录自身的分隔符，避免在 Windows 下拼出 D:\root/a/b 这种混合路径
  const separator = rootPath.value.includes('\\') ? '\\' : '/'
  const root = rootPath.value.replace(/[\\/]+$/, '')
  return root + separator + parts.join(separator)
}

async function loadFiles(path: string, append = false, page = 0) {
  const id = ++requestId
  if (append) {
    loadingMore.value = true
  } else {
    loading.value = true
    loadingMore.value = false
  }

  try {
    const data = await listLocalFiles(path, page, pageSize, sortField.value, sortOrder.value)
    if (id !== requestId) return
    total.value = data.total
    const rows = data.entries.slice(0, pageSize)

    if (append && !paged.value) {
      fileList.value = [...fileList.value, ...rows]
    } else {
      if (fileListRef.value) fileListRef.value.scrollTop = 0
      fileList.value = rows
      currentPath.value = data.currentPath
      if (!rootPath.value) {
        rootPath.value = data.currentPath
      }
      // 与桌面端 el-table 换数据后清空勾选一致（含切目录 / 刷新 / 排序）
      selectedFiles.value = []
    }

    hasMore.value = data.hasMore
    currentPage.value = data.page
  } catch (error: any) {
    if (id === requestId) ElMessage.error(error.message || '加载本地文件列表失败')
  } finally {
    if (id === requestId) {
      loading.value = false
      loadingMore.value = false
    }
  }
}

// 表头排序变化（服务端排序，重新从第一页加载）
const LOCAL_SORT_PROP_MAP: Record<string, SortField> = {
  name: 'name',
  size: 'size',
  updatedAt: 'updated_at',
}
function handleSortChange({ prop, order }: { prop: string; order: 'ascending' | 'descending' | null }) {
  // order 为 null（取消排序）时回退到默认：文件名升序
  sortField.value = order ? (LOCAL_SORT_PROP_MAP[prop] ?? 'name') : 'name'
  sortOrder.value = order === 'descending' ? 'desc' : 'asc'
  loadFiles(currentPath.value)
}

function changePage(page: number) {
  if (!loading.value && page !== currentPage.value + 1) loadFiles(currentPath.value, false, page - 1)
}

async function loadNextPage() {
  if (loading.value || paged.value || loadingMore.value || !hasMore.value || fileList.value.length >= 500) return
  await loadFiles(currentPath.value, true, currentPage.value + 1)
}

function handleScroll(event: Event) {
  const target = event.target as HTMLElement
  const { scrollTop, scrollHeight, clientHeight } = target
  if (scrollHeight - scrollTop - clientHeight < 100) {
    loadNextPage()
  }
}

function navigateToDir(path: string) {
  loadFiles(path || '')
}

function refreshFileList() {
  loadFiles(currentPath.value || '')
}

function goUp() {
  const depth = pathParts.value.length
  if (depth) navigateToDir(depth === 1 ? rootPath.value : getPathUpTo(depth - 2))
}

const { plugin } = usePlugin()
const canArchive = computed(() => plugin.enabled && plugin.archive)
const canRename = computed(() => plugin.enabled && plugin.rename)
const drawer = ref<InstanceType<typeof ArchiveDrawer>>()
const renameDialog = ref<InstanceType<typeof RenameDialog>>()
const eligible = ref<Record<string, boolean>>({})
const menu = ref({ visible: false, x: 0, y: 0, rows: [] as FileEntry[] })

watch([fileList, canArchive, canRename], async ([files, archive, rename], _, cleanup) => {
  eligible.value = {}
  menu.value.visible = false
  if ((!archive && !rename) || !files.length) return
  let current = true
  cleanup(() => { current = false })
  try {
    const result = await helper('eligible', { paths: files.map(f => f.path) })
    if (current) eligible.value = result.files || {}
  } catch {
    // Ordinary file operations remain available when helper is offline.
  }
})

// Only walk a directory after it is selected or targeted by the context menu.
const verifiedDirectories = ref(new Set<string>())
watch([selectedFiles, () => menu.value.visible ? menu.value.rows : null, canRename, fileList], async (_, __, cleanup) => {
  verifiedDirectories.value = new Set()
  if (!canRename.value) return
  const targets = [...selectedFiles.value, ...(menu.value.visible ? menu.value.rows : [])]
  const paths = new Set(targets.filter(row => row.entryType === 'directory').map(row => row.path))
  let current = true
  cleanup(() => { current = false })
  if (!paths.size) return
  try {
    await helper('plan', { paths: [...paths] })
    if (current) verifiedDirectories.value = paths
  } catch {
    // Keep mixed and unverified selections disabled.
  }
})

function allowed(rows: FileEntry[]) {
  return rows.length > 0 && rows.every(row => row.entryType === 'directory'
    ? verifiedDirectories.value.has(row.path)
    : row.path in eligible.value)
}

function context(row: FileEntry | typeof parentRow, _: unknown, event: MouseEvent) {
  if (!canRename.value || !isSelectable(row)) return
  event.preventDefault()
  menu.value = { visible: true, x: event.clientX, y: event.clientY, rows: isFileSelected(row) ? [...selectedFiles.value] : [row] }
}

function handleRowClick(row: FileEntry | typeof parentRow) {
  if (!isSelectable(row)) return goUp()
  if (row.entryType === 'directory') {
    navigateToDir(row.path)
  } else if (canArchive.value && eligible.value[row.path]) {
    drawer.value?.open(row)
  }
}

const fileTableRef = ref<TableInstance>()

function getRowClassName({ row }: { row: FileEntry | typeof parentRow }) {
  if (!isSelectable(row)) return 'parent-row'
  return [(row.entryType === 'directory' || (canArchive.value && eligible.value[row.path])) && 'directory-row', isFileSelected(row) && 'is-drive-selected'].filter(Boolean).join(' ')
}

function handleSelectionChange(selection: FileEntry[]) {
  selectedFiles.value = selection.filter(isSelectable)
}

function isFileSelected(item: FileEntry): boolean {
  return selectedFiles.value.some((f) => f.id === item.id)
}

function toggleMobileSelect(item: FileEntry) {
  const index = selectedFiles.value.findIndex((f) => f.id === item.id)
  if (index === -1) {
    selectedFiles.value = [...selectedFiles.value, item]
  } else {
    selectedFiles.value = selectedFiles.value.filter((_, i) => i !== index)
  }
}

function selectAllLoaded() {
  selectedFiles.value = [...fileList.value]
}

function clearMobileSelection() {
  selectedFiles.value = []
}

const deletionToken = ref('')
const deletionHint = ref('')
watch(selectedFiles, async (rows, _, cleanup) => {
  deletionToken.value = ''
  deletionHint.value = ''
  if (!rows.length) return
  let current = true
  cleanup(() => { current = false })
  deletionHint.value = '正在核对文件来源'
  try {
    const token = await checkLocalDeletion(rows.map(row => row.path))
    if (current) {
      deletionToken.value = token
      deletionHint.value = token ? '' : '无法验证文件来源'
    }
  } catch (e) {
    if (current) deletionHint.value = (e as Error).message
  }
}, { flush: 'sync' })

async function handleBatchDelete() {
  const token = deletionToken.value
  if (!token || selectedFiles.value.length === 0) return
  const count = selectedFiles.value.length
  const paths = selectedFiles.value.map(f => f.path)
  try {
    await ElMessageBox.confirm(
        `确定要删除选中的 ${count} 个文件/文件夹吗？此操作不可恢复！`,
        '确认删除',
        {
          confirmButtonText: '删除',
          cancelButtonText: '取消',
          type: 'warning',
          beforeClose: async (action, instance, done) => {
            if (action !== 'confirm') { done(); return }
            instance.confirmButtonLoading = true
            instance.confirmButtonText = '删除中...'
            try {
              const result = await deleteLocalFiles(paths, token)
              done()
              if (result.failed_paths.length > 0) {
                ElMessage.warning(`成功删除 ${result.deleted_count} 个，失败 ${result.failed_paths.length} 个`)
              } else {
                ElMessage.success(`成功删除 ${result.deleted_count} 个文件/文件夹`)
              }
              selectedFiles.value = []
              await refreshFileList()
            } catch (error: any) {
              done()
              deletionToken.value = ''
              deletionHint.value = '请刷新列表后重新选择'
              ElMessage.error(error.message || '删除失败')
            } finally {
              instance.confirmButtonLoading = false
            }
          }
        }
    )
  } catch {
    // 用户取消
  }
}

onMounted(() => {
  loadFiles('')
})
</script>

<script lang="ts">
export { Folder, Document, Refresh, HomeFilled, Loading, Delete } from '@element-plus/icons-vue'
</script>

<style scoped lang="scss">
.local-pages { justify-content: center; padding: 8px 0; flex-shrink: 0; }
.files-container {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: white;
}

.breadcrumb-bar {
  // 同 FilesView：不依赖 :last-child 结构伪类，避免层级增删后分隔符残留 display:none
  :deep(.el-breadcrumb__item:not(.is-last) .el-breadcrumb__separator) {
    display: inline-block;
  }

  :deep(.el-breadcrumb__item.is-last .el-breadcrumb__separator) {
    display: none;
  }

  // 点击热区放在层级文字上，分隔符不参与点击
  .crumb-link {
    display: inline-flex;
    align-items: center;
  }

  // 非当前层级的路径可点击跳转，给出手型指针与悬停高亮
  :deep(.el-breadcrumb__item:not(.is-last)) .crumb-link {
    cursor: pointer;

    &:hover {
      color: var(--el-color-primary);
    }
  }


}

.file-list {
  flex: 1;
  padding: 20px;
  overflow: auto;
}

.loading-more {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 8px;
  padding: 16px;
  color: #909399;
  font-size: 14px;
}

.no-more {
  text-align: center;
  padding: 16px;
  color: #c0c4cc;
  font-size: 14px;
}

:deep(.parent-row .el-checkbox) { visibility: hidden; }

.file-name {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;

  .file-icon {
    flex-shrink: 0;
  }

  &:hover {
    color: var(--el-color-primary);
  }
}

:deep(.directory-row) {
  cursor: pointer;

  &:hover {
    background-color: #f5f7fa;
  }
}

:deep(.el-table__row) {
  &:hover .file-name {
    color: var(--el-color-primary);
  }
}

.is-mobile {


  .file-list {
    padding: 12px;

    &.has-mobile-batch-bar {
      padding-bottom: 128px;
    }
  }
}

.mobile-batch-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: calc(56px + env(safe-area-inset-bottom, 0px));
  z-index: 1001;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  background: var(--el-bg-color);
  border-top: 1px solid var(--el-border-color-lighter);
  box-shadow: 0 -6px 18px rgba(15, 23, 42, 0.08);
  box-sizing: border-box;

  &__meta {
    display: flex;
    align-items: center;
    min-width: 0;
    gap: 4px;
  }

  &__count {
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
    margin-right: 4px;
    flex-shrink: 0;
  }

  &__actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;

    :deep(.el-button) {
      margin: 0;
    }
  }
}

.mobile-file-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.mobile-file-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 12px 12px 10px;
  background: #f9f9f9;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;

  &:active {
    background: #f0f0f0;
    transform: scale(0.98);
  }

  &.is-folder {
    background: #fffbf0;

    &:active {
      background: #fff3d9;
    }
  }

  &.is-selected {
    background: var(--el-color-primary-light-9);

    &:active {
      background: var(--el-color-primary-light-8);
    }

    &.is-folder {
      background: var(--el-color-primary-light-9);

      &:active {
        background: var(--el-color-primary-light-8);
      }
    }
  }

  .file-card-checkbox {
    flex-shrink: 0;
    margin-right: 8px;
    height: 22px;
  }

  .file-card-main {
    display: flex;
    align-items: center;
    gap: 12px;
    flex: 1;
    min-width: 0;
  }

  .file-card-icon {
    flex-shrink: 0;
  }

  .file-card-info {
    flex: 1;
    min-width: 0;
  }

  .file-card-name {
    font-size: 15px;
    font-weight: 500;
    color: #333;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-bottom: 4px;
  }

  .file-card-meta {
    font-size: 12px;
    color: #909399;
    display: flex;
    align-items: center;
    gap: 4px;
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;

    .meta-divider {
      color: #dcdfe6;
    }
  }
}

</style>
