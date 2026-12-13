<template>
  <div v-if="count" class="selection-bar" role="group" aria-label="选中项操作">
    <button type="button" class="selection-count" :aria-label="`清除选择，已选 ${count} 项`" @click="$emit('clear')">
      已选 {{ count }} 项 <el-icon><Close /></el-icon>
    </button>
    <slot />
  </div>
</template>

<script setup lang="ts">
import { Close } from '@element-plus/icons-vue'
defineProps<{ count: number }>()
defineEmits<{ clear: [] }>()
</script>

<style scoped>
.selection-bar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.selection-count {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 0;
  border-radius: 999px;
  padding: 5px 10px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary-dark-2);
  font: inherit;
  font-size: 13px;
  cursor: pointer;
}
</style>
