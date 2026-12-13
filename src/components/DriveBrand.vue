<template>
  <span class="drive-brand">
    <img src="/netdisk.svg" alt="" width="32" height="32" />
    网盘
  </span>
</template>

<style scoped>
.drive-brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 21px;
  font-weight: 700;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}

img {
  object-fit: contain;
}
</style>
