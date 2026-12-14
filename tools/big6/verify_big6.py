#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_big6.py —— 离线判读一份 appFw.so 的 BIG6 状态（只读，不写）。

用法:
    python verify_big6.py <appFw.so>

判据（全部来自对官方 6.02 包的逐字节核对）:
    * 记录基址 0x3F92E68 处 u32 == 0x0000058A（记录 1418 = HOME）
    * 基址 + 0x11C 处 u32 == 0x0000058B（步长 0x11C = 4 + 20*14）
    * 窗口 0x3F92F7C..0x3F92F83 只能是 ZERO8（未开）或 NEW8（已开）
        NEW8 = 01 01 00 00 00 01 00 00   -> 覆盖 0x3F92F7C / 0x3F92F7D / 0x3F92F81

退出码:
    0 = 结构正常（无论是否已开）
    2 = 结构异常（不是我们认识的这份 appFw.so）
    3 = 文件不存在 / 大小不对
"""
import hashlib
import os
import sys

ITEM_BASE = 0x3F92E68
STRIDE = 0x11C
WIN_OFF = 0x3F92F7C
WIN_LEN = 8

ITEM_ID = b"\x8a\x05\x00\x00"
NEXT_ID = b"\x8b\x05\x00\x00"
ZERO8 = bytes(8)
NEW8 = bytes([1, 1, 0, 0, 0, 1, 0, 0])

KNOWN = {
    "e7565081344ea1dfe4928bbda8d13f26114363b99c68e54a54fa3a50ca87dca2": "官方未改动（6.02 系，98,212,632 B）",
    "3724002757891a8186e0eafdf3dc5d98af64c617090f39c60680377d27c1edea": "官方 + BIG6（三字节 01）",
    "7c7a85ba94e6a59ffd7f72c09dcab0bff8b1625a525e21040e78cb0dabb5e6cc": "xcsilent 6.03 视频扩展包内的 appFw.so",
    "400462a62c65bb85d18a02230a801acf4d786748dae6e4e607eeef7a2300b5d8": "xcsilent apply.py 对 6.02 重打包后的输出（841 处补丁）",
    "1e1b9202eaa69198f20df03dbfdab2f103b206cc4ebcd2e7bd817e6a710018a2": "xcsilent 补丁源版（官方 6.02 另一构建）",
}


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip())
        return 2
    path = argv[1]
    if not os.path.isfile(path):
        print("找不到文件: %s" % path)
        return 3

    size = os.path.getsize(path)
    with open(path, "rb") as fp:
        blob = fp.read()

    sha = hashlib.sha256(blob).hexdigest()
    print("file      : %s" % path)
    print("size      : %d" % size)
    print("sha256    : %s" % sha)
    note = KNOWN.get(sha)
    print("known     : %s" % (note if note else "不在已知清单里（可能是别的构建或已二次修改）"))

    ok = True
    if size != 98212632:
        print("WARN      : 大小不是 98212632，仍尝试按坐标读取")

    def u32(off):
        return int.from_bytes(blob[off:off + 4], "little") if off + 4 <= len(blob) else None

    got_id = blob[ITEM_BASE:ITEM_BASE + 4]
    got_next = blob[ITEM_BASE + STRIDE:ITEM_BASE + STRIDE + 4]
    print("item      : id=%s next=%s stride=0x%x" % (got_id.hex(), got_next.hex(), STRIDE))
    if got_id != ITEM_ID or got_next != NEXT_ID:
        ok = False
        print("           结构锚点不匹配：这份 appFw.so 不是我们核对过的那一代，停止判读")
        return 2 if not ok else 0

    win = blob[WIN_OFF:WIN_OFF + WIN_LEN]
    row = blob[WIN_OFF - 6:WIN_OFF - 6 + 14]   # 第 19 行 14 列全景（列 0 起）
    print("window    : %s (0x%X..0x%X)" % (win.hex(" "), WIN_OFF, WIN_OFF + WIN_LEN - 1))
    print("row19     : %s" % row.hex(" "))

    if win == NEW8:
        state = "PATCHED (BIG6 已开)"
    elif win == ZERO8:
        state = "STOCK (BIG6 未开)"
    else:
        state = "OTHER (窗口里既不是全 0 也不是标准值；可能被别的补丁改过或版本不同)"
        ok = False
    print("state     : %s" % state)

    triple = [WIN_OFF, WIN_OFF + 1, WIN_OFF + 5]
    print("byte      : " + "  ".join("0x%X=%02x" % (o, blob[o]) for o in triple))

    if note and "BIG6" in note:
        print("check     : 哈希与" + note + "一致，结论可信")
    elif note:
        print("check     : 哈希是「%s」，它不含 BIG6；若上面显示 PATCHED，说明是二次改动过" % note)
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
