// Run with Node and an installed Chrome. Uses a disposable browser profile and mocked APIs.
import { chromium } from 'playwright-core'
import { createServer } from 'vite'
import assert from 'node:assert/strict'

const total = 100000
const server = await createServer({
  server: { host: '127.0.0.1', port: 0, open: false },
  plugins: [{
    name: 'bench-local',
    resolveId(id) { if (id === '/bench-local.js') return id },
    load(id) {
      if (id === '/bench-local.js') return `
        import { createApp } from 'vue'
        import ElementPlus from 'element-plus'
        import * as icons from '@element-plus/icons-vue'
        import 'element-plus/dist/index.css'
        import '/src/styles/main.scss'
        import View from '/src/views/LocalFilesView.vue'
        const app = createApp(View).use(ElementPlus)
        for (const [name, icon] of Object.entries(icons)) app.component(name, icon)
        app.mount('#app')
      `
    }
  }]
})
await server.listen()
let browser
try {
  browser = await chromium.launch({ channel: 'chrome', headless: true })
  for (const width of [1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 800 } })
    page.on('pageerror', error => console.error(error.message))
    await page.addInitScript(() => {
      window.longest = 0
      new PerformanceObserver(list => {
        for (const task of list.getEntries()) window.longest = Math.max(window.longest, task.duration)
      }).observe({ type: 'longtask' })
    })
    await page.route('**/bench-local.html', route => route.fulfill({
      contentType: 'text/html', body: '<div id="app"></div><script type="module" src="/bench-local.js"></script>'
    }))
    await page.route('**/api/v1/local-files?*', route => {
      const offset = Number(new URL(route.request().url()).searchParams.get('page'))
      const entries = Array.from({ length: 100 }, (_, i) => {
        const name = (offset * 100 + i) + '.zip'
        return { name, id: name, path: '/downloads/' + name, size: 1, entryType: name === '99998.zip' ? 'directory' : 'file', updatedAt: '2026-01-01' }
      })
      return route.fulfill({ json: { code: 0, data: { entries, total, hasMore: offset < 999, page: offset, currentPath: '/downloads' } } })
    })
    await page.route('**/helper/status', route => route.fulfill({
      json: { version: '0.3.0', settings: { enabled: true, archive: true, rename: true } }
    }))
    await page.route('**/helper/eligible', route => route.fulfill({
      json: { files: Object.fromEntries(route.request().postDataJSON().paths.map(path => [path, true])) }
    }))
    await page.route('**/helper/preview', route => route.fulfill({
      json: { entries: Array.from({ length: total }, (_, i) => 'member-' + i) }
    }))
    await page.route('**/helper/plan', route => route.fulfill({
      json: { paths: Array.from({ length: 9999 }, (_, i) => '/downloads/99998.zip/item' + i + '.txt') }
    }))
    await page.goto(server.resolvedUrls.local[0] + 'bench-local.html')
    await page.getByText('0.zip', { exact: true }).first().waitFor()
    await page.locator('.local-pages .btn-next').waitFor({timeout: 5000})
    await page.evaluate(() => { window.longest = 0 })
    const start = performance.now()
    await page.locator('.local-pages .number').last().click()
    const last = page.getByText('99999.zip', { exact: true }).first()
    await last.waitFor()
    const jump = performance.now() - start
    await last.click()
    await page.getByText('member-0', { exact: true }).first().waitFor({ timeout: 5000 })
    await page.waitForTimeout(400)
    const stats = await page.evaluate(() => ({
      rows: document.querySelectorAll('.el-table__row,.mobile-file-card').length,
      nodes: document.querySelectorAll('[role=treeitem]').length,
      longestTaskMs: window.longest,
      heapMiB: Math.round(performance.memory.usedJSHeapSize / 1048576)
    }))
    console.log({ width, total, lastPageMs: Math.round(jump), ...stats })
    assert.ok(stats.rows <= 101 && stats.rows >= 100)
    assert.ok(stats.nodes > 0 && stats.nodes <= 100)
    if (width > 768) {
      await page.keyboard.press('Escape')
      await page.locator('.el-drawer').waitFor({ state: 'hidden' })
      await page.getByText('99998.zip', { exact: true }).first().click({ button: 'right' })
      await page.locator('[role=menuitem]:not([aria-disabled])').first().click({ timeout: 5000 })
      await page.getByPlaceholder('查找').fill('item')
      await page.getByText('确认重命名 (9999)', { exact: true }).waitFor({ timeout: 5000 })
      const rendered = await page.locator('.el-dialog .el-table__row').count()
      console.log({ renameFiles: 9999, rendered })
      assert.equal(rendered, 50)
    }
    await page.close()
  }
} finally {
  await browser?.close()
  await server.close()
}
