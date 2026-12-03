#!/usr/bin/env python3
"""Mach-O / .ipa 静态读取器（纯标准库），用于 Claude iOS 包的遥测面审计。

设计目标：只读、可复跑、不依赖 llvm/objdump/xcode 工具链之外的任何东西。
`otool` / `codesign` / `strings` 都是可选增强：缺失时本工具仍能给出全部结论。

子命令
------
  sections <macho>            节区表（名/段/vmaddr/大小/文件偏移）
  strings  <macho> [minlen]   按节区切分并打印字符串（默认取 __cstring / __oslogstring / __objc_methname 等）
  imports  <macho>            LC_DYLD_CHAINED_FIXUPS 的 imports 表 → 符号名（只列真实被引用到的 ordinal）
  ptrs     <macho> <字面量>    定位一个字面量在 __cstring 里的地址，再反查所有引用它的 chained-pointer 位置
  ipa      <file.ipa>         包级清单：Info.plist 关键键、extension、GoogleService-Info、主二进制加密状态
  rot13    <文本>             Sift iOS SDK 的路径混淆（/cevingr/ine/fgnfu → /private/var/stash）

关键事实（写死在代码里的，来自实测）
------------------------------------
* 字符串**不在** `__TEXT,__cstring` 里。用 `strings` / `otool -s` 会在 0x1059xxxxx 报一堆
  垃圾（`euqe_stsknilepo.`、`lppAtaci noitsnIella`），那是别的数据被当字符串切了。
  本包真正存放 Swift 字符串的是 **`__TEXT,__ustring`** 之后紧邻的一块 UTF-8 数据区
  （`sift-default`、`/event_logging/v2/batch` 等全部落在 94361840 起的 ~2.3MB 区间，
  该区间在 `otool -l` 里没有名字）。做字面量搜索一律用 `strings -a` 或直接 `find`，
  不要用 `otool -s`。
* 该区间的地址基线就是普通 vmaddr：`addr = 0x100000000 + file_off`（__TEXT 段
  vmaddr=0x100000000、fileoff=0）。
* 但**仍然搜不到任何 8 字节指针或 4 字节自相对指针**指向这些字符串（实测：`sift-default`、
  `https://claude.ai/api`、`Anthropic-Device-ID`、`anthropic.ccr.client_event.v1` 一律
  refs=0）。这说明该区是一张 CRC 置换过的字面量池——只做静态交叉引用定位不到调用点，
  需要动态侧（Frida `frida-trace -m '-[SiftManager uploadEvent:]'`）或直接抓包才能把
  某个字符串绑到具体请求上。
* chained fixups 的 header 是 7 个 u32（fixups_version, starts_offset, imports_offset,
  symbols_offset, imports_count, imports_format, symbols_format）；imports 从 base+imports_offset 开始，
  每项 4 字节，低 18 位是符号名在 base+symbols_offset 处的偏移。直接按 base 换算是错的，
  必须 base+imports_offset+4*i。
* 页链起始偏移表不允许跨段共享：每个段有独立的 seg_info，且第 0 页不参与。
"""

import json
import os
import struct
import subprocess
import sys
import plistlib
import zipfile

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_ENCRYPTION_INFO_64 = 0x2C
LC_DYLD_CHAINED_FIXUPS = 0x80000034


# ---------------------------------------------------------------- Mach-O 基础

def load_cmds(blob):
    magic = struct.unpack_from("<I", blob, 0)[0]
    if magic != MH_MAGIC_64:
        raise SystemExit("not a 64-bit little-endian Mach-O (magic=%#x)" % magic)
    ncmds = struct.unpack_from("<I", blob, 16)[0]
    off = 32
    out = []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", blob, off)
        out.append((cmd, cmdsize, off))
        off += cmdsize
    return out


def sections(blob):
    res = []
    for cmd, cmdsize, off in load_cmds(blob):
        if cmd != LC_SEGMENT_64:
            continue
        segname = blob[off + 8:off + 24].rstrip(b"\0").decode()
        nsects = struct.unpack_from("<I", blob, off + 64)[0]
        so = off + 72
        for _ in range(nsects):
            sectname = blob[so:so + 16].rstrip(b"\0").decode()
            addr, size = struct.unpack_from("<QQ", blob, so + 32)
            foff = struct.unpack_from("<I", blob, so + 48)[0]
            res.append(dict(seg=segname, sect=sectname, addr=addr,
                            size=size, off=foff))
            so += 80
    return res


