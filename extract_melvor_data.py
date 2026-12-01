#!/usr/bin/env python3
"""从 Melvor Idle 2 的 Godot 资源包 (Melvor2.pck) 中提取游戏静态数据。

用法:
  python3 extract_melvor_data.py            # 提取 Data/Packages/*.json 到当前目录
  python3 extract_melvor_data.py --list     # 只列出 pck 内所有 .json 路径

pck 格式 (Godot 4.7 / format v4):
  magic "GDPC" | u32 version | u32 ver_major | u32 ver_minor | u32 ver_patch
  | u32 pack_flags | u64 file_base | u64 dir_offset | reserved...
  目录表在 dir_offset: u32 file_count, 然后每条:
  u32 path_len, path(含 \0 与对齐), u64 offset, u64 size, md5[16], u32 flags
  文件数据实际位置 = file_base + offset
"""
import struct, os, sys

PCK = ("/Users/wangyisheng/Library/Application Support/Steam/steamapps/common/"
       "Melvor Idle 2/Melvor2.app/Contents/Resources/Melvor2.pck")


def read_index(pck):
    f = open(pck, 'rb')
    f.seek(0)
    assert f.read(4) == b'GDPC', "不是 Godot pck 文件"
    struct.unpack('<5I', f.read(20))          # version, major, minor, patch, flags
    file_base = struct.unpack('<Q', f.read(8))[0]
    dir_off = struct.unpack('<Q', f.read(8))[0]
    f.seek(dir_off)
    count = struct.unpack('<I', f.read(4))[0]
    entries = []
    for _ in range(count):
        plen = struct.unpack('<I', f.read(4))[0]
        path = f.read(plen).split(b'\x00', 1)[0].decode('utf-8', 'replace')
        ofs, size = struct.unpack('<QQ', f.read(16))
        f.read(16)                            # md5
        f.read(4)                             # flags
        entries.append((path, ofs, size))
    return f, file_base, entries


def main():
    f, file_base, entries = read_index(PCK)
    targets = [e for e in entries
               if e[0].startswith('Data/Packages/') and e[0].endswith('.json')]
    if '--list' in sys.argv:
        for path, ofs, size in entries:
            if path.endswith('.json'):
                print(f"{size:>10}  {path}")
        return
    for path, ofs, size in targets:
        f.seek(file_base + ofs)
        data = f.read(size)
        name = path.split('/')[-1]
        open(name, 'wb').write(data)
        print(f"extracted {name} ({size} bytes)")


if __name__ == '__main__':
    main()
