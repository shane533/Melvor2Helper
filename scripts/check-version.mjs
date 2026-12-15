#!/usr/bin/env node
/**
 * 校验版本号与 CHANGELOG 是否一致：提交前、CI 里都跑这一步。
 * 版本源：有 package.json 就用它的 version，否则用仓库根的 VERSION 文件。
 */
import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const ROOT = process.cwd()
const pkgPath = join(ROOT, 'package.json')
const versionPath = join(ROOT, 'VERSION')
const changelogPath = join(ROOT, 'CHANGELOG.md')

const problems = []
let version = ''

if (existsSync(pkgPath)) {
  version = String(JSON.parse(readFileSync(pkgPath, 'utf8')).version ?? '')
} else if (existsSync(versionPath)) {
  version = readFileSync(versionPath, 'utf8').trim()
} else {
  problems.push('既没有 package.json 也没有 VERSION 文件')
}

if (!existsSync(changelogPath)) {
  problems.push('找不到 CHANGELOG.md')
}

if (version && !/^\d+\.\d+\.\d+$/.test(version)) {
  problems.push(`版本号格式不对：${version}`)
}

if (existsSync(changelogPath)) {
  const changelog = readFileSync(changelogPath, 'utf8')

  if (!/^## \[Unreleased\]/m.test(changelog)) {
    problems.push('CHANGELOG.md 缺少 "## [Unreleased]" 段')
  }

  const released = [...changelog.matchAll(/^## \[(\d+\.\d+\.\d+)\] - (\d{4}-\d{2}-\d{2})/gm)].map((match) => match[1])

  if (released.length === 0) {
    problems.push('CHANGELOG.md 里没有任何正式版本记录')
  } else if (version && released[0] !== version) {
    problems.push(`最新一条记录是 ${released[0]}，但当前版本号是 ${version}`)
  }

  const section = changelog.split(/^## \[/m).find((part) => part.startsWith('Unreleased]'))
  const unreleasedBody = section ? section.split('\n').slice(1).join('\n').trim() : ''
  if (unreleasedBody) {
    console.warn('! [Unreleased] 里还有未发布的内容，确认是否该发布新版本')
  }
}

if (problems.length > 0) {
  console.error('✖ 版本与变更记录不一致：')
  for (const problem of problems) console.error(`  - ${problem}`)
  console.error('\n先补 CHANGELOG，再运行 node scripts/release.mjs patch|minor。')
  process.exit(1)
}

console.log(`✔ 版本 v${version} 与 CHANGELOG 一致`)
