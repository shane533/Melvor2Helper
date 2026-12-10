#!/usr/bin/env python3
"""解码 Melvor Idle 2 游戏内导出的存档（base64 / RTF）。

用法:
  python3 -I decode_save.py save.rtf [--json out.json]
  python3 -I decode_save.py save.rtf --bank
  python3 -I decode_save.py save.rtf --item Slime --item Bone

流程:
  1. 从 RTF/文本中提取 base64 并解码成原始字节
  2. 调用 save_decode/ (.NET) 做 Brotli 解压（Python 的 brotli 解不了这个流）
  3. 解析存档头（角色/总等级/GP/Slayer 币）与全部技能等级
  4. --bank / --item 解析银行库存
"""
import base64, json, math, os, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_FALLBACK = ['Attack','Strength','Defence','Hitpoints','Ranged','Magic',
    'Woodcutting','Firemaking','Fishing','Cooking','Mining','Smithing','Fletching',
    'Crafting','Runecrafting','Thieving','Hunting','Beastcrafting','Farming','Ranching',
    'Herblore','Agility','Astrology','Slayer','Prayer']


def extract_b64(path):
    text = None
    if path.lower().endswith('.rtf'):
        try:
            text = subprocess.run(['textutil', '-convert', 'txt', '-stdout', path],
                                  capture_output=True, text=True, check=True).stdout
        except Exception:
            text = open(path, 'r', errors='ignore').read()
    else:
        text = open(path, 'r', errors='ignore').read()
    # 去掉 RTF 控制字，保留最长的 base64 连续段
    text = re.sub(r'\\[a-zA-Z]+-?\d* ?', '', text)
    text = text.replace('{', '').replace('}', '')
    runs = re.findall(r'[A-Za-z0-9+/=]{200,}', text)
    if not runs:
        raise SystemExit('未找到 base64 字符串')
    s = max(runs, key=len)
    return base64.b64decode(s)


def decompress(raw):
    with tempfile.TemporaryDirectory() as td:
        inp = os.path.join(td, 'in.bin'); out = os.path.join(td, 'out.bin')
        open(inp, 'wb').write(raw)
        proj = os.path.join(HERE, 'save_decode')
        r = subprocess.run(['dotnet', 'run', '--project', proj, '--', inp, out],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out):
            raise SystemExit('Brotli 解压失败:\n' + r.stdout + r.stderr)
        return open(out, 'rb').read()


class R:
    def __init__(self, b): self.b, self.p = b, 0
    def i32(self):
        v = struct.unpack_from('<i', self.b, self.p)[0]; self.p += 4; return v
    def i64(self):
        v = struct.unpack_from('<q', self.b, self.p)[0]; self.p += 8; return v
    def string(self):
        n = 0; sh = 0
        while True:
            x = self.b[self.p]; self.p += 1; n |= (x & 0x7f) << sh
            if not x & 0x80: break
            sh += 7
        v = self.b[self.p:self.p+n].decode('utf-8', 'replace'); self.p += n
        return v


def parse_header(b):
    r = R(b)
    ver = r.i32()
    uuid = b[r.p:r.p+16].hex(); r.p += 16
    name = r.string(); mode = r.string(); r.i64()
    active = [r.string() for _ in range(4)]
    total = r.i32(); gp = r.i64(); slayer_coins = r.i64()
    return dict(version=ver, uuid=uuid, name=name, mode=mode, active=active,
                total_level=total, gp=gp, slayer_coins=slayer_coins)


def xp_curve(n=130):
    base = 2 ** (1/7); cache = [0.0]; s = 0.0
    for i in range(1, n):
        s += math.floor(i + 300 * base ** i)
        cache.append(math.floor(0.25 * s))
    return cache


