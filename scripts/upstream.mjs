import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, renameSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'

process.chdir(fileURLToPath(new URL('../', import.meta.url)))
const repo = 'komorebiCarry/BaiduPCS-Rust'
const run = (cmd, ...args) => execFileSync(cmd, args, {
  encoding: 'utf8', maxBuffer: 16 * 1024 * 1024, timeout: 120000,
  env: { ...process.env, GIT_TERMINAL_PROMPT: '0', GH_PROMPT_DISABLED: '1' },
}).trim()
const gitDir = run('git', 'rev-parse', '--absolute-git-dir')
const cache = join(gitDir, 'upstream.git')
const reviewed = join(gitDir, 'upstream-reviewed.json')
const read = file => JSON.parse(readFileSync(file, 'utf8'))
const base = read('upstream.json')
const cursor = existsSync(reviewed) ? read(reviewed) : base
const compare = (a, b) => a.published.localeCompare(b.published) || a.id - b.id
const since = compare(cursor, base) > 0 ? cursor : base
const [command = 'check', expectedId, expectedSha] = process.argv.slice(2)
if (!['check', 'skip', 'adapt'].includes(command)) throw Error('Expected check, skip or adapt')

// Always process releases in publication order, including prereleases. Never run upstream code.
const releases = run('gh', 'api', '--hostname', 'github.com', '--paginate',
  'repos/' + repo + '/releases?per_page=100', '--jq',
  '.[] | select(.draft == false and .published_at != null) | {id, published: .published_at, tag: .tag_name} | @json')
if (!releases) throw Error('Empty GitHub release feed')
const next = releases.split('\n').map(line => JSON.parse(line)).filter(r => compare(r, since) > 0).sort(compare)[0]
if (!next) {
  if (command !== 'check') throw Error('Release already processed or withdrawn')
  console.log(JSON.stringify({ pending: false, since }))
  process.exit(0)
}

const git = (...args) => run('git', '--git-dir=' + cache, ...args)
if (!existsSync(cache)) run('git', 'init', '--bare', '--quiet', cache)
for (const release of [base, next]) {
  const ref = 'refs/tags/' + release.tag
  run('git', 'check-ref-format', ref)
  git('fetch', '--quiet', '--depth=1', '--no-tags', 'https://github.com/' + repo + '.git', ref)
  const commit = git('rev-parse', 'FETCH_HEAD^{commit}')
  if (release.commit && release.commit !== commit) throw Error('Upstream baseline tag moved')
  git('update-ref', 'refs/releases/' + release.id, commit)
  release.commit = commit
}
if (command === 'check') {
  console.log(JSON.stringify({ pending: true, base, next, cache }))
  console.log(git('diff', '--no-ext-diff', '--stat', base.commit, next.commit))
} else {
  // Only advance after review of this exact tag. No-op reviews stay local.
  if (String(next.id) !== expectedId || next.commit !== expectedSha) throw Error('Release changed during review')
  const target = command === 'skip' ? reviewed : 'upstream.json'
  writeFileSync(target + '.tmp', JSON.stringify(next, null, 2) + '\n')
  renameSync(target + '.tmp', target)
}