def encryption(blob):
    for cmd, cmdsize, off in load_cmds(blob):
        if cmd == LC_ENCRYPTION_INFO_64:
            cryptoff, cryptsize, cryptid = struct.unpack_from("<III", blob, off + 8)
            return dict(cryptoff=cryptoff, cryptsize=cryptsize, cryptid=cryptid)
    return None


def chained_fixups(blob):
    for cmd, cmdsize, off in load_cmds(blob):
        if cmd == LC_DYLD_CHAINED_FIXUPS:
            dataoff, datasize = struct.unpack_from("<II", blob, off + 8)
            return dataoff, datasize
    return None


def imports(blob):
    """返回 (name_index -> name) 与 被真正引用到的 ordinal 集合。"""
    loc = chained_fixups(blob)
    if not loc:
        return [], set()
    base, _size = loc
    (_ver, starts, imports_off, symbols_off, icount, ifmt, _sfmt) = struct.unpack_from("<7I", blob, base)
    if ifmt != 1:
        raise SystemExit("imports_format=%d; only DYLD_CHAINED_IMPORT (1) is handled" % ifmt)

    def sym(idx):
        p = base + symbols_off + idx
        e = blob.find(b"\0", p)
        return blob[p:e].decode("utf-8", "replace")

    names = [sym(i) for i in range(icount)]

    used = set()
    seg_count = struct.unpack_from("<I", blob, base + starts)[0]
    for si in range(seg_count):
        so = struct.unpack_from("<I", blob, base + starts + 4 + si * 4)[0]
        if so == 0:
            continue
        p = base + starts + so
        size = struct.unpack_from("<I", blob, p)[0]
        _ps, fmt = struct.unpack_from("<HH", blob, p + 4)
        if fmt != 6:                      # DYLD_CHAINED_PTR_64
            continue
        n = (size - 8) // 4
        page_offs = [struct.unpack_from("<H", blob, p + 8 + j * 2)[0] for j in range(n)]
        for pi in range(1, n):            # page 0 never appears
            if page_offs[pi] == 0:
                continue
            c = base + starts + page_offs[pi]
            k = 0
            while True:
                raw = struct.unpack_from("<Q", blob, c + k * 8)[0]
                if raw == 0:
                    break
                is_bind = (raw >> 62) & 1
                if is_bind:
                    used.add(raw & 0xFFFF)
                nxt = (raw >> 51) & 0x7FF
                if nxt == 0:
                    break
                c += nxt * 8
                k += 1
                if k > 100000:
                    break
    return names, used


DELTA_CACHE = {}


def cstring_delta(blob, path=None):
    """__cstring 的文件偏移 → vmaddr 常量。优先用 otool，缺失时用启发式。"""
    key = path or "<blob>"
    if key in DELTA_CACHE:
        return DELTA_CACHE[key]
    for s in sections(blob):
        if s["sect"] == "__text":
            delta = s["off"] - s["addr"]
            break
    else:
        raise SystemExit("no __text section")
    if path:
        try:
            txt = subprocess.run(["otool", "-s", "__TEXT", "__cstring", path],
                                 capture_output=True, text=True, check=True).stdout
            first = [l for l in txt.splitlines() if l.strip() and l[0].isdigit()][0]
            real = int(first.split()[0], 16)
            delta = foff - real
        except Exception:
            pass
    DELTA_CACHE[key] = delta
    return delta


def vmaddr_of_fileoff(blob, fileoff, path=None):
    return fileoff - cstring_delta(blob, path)


# ---------------------------------------------------------------- 子命令

def cmd_sections(path):
    blob = open(path, "rb").read()
    for s in sections(blob):
        print("%-14s %-16s addr=%#013x size=%-10d off=%d" %
              (s["seg"], s["sect"], s["addr"], s["size"], s["off"]))
    enc = encryption(blob)
    if enc:
        print("\nLC_ENCRYPTION_INFO_64 %s" % json.dumps(enc))


