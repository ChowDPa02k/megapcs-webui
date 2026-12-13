<template>
  <el-dropdown trigger="click" placement="bottom-end" popper-class="drive-command-menu" @command="run">
    <el-button text class="row-action-trigger" :aria-label="label" :title="label" @click.stop>
      <el-icon><MoreFilled /></el-icon>
    </el-button>
    <template #dropdown>
      <el-dropdown-menu>
        <slot />
        <el-dropdown-item v-for="action in actions" :key="action.label" :command="action"
                          :icon="action.icon" :disabled="action.disabled" :title="action.hint"
                          :divided="action.destructive" :class="{ 'destructive-action': action.destructive }">
          {{ action.label }}
        </el-dropdown-item>
      </el-dropdown-menu>
    </template>
  </el-dropdown>
</template>

<script setup lang="ts">
import type { Component } from 'vue'
import { MoreFilled } from '@element-plus/icons-vue'

export interface RowAction {
  label: string
  icon: Component
  disabled?: boolean
  hint?: string
  destructive?: boolean
  run: () => void
}

defineProps<{ label: string; actions?: RowAction[] }>()

function run(action?: RowAction) {
  if (typeof action?.run === 'function' && !action.disabled) action.run()
}
</script>
