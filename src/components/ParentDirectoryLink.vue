<script lang="ts">
export const parentRow = Object.freeze({ name: '.. /' })
</script>

<script setup lang="ts">
import { Top } from '@element-plus/icons-vue'
defineProps<{ disabled: boolean }>()
defineEmits<{ navigate: [] }>()
</script>

<template>
  <button class="parent-link" type="button" :disabled="disabled" aria-label="返回上级目录"
          @click.stop="$emit('navigate')" @contextmenu.prevent.stop>
    <el-icon><Top /></el-icon>{{ parentRow.name }}
  </button>
</template>

<style scoped lang="scss">
.parent-link {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 28px;
  border: 0;
  background: none;
  font: inherit;
  color: inherit;
  cursor: pointer;
  &:disabled { color: var(--el-text-color-disabled); cursor: default; }
}
.mobile-file-list .parent-link { min-height: 44px; padding-inline: 12px; }
</style>
