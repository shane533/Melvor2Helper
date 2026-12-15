#!/usr/bin/env node
/**
 * 把一个仓库接入版本管理机制：复制脚本、确定版本源、生成 CHANGELOG。
 *
 * 用法：node scripts/adopt.mjs [--dir <仓库路径>] [--initial-version 0.1.0]
 *
 * 重复执行是安全的：脚本会更新，已有的 CHANGELOG 不会被覆盖。
 */
import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = dirname(fileURLToPath(import.meta.url))
const args = process.argv.slice(2)

function argValue(name) {
  const index = args.indexOf(name)
  return index >= 0 ? args[index + 1] : undefined
}

const target = resolve(argValue('--dir') ?? process.cwd())
const initialVersion = argValue('--initial-version') ?? '0.1.0'

function fail(message) {
  console.error(`✖ ${message}`)
  process.exit(1)
}

if (!/^\d+\.\d+\.\d+$/.test(initialVersion)) {
  fail(`--initial-version 需要形如 0.1.0，收到：${initialVersion}`)
}

const MANAGED = ['release.mjs', 'check-version.mjs', 'adopt.mjs']
const scriptsDir = join(target, 'scripts')
mkdirSync(scriptsDir, { recursive: true })

let copied = 0
for (const name of MANAGED) {
  const from = join(HERE, name)
  if (!existsSync(from)) continue
  copyFileSync(from, join(scriptsDir, name))
  copied += 1
}

const pkgPath = join(target, 'package.json')
const versionPath = join(target, 'VERSION')
const changelogPath = join(target, 'CHANGELOG.md')

let version = ''
let source = ''

if (existsSync(pkgPath)) {
  const pkg = JSON.parse(readFileSync(pkgPath, 'utf8'))
  let changed = false

  version = String(pkg.version ?? '')
  if (!/^\d+\.\d+\.\d+$/.test(version)) {
    version = initialVersion
    pkg.version = version
    changed = true
  }

  if (!pkg.scripts || typeof pkg.scripts !== 'object') {
    pkg.scripts = {}
    changed = true
  }
  if (!pkg.scripts.release) {
    pkg.scripts.release = 'node scripts/release.mjs'
    changed = true
  }
  if (!pkg.scripts['check:version']) {
    pkg.scripts['check:version'] = 'node scripts/check-version.mjs'
    changed = true
  }

  if (changed) writeFileSync(pkgPath, `${JSON.stringify(pkg, null, 2)}\n`)
  source = 'package.json'
} else {
  if (existsSync(versionPath)) version = readFileSync(versionPath, 'utf8').trim()
  if (!/^\d+\.\d+\.\d+$/.test(version)) {
    version = initialVersion
    writeFileSync(versionPath, `${version}\n`)
  }
  source = 'VERSION'
}

const now = new Date()
const pad = (value) => String(value).padStart(2, '0')
const date = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`

let createdChangelog = false
if (!existsSync(changelogPath)) {
  writeFileSync(
    changelogPath,
    [
      '# 更新日志',
      '',
      '本项目的改动记录在这里。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，',
      '版本号遵循语义化版本。',
      '',
      '## [Unreleased]',
      '',
      `## [${version}] - ${date}`,
      '',
      '### 新增',
      '',
      '- 初始版本（接入版本与变更记录机制）',
      '',
    ].join('\n'),
  )
  createdChangelog = true
}

console.log(`✔ 已接入 ${target}`)
console.log(`  版本源：${source}（当前 v${version}）`)
console.log(`  脚本：${copied} 个 → scripts/`)
console.log(`  CHANGELOG.md：${createdChangelog ? '已创建' : '已存在，保持不变'}`)
console.log('')
console.log('下一步：')
console.log('  1. 在 CHANGELOG.md 的 [Unreleased] 下写这次改了什么')
console.log('  2. node scripts/release.mjs patch   （新功能用 minor）')
console.log('  3. node scripts/check-version.mjs   （CI 里也加上这一步）')
