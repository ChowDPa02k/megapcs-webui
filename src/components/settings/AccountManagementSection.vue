<template>
  <div class="account-management">
    <div class="account-toolbar">
      <el-tag size="small" type="info" effect="plain" class="account-toolbar__count">
        {{ authStore.accounts.length }} 个账号
      </el-tag>
      <div class="account-toolbar__actions">
        <el-button :icon="Refresh" :loading="refreshing" aria-label="刷新账号" @click="refresh" />
        <el-button type="primary" @click="addAccount">
          <el-icon><Plus /></el-icon>
          添加账号
        </el-button>
      </div>
    </div>

    <!-- 空状态 -->
    <el-empty v-if="authStore.accounts.length === 0" description="暂无账号" :image-size="80">
      <el-button type="primary" @click="addAccount">
        <el-icon><Plus /></el-icon>
        登录新账号
      </el-button>
    </el-empty>

    <ul v-else class="account-list">
      <li v-for="row in authStore.accounts" :key="row.uid">
        <div class="account-cell">
          <VipAvatar
              :src="row.avatar_url"
              :size="32"
              :vip-type="row.vip_type"
              :vip-level="row.vip_level"
          />
          <div class="account-cell__info">
            <span class="account-cell__name">
              {{ row.nickname || row.username }}
            </span>
            <span v-if="row.nickname && row.nickname !== row.username" class="account-cell__sub">{{ row.username }}</span>
            <span class="account-cell__sub">UID {{ row.uid }}</span>
          </div>
        </div>
        <div class="account-tags">
          <el-tag v-if="row.vip_type" :type="row.vip_type === 2 ? 'primary' : 'warning'" effect="plain" size="small">
            {{ vipLabel(row.vip_type, row.vip_level) }}
          </el-tag>
          <span v-else class="account-cell__sub">普通用户</span>
          <el-tag v-if="row.uid === authStore.activeUid" type="primary" effect="dark" size="small">
            当前活跃
          </el-tag>
          <el-tag v-else type="info" effect="plain" size="small">
            空闲
          </el-tag>
        </div>
        <div class="account-actions">
          <el-button
              v-if="row.uid !== authStore.activeUid"
              type="primary"
              size="small"
              text
              :loading="busyUid === row.uid && busyAction === 'switch'"
              @click="switchTo(row.uid)"
          >
            切换
          </el-button>
          <el-button
              type="danger"
              size="small"
              text
              :loading="busyUid === row.uid && busyAction === 'delete'"
              @click="confirmDelete(row)"
          >
            删除
          </el-button>
        </div>
      </li>
    </ul>

    <!-- 服务端只读模式提示 -->
    <SettingsNotice
        v-if="authStore.readonlyMode"
        type="warning"
        class="account-readonly-banner"
        title="服务端已进入只读保护模式"
        description="服务端检测到数据异常，已进入只读保护模式以避免数据损坏。请先重启后端再次尝试自动修复；若重启后仍未恢复，请还原升级前备份的 config/ 与 wal/ 目录后重启；系统也会在升级迁移前自动备份到 config/backups/pre_migration_<时间戳>/。"
    />
  </div>
</template>

<script setup lang="ts">
import SettingsNotice from '@/components/settings/SettingsNotice.vue'
/**
 * 账号管理 Section
 *
 * 嵌入 SettingsView 内作为独立设置分区 `#section-accounts`。
 * 提供：
 *   - 账号列表（昵称 / 用户名 / UID / VIP / 活跃状态）
 *   - 添加账号（→ /login?mode=add）
 *   - 切换活跃账号（HTTP，store.switchAccount）
 *   - 强制删除账号（HTTP，store.deleteAccount(uid, force=true)）
 *   - 服务端只读模式提示横幅
 *
 * 服务端事件 `AccountEvent::ListChanged` 会通过 WS 推送并刷新 store，
 * 无需在此组件再主动 fetch（除非用户点击刷新按钮）。
 */
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, UserFilled, Refresh } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'
import type { AccountSummary } from '@/api/accounts'
import VipAvatar from '@/components/VipAvatar.vue'
import { vipLabel } from '@/utils/vip'

