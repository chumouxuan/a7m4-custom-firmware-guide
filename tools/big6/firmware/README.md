# BODYDATA.DAT — 6.01 标签 + BIG6 已烘进固件

在 `固件分享\BODYDATA_6.02.DAT`（SSH 定制包）基础上重做的一包固件，**没有重新签名**（签不了），
只把「版本标成 6.01」和「BIG6 的三字节」写进了正文，并重算了包内所有校验。

| 文件 | 说明 |
|---|---|
| `BODYDATA.DAT` | 主文件：6.01 标签 + BIG6。拷到卡根目录用这个。 |
| `BODYDATA.DAT.sig` | 沿用原包的签名文件（对**新字节无效**，原包也一样无效）。 |
| `BODYDATA_6.03_BIG6.DAT` | 备选：只把版本标成 **6.03**（其余完全相同）。如果 6.01 被当成「降级」拒绝，改用它。 |

## 这一包里到底改了什么（相对原 6.02 包）

解密后逐字节对比，全包只有 **15 个字节**不同：

| 偏移（解帧后的 payload） | 内容 | 原来 | 现在 |
|---|---|---|---|
| `0x000008–0x00000B` | UDTRFIRM 头 crc32 | `05f6...` | 重算 |
| `0x000020` | 版本号 minor | `02` (6.02) | `01` (6.01) |
| `0x1766597C` / `0x1766597D` / `0x17665981` | nflasha15 镜像里 `/lib/appFw.so` 的 BIG6 三字节 | `00 00 00` | `01 01 01` |
| `0x2C72F494–0x2C72F49A` | `part_image.sum` 里 nflasha15 的 crc32 | `f62cf98b` | `fcbbdeae` |

nflasha15 分区只有那 3 个字节变了，`/lib/appFw.so` 打完补丁后的 SHA-256 是
`3724002757891a8186e0eafdf3dc5d98af64c617090f39c60680377d27c1edea`（已按 inode 把文件整份重算校验过）。
**视频扩展、LUT、SSH 这些原来就有的改动全部原样保留**（整包只有以上 15 字节不同）。

## 已验证（离线）

- 包解密 → 解帧 → 重新加密：对原文件做同样流程能**逐字节复原**，说明加密/校验逻辑正确。
- 739,727 条 1024 字节记录的校验和：**0 条不匹配**。
- 尾部 `DEND` crc32、UDTRFIRM 头 crc32：正确。
- 版本读出：`6.01`。
- nflasha15 的 `part_image.sum` crc32 与实际镜像一致。
- 只有以上 15 字节与源包不同。

## 复刻（已实测逐字节一致）

这一包不是"手工改出来的黑盒"，用本目录的脚本 + 同一个源包可以**原样复刻**：

```bash
pip install cryptography          # 或者 pip install pycryptodomex，两个后端脚本都支持
export BIG6_SRC=/path/to/BODYDATA_6.02.DAT      # Windows: set BIG6_SRC=...
python build_big6_pkg.py 1 /path/to/out/BODYDATA.DAT      # 1 = 6.01，3 = 6.03
```

脚本跑完会打印 `sha256`。对 `BODYDATA_6.02.DAT`（`a73ea22b…b908`）这一份源包：

| 输出 | 字节数 | SHA-256 |
|---|---|---|
| `BODYDATA.DAT`（6.01 + BIG6） | 757,480,856 | `621eaa8a29ef6da4b5ffbd7d704fa27993c97df9f93e6c23e8c659d0973be396` |
| `BODYDATA_6.03_BIG6.DAT`（6.03 + BIG6） | 757,480,856 | `52254107378e5a48587e98ba55ecec51689bace9237c44458b69acd50678db7a` |

2026-12-14 实测：全新重跑一次，4 秒出包，SHA-256 与上表**完全一致**。
之所以能逐字节复刻：AES-ECB/CBC 是确定性变换，IV 直接取自源包尾部 272 B，所有校验和
（分帧 u16、`part_image.sum` crc32、UDTRFIRM 头 crc32、`DEND` crc32）都是确定运算，
签名与 IV 原样保留 —— 没有随机量。

## Fixed 模式 FPS 修复（E9 / 6.07 → E11 / 6.09）

在 BIG6 三字节之外，E9 还修复了 Fixed 模式下 BIG6 的 FPS 格跳到 S&Q 页面的问题：
在 `appFw.so` 调用 `open_screen` 的 `0x2401EDC` 处改为跳转到 `0x50BC5C8` 的 52 字节
thunk（LOAD0 页尾空隙）；当 `exposure_mode (0x8002E68) == 9` 且目标 id 为 `0x91` 时，
把目标 id 改写为 `0x2ed`（`scr7220_0003`，记录帧速率页），并把 guide 模型
`base + 0x7fe6c60` 设为 `0x27`；Variable 模式保持 `0x91` 不变。

