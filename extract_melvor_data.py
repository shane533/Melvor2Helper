#!/usr/bin/env python3
"""从 Melvor Idle 2 中提取静态游戏数据（MelvorBase.json）。

两种来源，自动探测：
  1) Godot 资源包 Melvor2.pck（macOS / 部分安装方式）
     pck 格式 (Godot 4.7 / format v4):
       magic "GDPC" | u32 version | u32 ver_major | u32 ver_minor | u32 ver_patch
       | u32 pack_flags | u64 file_base | u64 dir_offset | reserved...
       目录表在 dir_offset: u32 file_count, 然后每条:
       u32 path_len, path(含 \\0 与对齐), u64 offset, u64 size, md5[16], u32 flags
       文件数据实际位置 = file_base + offset
  2) 直接扫描 Melvor2.exe（Windows 的 Steam 版把 pck 以明文附加在 exe 尾部）

用法:
  python3 extract_melvor_data.py                 # 自动探测并提取
  python3 extract_melvor_data.py --list          # 只列出候选 .json
  python3 extract_melvor_data.py --src <路径>    # 手动指定 .pck / .exe
  python3 extract_melvor_data.py --out X.json    # 指定输出文件名
"""
import json
import os
import struct
import sys

CANDIDATES = [
    # macOS
    os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/"
                       "Melvor Idle 2/Melvor2.app/Contents/Resources/Melvor2.pck"),
    os.path.expanduser("~/Library/Application Support/Steam/steamapps/common/"
                       "Melvor Idle 2/Melvor2.app/Contents/Resources/Melvor2.exe"),
    # Windows
    r"D:\Steam\steamapps\common\Melvor Idle 2\Melvor2.pck",
    r"D:\Steam\steamapps\common\Melvor Idle 2\Melvor2.exe",
    r"C:\Program Files (x86)\Steam\steamapps\common\Melvor Idle 2\Melvor2.exe",
]

MARK = b'{\n  "Namespace": "MelvorBase"'


def read_pack_index(path):
    f = open(path, "rb")
    assert f.read(4) == b"GDPC", "不是 Godot pck"
    struct.unpack("<5I", f.read(20))
    file_base = struct.unpack("<Q", f.read(8))[0]
    dir_off = struct.unpack("<Q", f.read(8))[0]
    f.seek(dir_off)
    count = struct.unpack("<I", f.read(4))[0]
    entries = []
    for _ in range(count):
        plen = struct.unpack("<I", f.read(4))[0]
        p = f.read(plen).split(b"\x00", 1)[0].decode("utf-8", "replace")
        ofs, size = struct.unpack("<QQ", f.read(16))
        f.read(16)
        f.read(4)
        entries.append((p, ofs, size))
    return f, file_base, entries


def extract_from_pck(path, out):
    f, base, entries = read_pack_index(path)
    targets = [e for e in entries if e[0].startswith("Data/Packages/") and e[0].endswith(".json")]
    if not targets:
        raise SystemExit("pck 里没找到 Data/Packages/*.json")
    for p, ofs, size in targets:
        f.seek(base + ofs)
        data = f.read(size)
        name = out or p.split("/")[-1]
        open(name, "wb").write(data)
        print(f"extracted {name} ({size:,} bytes) from pck")
    return True


def extract_from_exe(path, out):
    """Windows：exe 尾部以明文附加了 pck，直接找 JSON 起点。"""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        off = 0
        found = -1
        while off < size:
            f.seek(off)
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                break
            i = chunk.find(MARK)
            if i >= 0:
                found = off + i
                break
            off += len(chunk) - len(MARK)
    if found < 0:
        raise SystemExit("exe 里没找到 MelvorBase.json 的起点")
    with open(path, "rb") as f:
        f.seek(found)
        head = f.read(24_000_000)
    text = head.decode("utf-8", "replace")
    obj, end = json.JSONDecoder().raw_decode(text)
    raw = text[:end].encode("utf-8")
    name = out or "MelvorBase.json"
    open(name, "wb").write(raw)
    print(f"extracted {name} ({len(raw):,} bytes) from exe @ {found:,}")
    print(f"  Objects 类型 {len(obj['Objects'])}，Item {len(obj['Objects']['Item'])}，"
          f"ArtisanRecipe {len(obj['Objects']['ArtisanRecipe'])}")
    return True


def main(argv):
    src = None
    out = None
    if "--src" in argv:
        src = argv[argv.index("--src") + 1]
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]

    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return

    cands = [src] if src else [c for c in CANDIDATES if os.path.exists(c)]
    if not cands:
        raise SystemExit("没找到 Melvor2.pck / Melvor2.exe，请用 --src 指定")

    if "--list" in argv:
        for c in cands:
            if c.lower().endswith(".pck"):
                _, base, entries = read_pack_index(c)
                for p, ofs, size in entries:
                    if p.endswith(".json"):
                        print(f"{size:>10,}  {p}   ({c})")
            else:
                size = os.path.getsize(c)
                print(f"{size:>10,}  {c}  (exe，内嵌全部 Data/Packages/*.json)")
        return

    for c in cands:
        if c.lower().endswith(".pck"):
            extract_from_pck(c, out)
            return
        if c.lower().endswith(".exe"):
            extract_from_exe(c, out)
            return
    raise SystemExit("无法识别的文件类型")


if __name__ == "__main__":
    main(sys.argv[1:])
