#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BIG6 —— Sony A7M4「大六项」解锁器（SSH 版）

原理：appFw.so 里有一条「自定义键」数据项（id=0x058A，数据下标 1418），
      它的 20x14 矩阵第 19 行第 6/7/11 字节是「电影模式自定义键类型」，
      把这三个 0x00 改成 0x01，HOME 键就会出现在电影模式的自定义键里，
      设置成 HOME 后可以直接打开 Sony 的 Big 6 Home Screen。

坐标来自 ArcaneLantern/a7iv-open-gate-test 的 modding/designs/big6_v1.json：
    file_off 0x3f92f7c / 0x3f92f7d / 0x3f92f81，old 00 -> new 01
    item 0x3f92e68，data index 1418，product column 19，key type 0xe/0xf/0x13
"""

import argparse
import hashlib
import os
import re
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_BIG6_PYLIBS = os.environ.get('BIG6_PYLIBS') or os.path.join(_HERE, 'pylibs')
for _p in (
        os.path.join(_HERE, 'lib'),
        _BIG6_PYLIBS,
):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

try:
    import paramiko
except ImportError:
    sys.exit('缺少 paramiko：在命令行执行  pip install paramiko  后再试')

FAR = '/usr/lib/appFw.so'

ITEM_BASE = 0x3F92E68          # 自定义键数据项起点
ITEM_ID = b'\x8a\x05\x00\x00'  # 0x0000058A
NEXT_ID = b'\x8b\x05\x00\x00'  # 下一条 0x0000058B，用来确认步长
STRIDE = 0x11C

WIN_OFF = 0x3F92F7C            # +0x114
WIN_LEN = 8                    # 覆盖 +0/+1/+5（即 0x3f92f7c/f7d/f81）
ZERO8 = bytes(8)
NEW8 = bytes([1, 1, 0, 0, 0, 1, 0, 0])

# 已知机身文件指纹
SHA_NAMES = {
    'e7565081344ea1dfe4928bbda8d13f26114363b99c68e54a54fa3a50ca87dca2': '官方原版（6.02/6.03 通用）',
    '3724002757891a8186e0eafdf3dc5d98af64c617090f39c60680377d27c1edea': '官方原版 + BIG6',
    '400462a62c65bb85d18a02230a801acf4d786748dae6e4e607eeef7a2300b5d8': 'xcsilent 视频扩展版（OpenGate/3.5K）',
    '1e1b9202eaa69198f20df03dbfdab2f103b206cc4ebcd2e7bd817e6a710018a2': 'xcsilent 补丁的官方源版',
}

C_OK = '\033[32m'
C_WARN = '\033[33m'
C_ERR = '\033[31m'
C_DIM = '\033[90m'
C_0 = '\033[0m'


def say(msg, color=''):
    print(f'{color}{msg}{C_0}')


def hr():
    say('-' * 66, C_DIM)


class Cam:
    def __init__(self, host, port, user, password):
        self.host, self.port, self.user, self.password = host, port, user, password
        self.cli = None

    def connect(self):
        cli = paramiko.SSHClient()
        cli.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        say(f'连接 {self.user}@{self.host}:{self.port} ...', C_DIM)
        cli.connect(self.host, port=self.port, username=self.user,
                    password=self.password, timeout=15,
                    banner_timeout=25, auth_timeout=25,
                    look_for_keys=False, allow_agent=False)
        self.cli = cli

    def sh(self, cmd, timeout=120):
        _in, out, err = self.cli.exec_command(cmd, timeout=timeout)
        rc = out.channel.recv_exit_status()
        return rc, out.read().decode('utf-8', 'replace'), err.read().decode('utf-8', 'replace')

    def read_bytes(self, off, n):
        rc, o, e = self.sh(
            f"dd if={FAR} bs=1 skip={off} count={n} 2>/dev/null | od -An -tx1 -v")
        hexs = ''.join(o.split())
        if len(hexs) < n * 2:
            rc, o, e = self.sh(
                f"dd if={FAR} bs=1 skip={off} count={n} 2>/dev/null "
                f"| hexdump -v -e '{n}/1 \"%02x\"'")
            hexs = ''.join(o.split())
        if len(hexs) < n * 2:
            raise RuntimeError(f'读取 {n} 字节失败（拿到 {len(hexs)//2}）：{e.strip()[:200]}')
        return bytes.fromhex(hexs[:n * 2])

    def file_sha(self):
        for cmd in (f'sha256sum {FAR}',
                    f'openssl dgst -sha256 {FAR}',
                    f'busybox sha256sum {FAR}'):
            rc, o, e = self.sh(cmd)
            m = re.search(r'\b([0-9a-f]{64})\b', o.lower())
            if m:
                return m.group(1)
        raise RuntimeError('相机上没有 sha256sum / openssl，无法校验机身文件指纹')

    def mount_rw(self):
        rc, o, _ = self.sh('mount | grep " /usr " || true')
        m = re.search(r'\(([a-z,]+)\)', o)
        opts = m.group(1).split(',') if m else []
        if 'ro' in opts:
            say('  挂载点是只读，正在 remount rw …', C_DIM)
            self.sh('mount -o remount,rw /usr 2>&1 || true')

    def write_bytes(self, off, data):
        tmp = '/tmp/.big6w'
        octs = ''.join('\\%03o' % b for b in data)
        rc, o, e = self.sh(f"printf '{octs}' > {tmp} && wc -c < {tmp}")
        if rc != 0 or str(len(data)) not in o:
            raise RuntimeError(f'写临时文件失败：{o} {e}')
        rc, o, e = self.sh(
            f"dd if={tmp} of={FAR} bs=1 seek={off} count={len(data)} conv=notrunc 2>&1")
        if rc != 0:
            raise RuntimeError(f'dd 写入失败：{o} {e}')
        self.sh(f'rm -f {tmp}')

    def close(self):
        if self.cli:
            self.cli.close()


def check_structure(cam):
    """返回 (ok, 说明)。结构不对就绝不动手。"""
    item = cam.read_bytes(ITEM_BASE, 4)
    nxt = cam.read_bytes(ITEM_BASE + STRIDE, 4)
    win = cam.read_bytes(WIN_OFF, WIN_LEN)
    say(f'  数据项 id       : {item.hex()} {"✓ 0x058A" if item == ITEM_ID else "✗ 不是 0x058A"}')
    say(f'  下一条 id       : {nxt.hex()} {"✓ 0x058B" if nxt == NEXT_ID else "✗ 步长/基址不对"}')
    say(f'  三个目标字节    : {win.hex()}')
    ok = (item == ITEM_ID and nxt == NEXT_ID and win in (ZERO8, NEW8))
    return ok, win


def do_status(cam):
    hr()
    say('读取机身文件…', C_DIM)
    size = None
    rc, o, _ = cam.sh(f'stat -c %s {FAR} 2>/dev/null || wc -c < {FAR}')
    m = re.search(r'(\d{6,})', o)
    if m:
        size = int(m.group(1))
    sha = cam.file_sha()
    name = SHA_NAMES.get(sha, '未知版本')
    say(f'  文件大小 : {size}')
    say(f'  sha256   : {sha}')
    say(f'  识别结果 : {name}', C_OK if sha in SHA_NAMES else C_WARN)
    hr()
    ok, win = check_structure(cam)
    if not ok:
        say('结构校验失败，这台相机的固件布局和预期不一致，先不要写入。', C_ERR)
        return 2
    patched = win == NEW8
    if patched:
        say('BIG6 状态 : 已解锁 ✓', C_OK)
        say('（如果菜单里还没出现，重启一次相机再看）', C_DIM)
    else:
        say('BIG6 状态 : 未解锁（可以写入）', C_WARN)
    return 0


def do_apply(cam, assume_yes):
    hr()
    sha = cam.file_sha()
    say(f'  当前 sha256 : {sha}')
    say(f'  识别结果    : {SHA_NAMES.get(sha, "未知版本")}',
        C_OK if sha in SHA_NAMES else C_WARN)
    ok, win = check_structure(cam)
    if not ok:
        say('结构校验失败 —— 目标字节不是预期的 00 或已是 01，拒绝写入。', C_ERR)
        say('没有改动任何东西。', C_DIM)
        return 2
    if win == NEW8:
        say('已经是解锁状态，无需重复写入。', C_OK)
        return 0

    say('')
    say('即将把三个字节 00 00 00 → 01 01 01（偏移 0x3f92f7c / 0x3f92f7d / 0x3f92f81）', C_WARN)
    if not assume_yes:
        ans = input('确认写入？(yes/n) ').strip().lower()
        if ans not in ('yes', 'y'):
            say('已取消，未做任何改动。')
            return 1

    cam.mount_rw()
    say('写入中…', C_DIM)
    cam.write_bytes(WIN_OFF, NEW8)

    back = cam.read_bytes(WIN_OFF, WIN_LEN)
    if back != NEW8:
        say(f'回读不一致：{back.hex()}，正在还原…', C_ERR)
        cam.write_bytes(WIN_OFF, ZERO8)
        say('已还原为 0，机身保持原样。', C_WARN)
        return 3

    new_sha = cam.file_sha()
    say('')
    say(f'  写入后 sha256 : {new_sha}')
    official = 'e7565081344ea1dfe4928bbda8d13f26114363b99c68e54a54fa3a50ca87dca2'
    patched = '3724002757891a8186e0eafdf3dc5d98af64c617090f39c60680377d27c1edea'
    if sha == official:
        if new_sha == patched:
            say('  ✓ 整文件指纹与官方预期完全一致', C_OK)
        else:
            say(f'  ⚠ 不等于预期的 {patched}', C_WARN)
            say('  三个字节回读是对的，但整体指纹不符，建议先还原再排查。', C_WARN)
    elif new_sha != sha:
        say('  （你的机身是另一版本，已按字节回读确认三个字节写入正确）', C_DIM)
    say('')
    say('写入成功！请关机重启相机。', C_OK)
    say('重启后：电影模式 → 菜单 → 自定义键 → 应多出 Big 6 Home Screen', C_OK)
    return 0


def do_revert(cam, assume_yes):
    hr()
    ok, win = check_structure(cam)
    if not ok:
        say('结构校验失败，拒绝改动。', C_ERR)
        return 2
    if win == ZERO8:
        say('本来就是原样（三字节都是 00），无需还原。', C_OK)
        return 0
    say('即将把三个字节改回 00（还原官方行为）', C_WARN)
    if not assume_yes:
        ans = input('确认还原？(yes/n) ').strip().lower()
        if ans not in ('yes', 'y'):
            say('已取消。')
            return 1
    cam.mount_rw()
    cam.write_bytes(WIN_OFF, ZERO8)
    back = cam.read_bytes(WIN_OFF, WIN_LEN)
    if back != ZERO8:
        say(f'回读不一致：{back.hex()}', C_ERR)
        return 3
    say('已还原，重启相机即恢复官方行为。', C_OK)
    return 0


def main():
    ap = argparse.ArgumentParser(description='Sony A7M4 BIG6 解锁（SSH）')
    ap.add_argument('--action', choices=['status', 'apply', 'revert'], default='status')
    ap.add_argument('--ip', default='')
    ap.add_argument('--port', type=int, default=22)
    ap.add_argument('--user', default='service')
    ap.add_argument('--password', default='123456')
    ap.add_argument('--yes', action='store_true')
    a = ap.parse_args()

    if not a.ip:
        say('未指定相机 IP。先点菜单 4) 自动扫描，或 5) 手动填写。', C_ERR)
        return 1

    cam = Cam(a.ip, a.port, a.user, a.password)
    try:
        cam.connect()
    except paramiko.AuthenticationException:
        say('认证失败：账号或密码不对（默认 service / 123456）。', C_ERR)
        return 1
    except Exception as e:
        say(f'SSH 连接失败：{e}', C_ERR)
        say('排查：① 相机和电脑是否在同一个 WiFi；② 相机是否已开机且没在 USB 大容量模式；'
            f'③ IP 是否正确（当前 {a.ip}）；④ 相机固件是否带 sshd。', C_WARN)
        return 1

    try:
        if a.action == 'status':
            return do_status(cam)
        if a.action == 'apply':
            return do_apply(cam, a.yes)
        return do_revert(cam, a.yes)
    finally:
        cam.close()


if __name__ == '__main__':
    sys.exit(main())
