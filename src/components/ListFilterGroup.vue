<template>
  <el-radio-group class="list-filter-group"><slot /></el-radio-group>
</template>

<style lang="scss">
.list-filter-group.el-radio-group {
  gap: 4px;
  .el-radio-button .el-radio-button__inner {
    border: 1px solid transparent;
    border-radius: 8px;
    box-shadow: none;
    background: var(--drive-action-secondary);
    color: var(--el-text-color-regular);
  }
  .el-radio-button.is-active .el-radio-button__inner {
    border-color: var(--el-text-color-regular);
    background: var(--el-bg-color);
    color: var(--el-text-color-primary);
  }
  .el-radio-button:focus-within .el-radio-button__original-radio:focus-visible + .el-radio-button__inner {
    outline: 2px solid var(--el-color-primary);
    outline-offset: -2px;
  }
}
</style>
