<template>
  <el-container class="main-layout" :class="{ 'is-mobile': isMobile }">
    <!-- PC端侧边栏 -->
    <aside v-if="!isMobile && activeMenu === '/settings'" class="sidebar settings-sidebar">
      <router-link class="settings-back" :to="settingsReturn">
        <el-icon><Back /></el-icon>系统设置
      </router-link>
      <div ref="settingsNavHost" class="settings-nav-host" />
    </aside>
    <el-aside v-else-if="!isMobile" :width="isCollapse ? '64px' : 'clamp(224px, 20vw, 280px)'" class="sidebar">
      <div class="logo" :class="{ collapsed: isCollapse }">
        <DriveBrand v-if="!isCollapse" />
        <el-button text circle class="collapse-button"
                   :aria-label="isCollapse ? '展开侧栏' : '收起侧栏'"
                   :aria-expanded="!isCollapse"
                   :icon="isCollapse ? DArrowRight : DArrowLeft"
                   @click="toggleCollapse" />
      </div>

      <el-menu
          :default-active="activeMenu"
          :collapse="isCollapse"
          :collapse-transition="false"
          class="sidebar-menu"
          router
      >
        <el-menu-item index="/files">
          <el-icon><MostlyCloudy /></el-icon>
          <template #title>网盘管理</template>
        </el-menu-item>

        <el-menu-item index="/local">
          <el-icon><Folder /></el-icon>
          <template #title>本地文件</template>
        </el-menu-item>

        <el-menu-item index="/downloads">
          <el-icon><Download /></el-icon>
          <span v-if="isCollapse && downloadIndicator" class="menu-icon-badge" :class="{ 'has-failed': downloadIndicator.failed > 0 }">
            {{ formatBadge(downloadIndicator.remaining) }}
          </span>
          <template #title>
            <span>下载管理</span>
            <MenuTransferProgress v-if="!isCollapse" :indicator="downloadIndicator" mode="sidebar" />
          </template>
        </el-menu-item>

        <el-menu-item index="/uploads">
          <el-icon><Upload /></el-icon>
          <span v-if="isCollapse && uploadIndicator" class="menu-icon-badge" :class="{ 'has-failed': uploadIndicator.failed > 0 }">
            {{ formatBadge(uploadIndicator.remaining) }}
          </span>
          <template #title>
            <span>上传管理</span>
            <MenuTransferProgress v-if="!isCollapse" :indicator="uploadIndicator" mode="sidebar" />
          </template>
        </el-menu-item>

        <el-menu-item index="/transfers">
          <el-icon><Share /></el-icon>
          <template #title>转存管理</template>
        </el-menu-item>

        <el-menu-item index="/share-sync">
          <el-icon><Connection /></el-icon>
          <template #title>分享同步</template>
        </el-menu-item>

        <el-menu-item index="/autobackup">
          <el-icon><Refresh /></el-icon>
          <template #title>自动备份</template>
        </el-menu-item>

        <el-menu-item index="/cloud-dl">
          <el-icon><Link /></el-icon>
          <template #title>离线下载</template>
        </el-menu-item>

        <el-menu-item index="/shares">
          <el-icon><Share /></el-icon>
          <template #title>分享管理</template>
        </el-menu-item>

        <el-menu-item index="/settings">
          <el-icon><Setting /></el-icon>
          <template #title>系统设置</template>
        </el-menu-item>
      </el-menu>


    </el-aside>

    <!-- 移动端抽屉导航 -->
    <el-drawer
        v-model="drawerVisible"
        :with-header="false"
        direction="ltr"
        size="240px"
        class="mobile-drawer"
        :z-index="2000"
    >
      <div class="drawer-content">
        <div class="drawer-logo">
          <DriveBrand />
        </div>

        <el-menu
            :default-active="activeMenu"
            :collapse-transition="false"
            class="drawer-menu"
            router
            @select="handleMenuSelect"
        >
          <el-menu-item index="/files">
            <el-icon><MostlyCloudy /></el-icon>
            <span>网盘管理</span>
          </el-menu-item>

          <el-menu-item index="/local">
            <el-icon><Folder /></el-icon>
            <span>本地文件</span>
          </el-menu-item>

          <el-menu-item index="/downloads">
            <el-icon><Download /></el-icon>
            <span>下载管理</span>
            <MenuTransferProgress :indicator="downloadIndicator" mode="drawer" />
          </el-menu-item>

          <el-menu-item index="/uploads">
            <el-icon><Upload /></el-icon>
            <span>上传管理</span>
            <MenuTransferProgress :indicator="uploadIndicator" mode="drawer" />
          </el-menu-item>

          <el-menu-item index="/transfers">
            <el-icon><Share /></el-icon>
            <span>转存管理</span>
          </el-menu-item>

          <el-menu-item index="/share-sync">
            <el-icon><Connection /></el-icon>
            <span>分享同步</span>
          </el-menu-item>

          <el-menu-item index="/autobackup">
            <el-icon><Refresh /></el-icon>
            <span>自动备份</span>
          </el-menu-item>

          <el-menu-item index="/cloud-dl">
            <el-icon><Link /></el-icon>
            <span>离线下载</span>
          </el-menu-item>

          <el-menu-item index="/shares">
            <el-icon><Share /></el-icon>
            <span>分享管理</span>
          </el-menu-item>

          <el-menu-item index="/settings">
            <el-icon><Setting /></el-icon>
            <span>系统设置</span>
          </el-menu-item>
        </el-menu>

        <!-- 抽屉底部用户信息 -->
        <div class="drawer-footer">
          <div class="drawer-user" @click="handleUserClick">
            <VipAvatar
                :size="36"
                :src="userAvatar"
                :vip-type="authStore.activeAccount?.vip_type"
                :vip-level="authStore.activeAccount?.vip_level"
            />
            <span class="drawer-username">{{ username }}</span>
          </div>
          <div class="drawer-logout-buttons">
            <el-button type="danger" plain size="small" @click="handleDrawerLogout">
              <el-icon><SwitchButton /></el-icon>
              退出百度
            </el-button>
            <el-button v-if="webAuthStore.isAuthEnabled" type="warning" plain size="small" @click="handleDrawerWebLogout">
              <el-icon><Lock /></el-icon>
              退出Web
            </el-button>
          </div>
        </div>
      </div>
    </el-drawer>

    <!-- 主内容区 -->
    <el-container class="main-container">
      <!-- 顶部栏 -->
      <el-header height="60px" class="top-header">
        <div v-if="activeMenu === '/settings' && !isMobile" ref="settingsActionsHost" class="settings-actions-host" />
        <div v-else v-show="activeMenu !== '/files' || isMobile" class="header-left">
          <!-- 移动端菜单按钮 -->
          <el-button
              v-if="isMobile"
              :icon="Menu"
              circle
              class="mobile-menu-btn"
              @click="drawerVisible = true"
          />
          <h3>{{ pageTitle }}</h3>
        </div>

        <div v-show="activeMenu === '/files' && !isMobile" ref="fileSearchHost" class="header-search" />
        <div class="header-right">
          <!-- 多账号横向快捷切换条（系统设置 → 界面偏好 开启；移动端空间不足不显示） -->
          <AccountQuickBar v-if="showAccountQuickBar" class="account-quick-bar-slot" />
          <!--
            多账号切换器。
            单一 dropdown 同时承担：账号切换 / 添加账号 / 账号管理 + 个人信息 / 退出百度账号 / 退出 Web 认证。
            避免两个相同头像+名称的 dropdown 并列起来在视觉上重复。
          -->
          <AccountSwitcher
              class="account-switcher-slot"
              :show-web-logout="webAuthStore.isAuthEnabled"
              @profile="profileDialogVisible = true"
              @logout="handleLogout"
              @web-logout="handleWebLogout"
          />
        </div>
      </el-header>

      <!-- 内容区 -->
      <el-main class="main-content" :class="{ 'has-tabbar': isMobile }">
        <router-view v-slot="{ Component }">
          <transition name="fade-slide" mode="out-in" @after-enter="handleViewEntered">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>

    <!-- 移动端底部导航栏 -->
    <div v-if="isMobile" class="mobile-tabbar">
      <div
          v-for="item in tabbarItems"
          :key="item.path"
          class="tabbar-item"
          :class="{ active: activeMenu === item.path }"
          @click="navigateTo(item.path)"
      >
        <span class="tabbar-icon">
          <el-icon :size="22">
            <component :is="item.icon" />
          </el-icon>
          <span
              v-if="tabbarIndicator(item.path)"
              class="tabbar-badge"
              :class="{ 'has-failed': tabbarIndicator(item.path)!.failed > 0 }"
          >
            {{ formatBadge(tabbarIndicator(item.path)!.remaining) }}
          </span>
        </span>
        <span class="tabbar-label">{{ item.label }}</span>
      </div>
    </div>

    <!-- 个人信息弹窗 -->
    <UserProfileDialog v-model="profileDialogVisible" :user="authStore.activeProfile" />
  </el-container>
