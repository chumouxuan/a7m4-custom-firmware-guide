# tools/big6 —— BIG6（Big 6 主画面）工具集

这里放的是把 **Big 6 Home Screen** 装进 ILCE-7M4 的自写工具与判读脚本。
原理、坐标、指纹的完整说明在 [`docs/08-big6.md`](../../docs/08-big6.md)，本文件只讲怎么用。

```
tools/big6/
├─ usb/        ← 路线 A：USB 内存补丁（推荐；可逆，冷启动即失效）
├─ ssh/        ← 路线 C：SSH 直接改相机 /usr/lib/appFw.so（需要相机已有 sshd）
├─ firmware/   ← 路线 B：把三个字节烘进 BODYDATA.DAT（持久，需要更新器已解锁）
├─ patch/      ← 补丁坐标与期望哈希（机器可读）
└─ verify_big6.py  ← 判读任意一份 appFw.so 的 BIG6 状态（只读）
```

## 选哪条路

| 你的情况 | 选 | 为什么 |
|---|---|---|
| 只想先看看效果、随时能还原 | **A（usb）** | 只改内存，拔电池 10 秒就回到原厂 |
| 相机里已经有 sshd，想一劳永逸 | **C（ssh）** | 三个字节写到 `/usr`，重启仍在，可一键还原 |
| 想连固件一起刷、不怕折腾 | **B（firmware）** | 需要相机更新器已经解锁，否则装不上 |
| 手上有一份 `appFw.so`，想确认是什么 | `verify_big6.py` | 离线只读，给出状态与已知清单匹配 |

## 先做这一步

不管走哪条路，先确认你手上这份 `appFw.so` 的哈希：

```powershell
python tools\big6\verify_big6.py <appFw.so>
```

- `e7565081…` = 官方未改动 → 补丁窗口是全 0，可打。
- `37240027…` = 已经打过 BIG6 → 不用重复。
- `400462a6…` = xcsilent 视频扩展版 → 可叠加（BIG6 窗口与它的 841 处补丁不重叠）。
- 其它哈希 → 结构锚点可能对不上，脚本会直接拒绝判读。

## 关于二进制

`tools/big6/` 里**不含**任何索尼固件、`.DAT`、驱动 INF/CAT、或 kit 的 `libJit_*.so`。
路线 A 需要你自行获取 [Arcane Lantern 的 kit](https://github.com/ArcaneLantern)；
USB 驱动 INF 从本仓库主题固件配套的 `M4相机工具` 里复制，见 `usb/drivers/README.md`。

## 许可

本目录的脚本为 MIT。补丁坐标、设计与结论来自 Arcane Lantern 的 GPL-3.0-only 工作，
署名与条款见仓库根目录 [`NOTICE-BIG6.md`](../../NOTICE-BIG6.md)。