const router = useRouter()
const authStore = useAuthStore()

const refreshing = ref(false)
const busyUid = ref<number | null>(null)
const busyAction = ref<'switch' | 'delete' | null>(null)

async function refresh() {
  refreshing.value = true
  try {
    await authStore.fetchAccountList()
    ElMessage.success(`已刷新（${authStore.accounts.length} 个账号）`)
  } catch (err: any) {
    ElMessage.error(err?.message || '刷新账号列表失败')
  } finally {
    refreshing.value = false
  }
}

function addAccount() {
  router.push({ path: '/login', query: { mode: 'add' } })
}

async function switchTo(uid: number) {
  busyUid.value = uid
  busyAction.value = 'switch'
  try {
    await authStore.switchAccount(uid)
    const target = authStore.accounts.find((a) => a.uid === uid)
    ElMessage.success(`已切换到 ${target?.nickname || target?.username || `UID:${uid}`}`)
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || err?.message || '切换账号失败')
  } finally {
    busyUid.value = null
    busyAction.value = null
  }
}

async function confirmDelete(row: AccountSummary) {
  const isActive = row.uid === authStore.activeUid
  const isLast = authStore.accounts.length === 1

  let warn = `确认强制删除账号 「${row.nickname || row.username}」 (UID: ${row.uid}) ?`
  if (isActive) {
    warn += isLast
        ? '\n\n该账号是当前活跃账号，且为唯一账号。删除后将进入未登录状态，需重新扫码登录。'
        : '\n\n该账号是当前活跃账号；删除后服务端将自动切换到其它账号。'
  }
  warn += '\n\n强制删除会立即关闭该账号的所有运行中任务，且无法恢复。'

  try {
    await ElMessageBox.confirm(warn, '删除账号', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
    })
  } catch {
    return // 用户取消
  }

  busyUid.value = row.uid
  busyAction.value = 'delete'
  try {
    const newActiveUid = await authStore.deleteAccount(row.uid, true)
    if (newActiveUid === null) {
      ElMessage.success('账号已删除，已进入未登录状态')
      // 多账号 store 已清空 activeUid；跳转登录页
      router.push('/login')
    } else {
      ElMessage.success('账号已删除')
    }
  } catch (err: any) {
    ElMessage.error(err?.response?.data?.message || err?.message || '删除账号失败')
  } finally {
    busyUid.value = null
    busyAction.value = null
  }
}
</script>

<style scoped>
.account-toolbar {
  margin-bottom: 16px;
  flex-wrap: wrap;
  display: flex;
  align-items: center;
  gap: 8px;
}

.account-toolbar__count {
  margin-left: 0;
}

.account-toolbar__actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 8px;
}
.account-toolbar__actions .el-button { margin-left: 0; }

.account-management { container-type: inline-size; }
.account-list { list-style: none; margin: 0; padding: 0; }
.account-list li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto 120px;
  align-items: center;
  gap: 8px 12px;
  border-top: 1px solid var(--drive-divider);
  padding: 14px 0;
}
.account-tags { display: flex; flex-wrap: wrap; gap: 6px; }
.account-actions { justify-self: end; }
@container (max-width: 490px) {
  .account-list li { grid-template-columns: minmax(0, 1fr) auto; }
  .account-tags { grid-column: 1 / -1; padding-left: 44px; }
  .account-actions { grid-area: 1 / 2; }
}

.account-cell {
  display: flex;
  align-items: center;
  gap: 12px;
}

.account-cell__info {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.account-cell__name {
  font-weight: 500;
  font-size: 14px;
  color: var(--el-text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.account-cell__sub {
  color: var(--el-text-color-secondary);
  font-size: 12px;
}

.account-readonly-banner {
  margin-top: 16px;
}
</style>