</template>

<script setup lang="ts">
import DriveBrand from '@/components/DriveBrand.vue'
import { provide, ref, computed, watch, markRaw, onMounted, onUnmounted } from 'vue'
import { storeToRefs } from 'pinia'
import { useRoute, useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { useWebAuthStore } from '@/stores/webAuth'
import { useIsMobile } from '@/utils/responsive'
import UserProfileDialog from '@/components/UserProfileDialog.vue'
import AccountSwitcher from '@/components/AccountSwitcher.vue'
import AccountQuickBar from '@/components/AccountQuickBar.vue'
import MenuTransferProgress from '@/components/MenuTransferProgress.vue'
import VipAvatar from '@/components/VipAvatar.vue'
import { useTaskSummaryStore, type TransferIndicator } from '@/stores/taskSummary'
import { useUiPrefsStore } from '@/stores/uiPrefs'
import {
  Back,
  Folder,
  MostlyCloudy,
  Download,
  Upload,
  Setting,
  SwitchButton,
  DArrowLeft,
  DArrowRight,
  Share,
  Menu,
  Refresh,
  Lock,
  Link,
  Connection,
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const webAuthStore = useWebAuthStore()
const taskSummaryStore = useTaskSummaryStore()
const { downloadIndicator, uploadIndicator } = storeToRefs(taskSummaryStore)

const uiPrefsStore = useUiPrefsStore()

// 菜单上的上传/下载进度：布局挂载期间持续轮询
onMounted(() => taskSummaryStore.start())
// 界面偏好（快捷切换条、网盘目录记忆等）依赖后端配置
onMounted(() => uiPrefsStore.ensureLoaded())
onUnmounted(() => taskSummaryStore.stop())

function tabbarIndicator(path: string): TransferIndicator | null {
  if (path === '/downloads') return downloadIndicator.value
  if (path === '/uploads') return uploadIndicator.value
  return null
}

function formatBadge(n: number): string {
  return n > 99 ? '99+' : String(n)
}

// 响应式检测
const isMobile = useIsMobile()
const settingsNavHost = ref<HTMLElement | null>(null)
const settingsActionsHost = ref<HTMLElement | null>(null)
provide('settingsNavHost', settingsNavHost)
provide('settingsActionsHost', settingsActionsHost)
const settingsReturn = ref('/files')
watch(() => route.path, (path, from) => {
  if (path === '/settings' && from) settingsReturn.value = from
})
const fileSearchHost = ref<HTMLElement | null>(null)
provide('fileSearchHost', fileSearchHost)

const showAccountQuickBar = computed(
    () => uiPrefsStore.accountQuickBar && !isMobile.value && authStore.hasMultipleAccounts,
)

// 状态
const isCollapse = ref(false)
const drawerVisible = ref(false)
const profileDialogVisible = ref(false)

// 底部导航栏配置
const tabbarItems = [
  { path: '/files', label: '文件', icon: markRaw(MostlyCloudy) },
  { path: '/downloads', label: '下载', icon: markRaw(Download) },
  { path: '/uploads', label: '上传', icon: markRaw(Upload) },
  { path: '/autobackup', label: '备份', icon: markRaw(Refresh) },
  { path: '/settings', label: '设置', icon: markRaw(Setting) },
]

// 计算属性
const activeMenu = computed(() => route.path)
const username = computed(() => authStore.username || '未登录')
const userAvatar = computed(() => authStore.avatar)

const pageTitle = computed(() => {
  const titles: Record<string, string> = {
    '/files': '网盘管理',
    '/local': '本地文件',
    '/downloads': '下载管理',
    '/uploads': '上传管理',
    '/transfers': '转存管理',
    '/share-sync': '分享同步',
    '/autobackup': '自动备份',
    '/cloud-dl': '离线下载',
    '/shares': '分享管理',
    '/settings': '系统设置',
  }
  return titles[route.path] || '网盘'
})

// 切换侧边栏折叠状态
function toggleCollapse() {
  isCollapse.value = !isCollapse.value
}

// 底部导航栏点击
function navigateTo(path: string) {
  router.push(path)
}

// 抽屉菜单选择（关闭抽屉）
function handleMenuSelect() {
  drawerVisible.value = false
}

// 抽屉用户点击
function handleUserClick() {
  profileDialogVisible.value = true
}

// 抽屉退出百度账号
async function handleDrawerLogout() {
  drawerVisible.value = false
  await handleLogout()
}

// 抽屉退出 Web 认证
async function handleDrawerWebLogout() {
  drawerVisible.value = false
  await handleWebLogout()
}

// 抽屉退出登录
async function handleLogout() {
  try {
    await ElMessageBox.confirm('确定要退出当前账号吗？', '退出确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    drawerVisible.value = false
    await authStore.logout()
    ElMessage.success('已退出当前账号')
    router.push('/login')
  } catch (error) {
    if (error !== 'cancel') {
      console.error('退出登录失败:', error)
    }
  }
}

// Web 认证登出
async function handleWebLogout() {
  try {
    await ElMessageBox.confirm('确定要退出 Web 认证吗？退出后需要重新登录才能访问。', '退出确认', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await webAuthStore.logout()
    ElMessage.success('已退出 Web 认证')
    router.push('/web-login')
  } catch (error) {
    if (error !== 'cancel') {
      console.error('退出 Web 认证失败:', error)
    }
  }
}

// 路由切换进入动画结束后，触发一次 resize，让 el-table 等基于尺寸的组件重新布局。
// 视图在 <transition> 进行中挂载会量到中间态尺寸，导致表格留白；动画收尾补一次重算修正。
function handleViewEntered() {
  window.dispatchEvent(new Event('resize'))
}

// 监听路由变化，移动端自动关闭抽屉
watch(
    () => route.path,
    () => {
      if (isMobile.value) {
        drawerVisible.value = false
      }
    }
)
</script>

<style scoped lang="scss">
.main-layout {
  width: 100%;
  height: 100vh;
  // 移动浏览器地址栏/工具栏会占用部分 100vh，支持时改用动态视口高度
  height: 100dvh;
  display: flex;
  flex-direction: row;

  &.is-mobile {
    flex-direction: column;
  }
}

.main-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  // 纵向 flex 子项默认 min-height:auto，会被内容撑高；置 0 才能被约束在视口内
  min-height: 0;
}


.sidebar {
  display: flex;
  flex-direction: column;
  background: var(--drive-sidebar);
  border-right: 1px solid var(--el-border-color-lighter);
  transition: width 0.3s;
  overflow: hidden;
  flex-shrink: 0;

  .logo {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 76px;
    padding: 0 16px 0 20px;

    .collapse-button { margin-left: auto; }

    &.collapsed {
      padding: 0;
      justify-content: center;
      .collapse-button { margin: 0; }
    }
  }


}

.sidebar-menu,
.drawer-menu {
  --el-menu-base-level-padding: 20px;
  --el-menu-item-height: 52px;
  --el-menu-icon-width: 24px;
  --el-menu-text-color: var(--el-text-color-primary);
  --el-menu-active-color: var(--el-text-color-primary);
  --el-menu-hover-bg-color: #ededee;
  flex: 1;
  min-height: 0;
  overflow: hidden auto;
  border: 0;
  background: transparent;

  :deep(.el-menu-item) {
    position: relative;
    font-size: 15px;
    overflow: hidden;

    .el-icon {
      font-size: 22px;
      margin-right: 14px;
    }

    &.is-active {
      background: white;
      box-shadow: inset 4px 0 var(--el-color-primary);
      font-weight: 650;
    }

    &:focus-visible {
      outline: 2px solid var(--el-color-primary);
      outline-offset: -3px;
    }
  }
}

.settings-sidebar { width: clamp(210px, 20vw, 280px); }
.settings-nav-host { flex: 1; min-height: 0; }
.settings-back {
  display: flex;
  align-items: center;
  gap: 14px;
  height: 66px;
  padding: 0 22px;
  color: var(--el-text-color-primary);
  font-size: 20px;
  text-decoration: none;
}

.top-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: white;
  border-bottom: 1px solid #e0e0e0;
  padding: 0 20px;
  flex-shrink: 0;

  .settings-actions-host { flex-shrink: 0; }

  .header-search {
    flex: 1 1 460px;
    max-width: 660px;
    min-width: 0;
  }

  .header-left {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-shrink: 0;

    .mobile-menu-btn {
      flex-shrink: 0;
    }

    h3 {
      margin: 0;
      font-size: 18px;
      color: #333;
    }
  }

  .header-right {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 12px;
    min-width: 0;
    margin-left: 16px;

    .account-quick-bar-slot {
      flex: 0 1 auto;
    }

    .account-switcher-slot {
      // AccountSwitcher 自管理触发器样式；这里仅控制布局间距
      flex: 0 0 auto;
    }

  }
}

.main-content {
  padding: 0;
  background: #f5f5f5;
  overflow: hidden;
  flex: 1;
  // 同上：允许内容区收缩到可用高度，由各页面在内部滚动
  min-height: 0;

  // 移动端有底部导航栏时，增加底部内边距
  &.has-tabbar {
    padding-bottom: 0;
  }
}

// =====================
// 移动端抽屉导航样式
// =====================
.drawer-content {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--drive-sidebar);
  border-right: 1px solid var(--el-border-color-lighter);

  .drawer-logo {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 12px;
    height: 60px;
    padding: 0 20px;
    border-bottom: 1px solid var(--el-border-color-lighter);
    color: var(--el-text-color-primary);
    font-size: 18px;
    font-weight: 600;
  }

  .drawer-footer {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    // 与菜单项相同的水平内边距（el-menu-item 默认 20px）
    padding: 12px 20px;
    box-sizing: border-box;
    border-top: 1px solid var(--el-border-color-lighter);
    background: var(--drive-sidebar);

    .drawer-user {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
      flex: 1 1 auto;
      cursor: pointer;

      .drawer-username {
        color: var(--el-text-color-primary);
        font-size: 14px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
    }

    .drawer-logout-buttons {
      display: flex;
      flex-direction: column;
      gap: 8px;
      flex-shrink: 0;
    }
  }
}

// 抽屉全局样式覆盖
:global(.mobile-drawer) {
  .el-drawer__body {
    padding: 0 !important;
  }
}

// =====================
// 移动端底部导航栏样式
// =====================
.mobile-tabbar {
  display: flex;
  justify-content: space-around;
  align-items: center;
  height: 56px;
  background: white;
  border-top: 1px solid #e0e0e0;
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  z-index: 1000;
  // iOS 安全区域适配
  padding-bottom: env(safe-area-inset-bottom, 0px);

  .tabbar-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    flex: 1;
    height: 100%;
    padding: 6px 0;
    color: #909399;
    cursor: pointer;
    transition: color 0.2s;
    // 最小触摸区域 44x44
    min-width: 44px;
    min-height: 44px;

    // 触摸反馈
    &:active {
      background-color: rgba(64, 158, 255, 0.1);
    }

    &.active {
      color: var(--el-color-primary);

      .tabbar-label {
        font-weight: 600;
      }
    }

    .tabbar-label {
      font-size: 11px;
      margin-top: 2px;
    }

    .tabbar-icon {
      position: relative;
      display: inline-flex;
    }
  }
}

// 上传/下载未完成数角标（折叠侧边栏图标 / 移动端底部导航图标）
.menu-icon-badge,
.tabbar-badge {
  position: absolute;
  min-width: 16px;
  height: 16px;
  padding: 0 4px;
  border-radius: 8px;
  background: var(--el-color-primary);
  color: white;
  font-size: 10px;
  font-weight: 600;
  line-height: 16px;
  text-align: center;
  font-variant-numeric: tabular-nums;
  box-sizing: border-box;
  pointer-events: none;

  &.has-failed {
    background: #f56c6c;
  }
}

.menu-icon-badge {
  top: 8px;
  left: 34px;
  box-shadow: 0 0 0 1.5px var(--drive-sidebar);
}

.tabbar-badge {
  top: -6px;
  left: 14px;
  box-shadow: 0 0 0 1.5px white;
}

// 移动端内容区高度：视口 - 顶部栏 60px - fixed 底部导航栏 56px - 安全区
// 注意：env() 的回退值必须带单位（0px）。写成 env(..., 0) 时 calc(长度 - 数字) 在计算值阶段无效，
// 整条 height 声明失效退回 auto，内容区会被内容撑高、被外层 overflow:hidden 裁掉而无法滚动
// （离线下载 / 分享管理 / 系统设置 只能看到前几项的根因）。
.is-mobile {
  .main-content {
    flex: none;
    height: calc(100vh - 60px - 56px - env(safe-area-inset-bottom, 0px));
    height: calc(100dvh - 60px - 56px - env(safe-area-inset-bottom, 0px));
  }
}

// =====================
// 过渡动画
// =====================
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.2s;
}

.fade-slide-enter-from {
  opacity: 0;
  transform: translateX(-10px);
}

.fade-slide-leave-to {
  opacity: 0;
  transform: translateX(10px);
}

// =====================
// 移动端响应式调整
// =====================
@media (max-width: 767px) {
  .top-header {
    padding: 0 12px;

    .header-left {
      h3 {
        font-size: 16px;
        white-space: nowrap;
      }
    }

    // 窄屏 + 长昵称时账号切换器会压到页面标题上：右侧允许收缩，昵称按视口宽度省略
    .header-right {
      margin-left: 8px;
    }

    .account-switcher-slot {
      flex: 0 1 auto;
      min-width: 0;
    }

    .account-switcher-slot :deep(.account-switcher__name) {
      // 不超过桌面端的 120px，窄屏按视口宽度收缩
      max-width: min(120px, 30vw);
    }
  }
}
</style>
