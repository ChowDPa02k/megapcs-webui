// Run with node scripts/check-file-hover.mjs and an installed Chrome.
import { chromium } from 'playwright-core'
import { createServer } from 'vite'
import assert from 'node:assert/strict'
const server = await createServer({
  server: { host: '127.0.0.1', port: 0 },
  plugins: [
    {
      name: 'probe',
      resolveId(id) {
        if (id === '/probe.js') return id
      },
      load(id) {
        if (id === '/probe.js')
          return `
import {createApp} from 'vue'
import {createPinia} from 'pinia'
import {createRouter,createMemoryHistory} from 'vue-router'
import ElementPlus from 'element-plus'
import * as icons from '@element-plus/icons-vue'
import 'element-plus/dist/index.css'
import '/src/styles/main.scss'
import Files from '/src/views/FilesView.vue'
import Local from '/src/views/LocalFilesView.vue'
const app=createApp(location.search==='?local'?Local:Files)
app.use(createPinia()).use(createRouter({history:createMemoryHistory(),routes:[{path:'/',component:Files}]})).use(ElementPlus)
for(const [name,icon] of Object.entries(icons))app.component(name,icon)
app.mount('#app')
`
      },
    },
  ],
})
await server.listen()
const browser = await chromium.launch({ channel: 'chrome' })
try {
  for (const mode of ['files', 'local']) {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 2,
    })
    const list = Array.from({ length: 12 }, (_, i) => ({
      id: String(i),
      name: 'file' + i,
      server_filename: 'file' + i,
      path: '/file' + i,
      entryType: 'directory',
      isdir: 1,
      fs_id: i + 1,
      server_mtime: 1700000000,
      updatedAt: '2026-01-01',
    }))
    await page.route('**/api/v1/**', (r) =>
      r.fulfill({
        json: {
          code: 0,
          data: {
            entries: list,
            list,
            currentPath: '/',
            total: 12,
            page: 0,
            download: {},
          },
        },
      }),
    )
    await page.route('**/helper/**', (r) =>
      r.fulfill({ json: { version: '0.3.0', settings: { enabled: false } } }),
    )
    await page.route('**/probe.html*', (r) =>
      r.fulfill({
        contentType: 'text/html',
        body: '<div id="app"></div><script type="module" src="/probe.js"></script>',
      }),
    )
    await page.goto(server.resolvedUrls.local[0] + 'probe.html?' + mode)
    const rows = page.locator('.file-list .el-table__row')
    await rows.nth(12).waitFor({ timeout: 7000 })
    await page.waitForTimeout(400)
    const coords = () =>
      rows.evaluateAll((rs) =>
        rs.map((r) => {
          const b = r.getBoundingClientRect()
          return [b.x + 150, b.y + b.height / 2]
        }),
      )
    let points = await coords()
    async function pixels() {
      const png = await page.screenshot({
        clip: { x: 500, y: 0, width: 5, height: 900 },
        scale: 'css',
      })
      return page.evaluate(
        async ([png, points]) => {
          const bitmap = await createImageBitmap(
            await (await fetch('data:image/png;base64,' + png)).blob(),
          )
          const ctx = new OffscreenCanvas(5, 900).getContext('2d')
          ctx.drawImage(bitmap, 0, 0)
          return points.map(
            ([, y]) => ctx.getImageData(2, Math.floor(y), 1, 1).data[0],
          )
        },
        [png.toString('base64'), points],
      )
    }
    const before = await pixels()
    for (let i = 0; i < 5; i++) {
      for (let j = 1; j <= 12; j++)
        await page.mouse.move(...points[i % 2 ? 13 - j : j])
    }
    await page.waitForTimeout(180)
    const inside = await pixels()
    await page.mouse.move(0, 0)
    await page.waitForTimeout(180)
    const outside = await pixels()
    // A stale background may be painted even after the computed style is transparent.
    assert.deepEqual(inside, [...before.slice(0, 12), 248])
    assert.deepEqual(outside, before)
    await rows.nth(3).locator('.el-checkbox').click()
    points = await coords()
    await page.mouse.move(...points[5])
    await page.waitForTimeout(180)
    assert.equal((await pixels())[3], 247)
    const duration = () =>
      rows
        .nth(5)
        .evaluate(
          (row) =>
            getComputedStyle(row.children[1], '::before').transitionDuration,
        )
    assert.equal(await duration(), '0s')
    await page.mouse.move(0, 0)
    assert.equal(await duration(), '0.08s')
    await page.emulateMedia({ reducedMotion: 'reduce' })
    assert.equal(await duration(), '0s')
    console.log(mode, 'hover and selection passed')
    await page.close()
  }
} finally {
  await browser.close()
  await server.close()
}
