<#
.SYNOPSIS
  Windows 下把 Melvor Idle 2 存档解压成 save_decoded.bin（不依赖 dotnet）。

.DESCRIPTION
  支持两种输入：
    1) 游戏自动保存的 .sav 文件
       %APPDATA%\Games By Malcs\Melvor Idle 2\steam\<SteamID>\saves\save_*.sav
       —— 本身就是 Brotli 流，直接解压。
    2) 游戏内 Save Export 导出的 base64 字符串（.txt 或 .rtf）
       —— 先 base64 解码，再 Brotli 解压。

.EXAMPLE
  .\decode_save_win.ps1
  .\decode_save_win.ps1 -Path "C:\...\save_231a1938-....sav"
  .\decode_save_win.ps1 -Path .\save.rtf -Out save_decoded.bin
#>
param(
    [string]$Path = "",
    [string]$Out = "save_decoded.bin"
)

$ErrorActionPreference = "Stop"

if (-not $Path) {
    $dir = Join-Path $env:APPDATA "Games By Malcs\Melvor Idle 2\steam"
    $sav = Get-ChildItem -Path $dir -Recurse -Filter "save_*.sav" -ErrorAction SilentlyContinue |
           Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $sav) { throw "没找到 .sav，请用 -Path 指定存档或导出文件" }
    $Path = $sav.FullName
    Write-Host "使用最新存档: $Path (最后写入 $($sav.LastWriteTime))"
}

if (-not (Test-Path $Path)) { throw "文件不存在: $Path" }

$raw = $null
if ($Path -like "*.sav") {
    $raw = [System.IO.File]::ReadAllBytes((Resolve-Path $Path))
}
else {
    $text = Get-Content -Raw -Path $Path
    # 去掉 RTF 控制字与括号，取最长的一段 base64
    $text = [regex]::Replace($text, '\\[a-zA-Z]+-?\d* ?', '')
    $text = $text.Replace('{', '').Replace('}', '')
    $m = [regex]::Matches($text, '[A-Za-z0-9+/=]{200,}') | Sort-Object Length -Descending | Select-Object -First 1
    if (-not $m) { throw "文件里没找到 base64 存档字符串" }
    $raw = [System.Convert]::FromBase64String($m.Value)
}

$ms = New-Object System.IO.MemoryStream(,$raw)
$br = New-Object System.IO.Compression.BrotliStream($ms, [System.IO.Compression.CompressionMode]::Decompress)
$outMs = New-Object System.IO.MemoryStream
$br.CopyTo($outMs)

$dest = Join-Path (Get-Location) $Out
[System.IO.File]::WriteAllBytes($dest, $outMs.ToArray())
Write-Host "已输出: $dest ($($outMs.Length) 字节)"
Write-Host "下一步: python -I crafting_plan.py --bin $Out"
