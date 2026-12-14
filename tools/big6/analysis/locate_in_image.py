#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""locate_in_image.py —— 在 nflasha15 的 ext2 镜像里定位 /lib/appFw.so 与 BIG6 三字节。

适用对象：从 BODYDATA.DAT 解帧、解 tar 得到的 `0700_part_image/dev/nflasha15`
（ILCE-7M4 的 /usr 分区，378,580,992 B，ext2，块大小 1024，无 extent）。

用法:
    python locate_in_image.py --image nflasha15.img
    python locate_in_image.py --image nflasha15.img --patch-out nflasha15_big6.img

输出（示例）:
    ext2      : bs=1024 inodes=92736 inode_size=128
    file      : /lib/appFw.so inode=34478 size=98212632 blocks=95911
    sha256    : e7565081...dca2  (官方未改动)
    0x3F92F7C -> img 0x1193977C  cur=00
    0x3F92F7D -> img 0x1193977D  cur=00
    0x3F92F81 -> img 0x11939781  cur=00
    state     : STOCK (BIG6 未开)

--patch-out 会写出一份打过三字节的镜像副本（原文件不动），并打印打完后的 appFw.so sha256
（应为 3724002…1edea），方便直接交给 build_big6_pkg.py 继续封装。
"""
import argparse
import hashlib
import os
import struct
import sys

ITEM_FILE_OFFS = (0x3F92F7C, 0x3F92F7D, 0x3F92F81)
REC_BASE = 0x3F92E68
SHA_STOCK = "e7565081344ea1dfe4928bbda8d13f26114363b99c68e54a54fa3a50ca87dca2"
SHA_PATCHED = "3724002757891a8186e0eafdf3dc5d98af64c617090f39c60680377d27c1edea"


class Ext2:
    def __init__(self, fp):
        self.f = fp
        sb = self.rd(1024, 1024)
        if struct.unpack("<H", sb[0x38:0x3A])[0] != 0xEF53:
            raise SystemExit("不是 ext2/ext4 镜像（超级块魔数不对）")
        self.inodes_count = struct.unpack("<I", sb[0x00:0x04])[0]
        self.first_data_block = struct.unpack("<I", sb[0x14:0x18])[0]
        self.block_size = 1024 << struct.unpack("<I", sb[0x18:0x1C])[0]
        self.inodes_per_group = struct.unpack("<I", sb[0x28:0x2C])[0]
        self.inode_size = struct.unpack("<H", sb[0x58:0x5A])[0]
        self.ptr = self.block_size // 4
        if struct.unpack("<I", sb[0x5C:0x60])[0] & 0x40 and self.inode_size == 128:
            raise SystemExit("镜像带 extents（EXT4 特性），本脚本只覆盖 A7 IV 的 ext2 布局")
        print("ext2      : bs=%d inodes=%d inode_size=%d first_data=%d"
              % (self.block_size, self.inodes_count, self.inode_size, self.first_data_block))

    # ---------------------------------------------------------------- low level
    def rd(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def inode(self, num):
        g = (num - 1) // self.inodes_per_group
        idx = (num - 1) % self.inodes_per_group
        gd_off = (self.first_data_block + 1) * self.block_size + g * 32
        itab = struct.unpack("<I", self.rd(gd_off + 8, 4))[0]
        return self.rd(itab * self.block_size + idx * self.inode_size, self.inode_size)

    def size_of(self, ino):
        lo = struct.unpack("<I", ino[4:8])[0]
        hi = struct.unpack("<I", ino[0x6C:0x70])[0] if self.inode_size >= 0x70 else 0
        return lo | (hi << 32)

    def blocks(self, ino, nblocks):
        """逻辑块 -> 物理块（直接 12 项 + 一级/二级/三级间接）。"""
        out = []
        p = struct.unpack("<15I", ino[0x28:0x28 + 60])

        def add(nums):
            for b in nums:
                if len(out) >= nblocks:
                    return
                out.append(b)

        add(p[:12])
        if len(out) < nblocks and p[12]:
            add(struct.unpack("<%dI" % self.ptr, self.rd(p[12] * self.block_size, self.block_size)))
        if len(out) < nblocks and p[13]:
            for b in struct.unpack("<%dI" % self.ptr, self.rd(p[13] * self.block_size, self.block_size)):
                if len(out) >= nblocks:
                    break
                if not b:
                    out.extend([0] * self.ptr)
                    continue
                add(struct.unpack("<%dI" % self.ptr, self.rd(b * self.block_size, self.block_size)))
        if len(out) < nblocks and p[14]:
            for b in struct.unpack("<%dI" % self.ptr, self.rd(p[14] * self.block_size, self.block_size)):
                if len(out) >= nblocks:
                    break
                for b2 in struct.unpack("<%dI" % self.ptr, self.rd(b * self.block_size, self.block_size)):
                    if len(out) >= nblocks:
                        break
                    if not b2:
                        out.extend([0] * self.ptr)
                        continue
                    add(struct.unpack("<%dI" % self.ptr, self.rd(b2 * self.block_size, self.block_size)))
        return out

    def dirents(self, num):
        ino = self.inode(num)
        n = (self.size_of(ino) + self.block_size - 1) // self.block_size
        res = {}
        for blk in self.blocks(ino, n):
            data = self.rd(blk * self.block_size, self.block_size)
            off = 0
            while off + 8 <= self.block_size:
                inum, rec_len, name_len, _ = struct.unpack("<IHBB", data[off:off + 8])
                if rec_len < 8 or off + rec_len > self.block_size:
                    break
                if inum:
                    res[data[off + 8: off + 8 + name_len].decode("utf-8", "replace")] = inum
                off += rec_len
        return res

    def lookup(self, path):
        cur = 2
        for part in [x for x in path.split("/") if x]:
            d = self.dirents(cur)
            if part not in d:
                raise SystemExit("镜像里没有 /%s" % path)
            cur = d[part]
        return cur


def main(argv):
    ap = argparse.ArgumentParser(description="在 nflasha15 ext2 镜像里定位 appFw.so 的 BIG6 三字节")
    ap.add_argument("--image", required=True, help="nflasha15 的 ext2 镜像")
    ap.add_argument("--file", default="/lib/appFw.so", help="要定位的文件（默认 /lib/appFw.so）")
    ap.add_argument("--patch-out", default=None, help="把打过三字节的镜像副本写到这个路径")
    a = ap.parse_args(argv[1:])

    with open(a.image, "rb") as f:
        fs = Ext2(f)
        inum = fs.lookup(a.file)
        ino = fs.inode(inum)
        size = fs.size_of(ino)
        nblk = (size + fs.block_size - 1) // fs.block_size
        bm = fs.blocks(ino, nblk)
        print("file      : %s inode=%d size=%d blocks=%d" % (a.file, inum, size, nblk))

        sha = hashlib.sha256()
        for i in range(nblk):
            sha.update(fs.rd(bm[i] * fs.block_size, min(fs.block_size, size - i * fs.block_size)))
        digest = sha.hexdigest()
        label = {SHA_STOCK: "官方未改动", SHA_PATCHED: "官方 + BIG6"}.get(digest, "未知构建")
        print("sha256    : %s  (%s)" % (digest, label))

        def img_off(foff):
            return bm[foff // fs.block_size] * fs.block_size + foff % fs.block_size

        vals = []
        for off in ITEM_FILE_OFFS:
            d = img_off(off)
            cur = fs.rd(d, 1)[0]
            vals.append(cur)
            print("0x%08X -> img 0x%X  cur=%02x" % (off, d, cur))

        state = "STOCK (BIG6 未开)" if vals == [0, 0, 0] else ("PATCHED (BIG6 已开)" if vals == [1, 1, 1] else "OTHER")
        print("state     : %s" % state)

        base = img_off(REC_BASE)
        rec = fs.rd(base, 4 + 20 * 14)
        print("record    : img 0x%X  id=%s" % (base, rec.hex(" ")[:11]))
        for r in range(19, 20):
            seg = rec[4 + r * 14: 4 + (r + 1) * 14]
            print("  row%2d   : %s   (列 0..13)" % (r, seg.hex(" ")))

        if a.patch_out:
            if vals == [1, 1, 1]:
                raise SystemExit("这份镜像已经打过 BIG6，不需要再过一遍")
            need = {(off // fs.block_size): off for off in ITEM_FILE_OFFS}
            with open(a.patch_out, "wb") as g:
                f.seek(0)
                while True:
                    chunk = f.read(1 << 20)
                    if not chunk:
                        break
                    g.write(chunk)
            with open(a.patch_out, "r+b") as g:
                for off in ITEM_FILE_OFFS:
                    g.seek(img_off(off))
                    g.write(b"\x01")
            # 重新算打完后的文件哈希
            with open(a.patch_out, "rb") as g:
                nf = Ext2(g)
                nino = nf.inode(nf.lookup(a.file))
                nsize = nf.size_of(nino)
                nn = (nsize + nf.block_size - 1) // nf.block_size
                nbm = nf.blocks(nino, nn)
                h = hashlib.sha256()
                for i in range(nn):
                    h.update(nf.rd(nbm[i] * nf.block_size, min(nf.block_size, nsize - i * nf.block_size)))
            print()
            print("patched   : %s" % a.patch_out)
            print("sha256    : %s  %s" % (h.hexdigest(),
                                          "OK（与期望一致）" if h.hexdigest() == SHA_PATCHED else "!! 与期望不一致"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
