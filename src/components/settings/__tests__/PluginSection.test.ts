import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { expect, it, vi } from 'vitest'
import { helper } from '@/api/helper'
import PluginSection from '../PluginSection.vue'

vi.mock('@/api/helper', () => ({ helper: vi.fn() }))

it('从 helper 加载全局开关，只保存改动的字段，切回页面后读取其他用户的改动', async () => {
  const settings = { enabled: false, archive: true, rename: true }
  const status = () => ({ version: '0.3.0', settings: { ...settings } })
  vi.mocked(helper).mockImplementation(async (_, patch) => {
    Object.assign(settings, patch)
    return status()
  })
  const view = mount(PluginSection, { global: { plugins: [ElementPlus] } })
  try {
    await flushPromises()
    const switches = view.findAllComponents({ name: 'ElSwitch' })
    expect(switches[0].props('modelValue')).toBe(false)
    expect(view.text()).toContain('0.3.0')
    switches[0].vm.$emit('change', true)
    await flushPromises()
    expect(helper).toHaveBeenLastCalledWith('settings', { enabled: true })
    expect(switches[1].props('disabled')).toBe(false)
    settings.archive = false
    document.dispatchEvent(new Event('visibilitychange'))
    await flushPromises()
    expect(switches[1].props('modelValue')).toBe(false)
    expect(switches[2].props('modelValue')).toBe(true)
  } finally {
    view.unmount()
  }
})