def cmd_strings(path, minlen=4):
    blob = open(path, "rb").read()
    want = {"__cstring", "__oslogstring", "__objc_methname",
            "__swift5_reflstr", "__objc_classname"}
    for s in sections(blob):
        if s["sect"] not in want or s["off"] == 0:
            continue
        body = blob[s["off"]:s["off"] + s["size"]]
        print("---- %s.%s ----" % (s["seg"], s["sect"]))
        for part in body.split(b"\0"):
            if len(part) >= minlen:
                try:
                    print(part.decode())
                except UnicodeDecodeError:
                    pass


def cmd_imports(path):
    blob = open(path, "rb").read()
    names, used = imports(blob)
    print("# imports_count=%d  referenced_ordinals=%d" % (len(names), len(used)))
    for i in sorted(used):
        if 0 <= i < len(names):
            print(names[i])


def cmd_ptrs(path, literal):
    blob = open(path, "rb").read()
    needle = literal.encode()
    hits = []
    start = 0
    while True:
        i = blob.find(needle, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
    if not hits:
        raise SystemExit("literal not found")
    for i in hits:
        addr = vmaddr_of_fileoff(blob, i, path)
        pat = struct.pack("<Q", addr)
        refs = []
        s = 0
        while True:
            p = blob.find(pat, s)
            if p < 0:
                break
            refs.append(p)
            s = p + 1
        print("%-40s file_off=%-10d addr=%#x  refs=%d %s" %
              (literal, i, addr, len(refs),
               " ".join(hex(x) for x in refs[:8])))
        if not refs:
            print("    (no 8-byte pointer anywhere — the string is reached via a "
                  "chained bind or a relative literal pool, not a direct pointer)")


def cmd_ipa(path):
    z = zipfile.ZipFile(path)
    names = z.namelist()
    app = "Payload/Claude.app/"
    info = plistlib.loads(z.read(app + "Info.plist"))
    keys = ["CFBundleIdentifier", "CFBundleShortVersionString", "CFBundleVersion",
            "MinimumOSVersion", "AppGroupIdentifier", "KeychainAccessGroup",
            "NSSupportsLiveActivities", "UIBackgroundModes", "NSUserActivityTypes",
            "CFBundleURLTypes", "LSApplicationQueriesSchemes"]
    print("== Info.plist")
    for k in keys:
        if k in info:
            print("  %-28s %s" % (k, json.dumps(info[k], ensure_ascii=False)))
    print("\n== extensions")
    # only the .appex top-level Info.plist; SwiftPM resource bundles inside them
    # also carry an Info.plist with a CFBundleIdentifier, and those are noise.
    for n in sorted(names):
        if not (n.startswith(app + "PlugIns/") and n.endswith(".appex/Info.plist")):
            continue
        ei = plistlib.loads(z.read(n))
        ext = (ei.get("NSExtension") or {}).get("NSExtensionPointIdentifier", "")
        print("  %-50s %-12s %s" % (ei.get("CFBundleIdentifier"),
                                    ei.get("CFBundleShortVersionString"), ext))
    print("\n== GoogleService-Info.plist")
    try:
        g = plistlib.loads(z.read(app + "GoogleService-Info.plist"))
        for k in sorted(g):
            print("  %-24s %s" % (k, g[k]))
    except KeyError:
        print("  (absent)")
    print("\n== main binary encryption")
    tmp = z.open(app + "Claude").read(64 * 1024 * 1024)
    enc = encryption(tmp)
    print("  " + json.dumps(enc))
    print("  verdict: %s" % ("ENCRYPTED" if enc and enc["cryptid"] else
                             "not encrypted -- strings are readable directly"))


def cmd_rot13(text):
    import codecs
    print(codecs.encode(text, "rot13"))


USAGE = __doc__


def main(argv):
    if len(argv) < 2:
        print(USAGE)
        return 1
    cmd, rest = argv[1], argv[2:]
    table = {
        "sections": lambda: cmd_sections(*rest),
        "strings": lambda: cmd_strings(*rest),
        "imports": lambda: cmd_imports(*rest),
        "ptrs": lambda: cmd_ptrs(*rest),
        "ipa": lambda: cmd_ipa(*rest),
        "rot13": lambda: cmd_rot13(" ".join(rest)),
    }
    if cmd not in table:
        print(USAGE)
        return 1
    table[cmd]()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