**E11（6.09）修正**：E9 把帧率菜单固定写成 `0x27`（`XAVC S HD` 的 4 档菜单），
在 4K 等格式下会列出不支持的 24p/120p，选择后相机重启。E11 在同一 `0x50BC5C8`
洞穴把 thunk 扩为 104 字节：除同样的 Fixed 跳转外，再读取当前原生文件格式
（`base + 0x7FEAED0`，6..10 → XAVC HS 4K / XAVC S 4K / XAVC S HD / XAVC S-I 4K /
XAVC S-I HD）和视频制式（`base + 0x8003548` bit0，0=NTSC、1=PAL），选择对应帧率菜单：
NTSC `0x25..0x29`、PAL `0x4F..0x53`，无法匹配时回退 `0x27`。E9 固件哈希保留作历史记录。

```bash
set BIG6_SRC=C:\path\to\BODYDATA_6.02.DAT
python build_fixed_fps.py C:\path\to\BODYDATA_BIG6_E11_v6.09.DAT
```

实测输出（`BODYDATA_6.02.DAT` = `a73ea22b…b908`）：

| 输出 | 字节数 | SHA-256 |
|---|---|---|
| `BODYDATA_BIG6_E9_v6.07.DAT`（BIG6 + Fixed FPS 修复） | 757,480,856 | `3672acebf214b30e297d840336de188c858b69a3ae4bfe44fe6cb368eab3dfc7` |
| `BODYDATA_BIG6_E11_v6.09.DAT`（BIG6 + 格式感知 Fixed FPS 修复） | 757,480,856 | `c767314dd1df9762a8799a6d8086a92e095ab749fb9ff976f77c9d5dd7d35f87` |

E11 的补丁后 `appFw.so` SHA-256：`c95e055fe43fe1d1cb141eb1f897aa4657fd2e65a3dae59b040e3c526f66227c`。
离线复验：调用点 `0x2401EDC`、104 字节 thunk、BIG6 三字节、版本 `6.09` 全部匹配；
**E9 与 E11 均已实机确认可行（2026-12-19 用户复测）**；本目录脚本保留最新 E11 实现。

详细说明与实机验证见 [`docs/09-big6-fixed-fps.md`](../../../docs/09-big6-fixed-fps.md)。

**复刻不出来的只有一样**：包尾那 256 B RSA 签名（没有索尼私钥）。所以复刻包对官方校验
仍然无效，能不能装进去只取决于相机端的安装器是否已被解锁。

**换源包要小心**：脚本里的几何常数（`FDAT` 在 `0x74`、`0700_part_image` 载荷偏移
`0x5D2C200`、镜像 `378,580,992` B、`part_image.sum` 偏移 `0x2C72F400`）是按这一族
6.03/6.02 包写死的。换一个布局不同的包会 `assert` 失败（脚本会核对 UDTRFIRM magic、
源包头部 crc32、以及三个补丁位置必须是 `00`），不会静默产出坏包，但也不会自动适配。

## 刷机步骤

1. 卡格式化 FAT32（exFAT 不行），把 `BODYDATA.DAT` 放在**卡根目录**（不是子文件夹）。
2. 卡插 7M4 的槽 1，通电。
3. 菜单 → `设置` → `版本/固件更新`（Setup → Version / 更新）→ 选「更新」。
4. 屏幕出现进度条后**不要断电**，等它自己重启。
5. 起来后看版本号是否显示 6.01，进 视频模式 → 自定义键（电影模式的自定义键表）看有没有 HOME / Big 6。

## 风险与前提（务必先读）

- **签名没变**：包尾的 RSA 签名是原包的，对改动后的字节无效。安装器若校验签名就会直接拒绝（表现为提示「文件损坏/版本相同/不支持」）。
  原 6.02 包同样没签名，所以**只有当相机安装器已经被解锁时**（此前刷过定制包 / 装过解锁的 p1 更新器）才装得上。
- **版本号**：标成 6.01 是降级。若相机在 6.02 或更高，安装器很可能拒绝降级 —— 那就改用 `BODYDATA_6.03_BIG6.DAT`（标 6.03，属于升级）。两者除版本字节外完全相同。
- 包内容来自第三方（`固件分享`，SSH 定制包），**不是索尼官方固件**；刷入会替换 `/usr` 分区（含 appFw.so、libmpr）。
- 一旦装进去，BIG6 是**持久**的，冷启动也在；要退回就刷官方 6.02 包（或再刷不带 BIG6 的包）。

## 装不上怎么办

- 先跑 `big6` 目录里的 **USB 版**：`tools\big6\usb\BIG6-USB.cmd`（内存补丁，关机即消失，零风险），验证 BIG6 到底能不能用。
- 相机连上 Wi-Fi 后，用 `tools\big6\ssh\BIG6.cmd` 走 SSH 直接改盘上 3 个字节（同样效果，不刷机，可一键还原）。

## 出处与许可

- 视频扩展补丁数据：xcsilent/a7iv-video-extensions（MIT）。
- BIG6 三字节与其含义：Arcane Lantern（GPL-3.0-only + NOTICE），https://github.com/ArcaneLantern
- 内存补丁套件：Arcane Lantern `a7iv-open-gate-test`。
- 固件加解密密钥、分帧/封装/校验格式：本工作区 `BODYDATA_analysis` 早先的分析成果。
