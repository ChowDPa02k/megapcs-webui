<script setup lang="ts">
import { CircleCheckFilled, InfoFilled, WarningFilled } from '@element-plus/icons-vue'

const icons = { info: InfoFilled, neutral: InfoFilled, warning: WarningFilled, error: WarningFilled, success: CircleCheckFilled }
withDefaults(defineProps<{
  type?: keyof typeof icons
  title?: string
  description?: string
}>(), { type: 'info' })
</script>

<template>
  <div class="settings-notice" :class="type" :role="type === 'error' ? 'alert' : 'note'">
    <component :is="icons[type]" aria-hidden="true" />
    <div>
      <div v-if="title || $slots.title" :class="{ heading: description || $slots.default }">
        <slot name="title">{{ title }}</slot>
      </div>
      <slot>{{ description }}</slot>
    </div>
  </div>
</template>

<style scoped>
.settings-notice {
  --tone: #1476a8;
  display: grid;
  grid-template-columns: 17px minmax(0, 1fr);
  gap: 10px;
  width: fit-content;
  max-width: 100%;
  box-sizing: border-box;
  padding: 7px 11px;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 7%, white);
  border: 1px solid color-mix(in srgb, var(--tone) 40%, white);
  border-radius: 4px;
  font-size: 14px;
  line-height: 1.55;
  text-align: left;
  overflow-wrap: anywhere;
}
.neutral {
  --tone: var(--el-text-color-regular);
  background: var(--drive-sidebar);
  border-color: var(--drive-divider);
}
.warning { --tone: #955900; }
.error { --tone: var(--el-color-primary); }
.success { --tone: #187354; }
.settings-notice > svg { width: 17px; height: 17px; margin-top: 2px; }
.heading { margin-bottom: 4px; font-weight: 600; }
</style>
