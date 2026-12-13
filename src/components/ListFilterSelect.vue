<template>
  <el-select class="list-filter-select" popper-class="drive-filter-options">
    <el-option v-for="option in options" :key="option.value" :label="option.label" :value="option.value" />
  </el-select>
</template>

<script setup lang="ts">
defineProps<{ options: readonly { value: string | number; label: string }[] }>()
</script>

<style lang="scss">
.list-filter-select .el-select__wrapper {
  background: var(--drive-action-secondary);
  box-shadow: none;
  border-radius: 8px;

  &.is-focused {
    box-shadow: inset 0 0 0 1px var(--el-text-color-regular);
  }
}
.drive-filter-options.el-popper {
  border-radius: var(--drive-menu-radius);
  .el-select-dropdown__item.is-selected { color: var(--el-text-color-primary); }
}
</style>
