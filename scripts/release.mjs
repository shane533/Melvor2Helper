#!/usr/bin/env node
/**
 * 发布新版本：把 CHANGELOG 的 [Unreleased] 提升为正式版本，并同步版本号。
 * 版本源：有 package.json 就用它的 version，否则用仓库根的 VERSION 文件。
 *
 * 用法：node scripts/release.mjs patch|minor|major [--confirm-major] [--dry-run]
 */
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const ROOT = process.cwd()
const LEVELS = ['patch', 'minor', 'major']

const args = process.argv.slice(2)
const level = args.find((arg) => LEVELS.includes(arg))
const confirmedMajor = args.includes('--confirm-major')
const dryRun = args.includes('--dry-run')

function fail(message) {
  console.error(`✖ ${message}`)
  process.exit(1)
}

if (!level) {
  fail('用法：node scripts/release.mjs <patch|minor|major> [--confirm-major] [--dry-run]')
}
if (level === 'major' && !confirmedMajor) {
  fail('MAJOR 只在用户明确要求时升，确认请加 --confirm-major')
}

const pkgPath = join(ROOT, 'package.json')
const versionPath = join(ROOT, 'VERSION')
const changelogPath = join(ROOT, 'CHANGELOG.md')

let current
let writeVersion

if (existsSync(pkgPath)) {
  const pkg = JSON.parse(readFileSync(pkgPath, 'utf8'))
  current = String(pkg.version ?? '')
  writeVersion = (next) => {
    pkg.version = next
    writeFileSync(pkgPath, `${JSON.stringify(pkg, null, 2)}\n`)
  }
} else if (existsSync(versionPath)) {
  current = readFileSync(versionPath, 'utf8').trim()
  writeVersion = (next) => writeFileSync(versionPath, `${next}\n`)
} else {
  fail('既没有 package.json 也没有 VERSION，先运行 node scripts/adopt.mjs')
}

if (!existsSync(changelogPath)) {
  fail('找不到 CHANGELOG.md，先运行 node scripts/adopt.mjs')
}

const matched = /^(\d+)\.(\d+)\.(\d+)$/.exec(current)
if (!matched) fail(`当前版本号不合法：${current}`)

const [major, minor, patch] = matched.slice(1).map(Number)
const next =
  level === 'major'
    ? `${major + 1}.0.0`
    : level === 'minor'
      ? `${major}.${minor + 1}.0`
      : `${major}.${minor}.${patch + 1}`

const changelog = readFileSync(changelogPath, 'utf8')
const headings = [...changelog.matchAll(/^## \[([^\]]+)\](?: - (\d{4}-\d{2}-\d{2}))?\s*$/gm)].map((match) => ({
  name: match[1],
  start: match.index ?? 0,
  end: (match.index ?? 0) + match[0].length,
}))

const unreleasedIndex = headings.findIndex((item) => item.name === 'Unreleased')
if (unreleasedIndex < 0) fail('CHANGELOG.md 里找不到 "## [Unreleased]" 段')

const unreleased = headings[unreleasedIndex]
const nextHeading = headings[unreleasedIndex + 1]
const body = changelog.slice(unreleased.end, nextHeading ? nextHeading.start : changelog.length).trim()

if (!body) fail('CHANGELOG.md 的 [Unreleased] 是空的，先把这次改了什么写进去')

const now = new Date()
const pad = (value) => String(value).padStart(2, '0')
const date = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`

const before = changelog.slice(0, unreleased.start)
const after = nextHeading ? changelog.slice(nextHeading.start) : ''
const updated = `${before}## [Unreleased]\n\n## [${next}] - ${date}\n\n${body}\n\n${after ? `${after.trimEnd()}\n` : ''}`

if (dryRun) {
  console.log(`（dry-run）${current} → ${next}`)
  console.log(updated.slice(updated.indexOf('## [Unreleased]')))
  process.exit(0)
}

writeVersion(next)
writeFileSync(changelogPath, updated)

console.log(`✔ 版本 ${current} → ${next}`)
console.log('  版本源与 CHANGELOG.md 已更新')
console.log(`  下一步：提交并打 tag v${next}`)
