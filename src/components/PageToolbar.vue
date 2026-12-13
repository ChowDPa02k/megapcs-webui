<template>
  <div class="page-toolbar">
    <div v-if="$slots.filters" class="page-toolbar__filters"><slot name="filters" /></div>
    <div class="page-toolbar__actions"><slot /></div>
    <div v-if="$slots.context" class="page-toolbar__context"><slot name="context" /></div>
  </div>
</template>

<style lang="scss">
.page-toolbar {
  display: flex;
  flex: 0 0 auto;
  flex-direction: column;
  align-items: stretch;
  gap: 14px;
  padding: 16px var(--drive-page-inset);
  background: var(--el-bg-color);
  border-bottom: 1px solid var(--drive-divider);

  &__actions, &__context, .drive-action-group {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    min-width: 0;
    gap: 8px;
  }

  .drive-action-group { width: 100%; }

  &__filters:empty, &__context:empty { display: none; }

  &__actions {
    --toolbar-control-height: 40px;
    .list-filter-select .el-select__wrapper { min-height: var(--toolbar-control-height); }
    .el-button + .el-button { margin-inline-start: 0; }
    .el-button:not(.is-circle) { height: var(--toolbar-control-height); padding-inline: 16px; }
    .el-button:not([class*="el-button--"]) {
      --el-button-bg-color: var(--drive-action-secondary);
      --el-button-border-color: transparent;
      --el-button-hover-bg-color: var(--drive-action-secondary-hover);
      --el-button-hover-border-color: transparent;
      --el-button-hover-text-color: var(--el-text-color-primary);
      --el-button-active-bg-color: var(--drive-action-secondary-hover);
      --el-button-active-border-color: var(--drive-divider);
      --el-button-active-text-color: var(--el-text-color-primary);
    }
  }
}

.is-mobile .page-toolbar {
  padding-block: 10px;
  gap: 8px;
  .page-toolbar__actions {
    --toolbar-control-height: 32px;
    .el-button:not(.is-circle) { padding-inline: 10px; }
  }
}
</style>