def parse_skills(b):
    try:
        names = list(json.load(open(os.path.join(HERE, 'MelvorBase.json'),
                                    encoding='utf-8'))['EntityConfig'].keys())
        names = [x.split(':')[-1] for x in names]
    except Exception:
        names = SKILL_FALLBACK
    cache = xp_curve()
    def level(xp):
        for L in range(len(cache), 0, -1):
            if xp >= cache[L-1]: return L
        return 1
    out = {}
    for sk in names:
        name = ('MelvorBase:' + sk).encode()
        for m in re.finditer(re.escape(name), b):
            j = m.start() + len(name)
            k = b.find(b'Experience', j)
            if 0 <= k < j + 40:
                ln = struct.unpack_from('<i', b, k + 10)[0]
                if ln == 8:
                    xp = struct.unpack_from('<d', b, k + 14)[0]
                    if 0 <= xp < 1e9:
                        out[sk] = (xp, level(xp)); break
    return out


def load_item_names():
    try:
        items = json.load(open(os.path.join(HERE, 'MelvorBase.json'),
                               encoding='utf-8'))['Objects']['Item']
        return {('MelvorBase:' + it['Id']).encode() for it in items}
    except Exception:
        return set()


def parse_bank(b):
    """解析银行所有标签页的物品数量。

    存档里每一格的格式是:
        [数量 int32][是否占位 bool][是否锁定 bool][物品 ID 字符串]
    数量在物品名之前。用相邻条目校验，过滤其它统计字典里的误匹配。
    """
    names = load_item_names()
    start = b.find(b'MelvorBase:Bank')
    if not names or start < 0:
        return {}

    def read_str(p):
        n = 0; sh = 0
        while True:
            if p >= len(b): return None, p
            x = b[p]; p += 1; n |= (x & 0x7f) << sh
            if not x & 0x80: break
            sh += 7
            if sh > 28: return None, p
        return b[p:p + n], p + n

    def entry(p):
        if p + 8 >= len(b) or b[p + 4] not in (0, 1) or b[p + 5] not in (0, 1):
            return None
        s, end = read_str(p + 6)
        if not s or s not in names:
            return None
        qty = struct.unpack_from('<i', b, p)[0]
        if qty < 0 or qty > 10**9:
            return None
        return s, qty, end

    found = []
    for p in range(start, min(len(b), start + 100000)):
        e = entry(p)
        if e:
            found.append((e[0], e[1], p, e[2]))
    starts = {p for _, _, p, _ in found}
    ends = {end for _, _, _, end in found}
    bank = {}
    for name, qty, p, end in found:
        if p in ends or end in starts:
            key = name.decode().split(':')[-1]
            bank[key] = bank.get(key, 0) + qty
    return bank


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path = sys.argv[1]
    raw = extract_b64(path)
    b = decompress(raw)
    hdr = parse_header(b)
    skills = parse_skills(b)
    print(f"角色 {hdr['name']} | 模式 {hdr['mode']} | 总等级 {hdr['total_level']} "
          f"| GP {hdr['gp']:,} | Slayer 币 {hdr['slayer_coins']:,}")
    print(f"当前动作: {hdr['active'][0]} / {hdr['active'][2]}")
    print("\n技能等级:")
    for sk, (xp, lv) in sorted(skills.items(), key=lambda x: -x[1][1]):
        print(f"  {sk:16} Lv{lv:>3}  XP {xp:,.0f}")
    if '--bank' in sys.argv:
        bank = parse_bank(b)
        print("\n银行库存:")
        for name, qty in sorted(bank.items(), key=lambda x: (-x[1], x[0])):
            print(f"  {name:28} {qty:,}")
    wanted = []
    for i, a in enumerate(sys.argv):
        if a == '--item':
            j = i + 1
            while j < len(sys.argv) and not sys.argv[j].startswith('--'):
                wanted.extend(x for x in sys.argv[j].split(',') if x)
                j += 1
    if wanted:
        bank = parse_bank(b)
        print("\n指定物品库存:")
        for name in wanted:
            print(f"  {name:28} {bank.get(name, 0):,}")
    if '--json' in sys.argv:
        out = sys.argv[sys.argv.index('--json') + 1]
        json.dump(dict(header=hdr, skills={k: dict(xp=v[0], level=v[1]) for k, v in skills.items()}),
                  open(out, 'w'), ensure_ascii=False, indent=2)
        print(f"\n已写入 {out}")


if __name__ == '__main__':
    main()
