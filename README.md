# A7M4 自定义固件 + 工具使用指南

面向 **Sony ILCE-7M4（A7 IV，机身型号码 `0x01030081`）** 的一套中文文档：
怎么用一份自定义固件包，以及怎么用配套的 Windows 打补丁工具把它装进去。

> 本仓库放**文档与自写脚本**（不含任何二进制）；固件与工具二进制挂在 [Release](https://github.com/chumouxuan/a7m4-custom-firmware-guide/releases/tag/pkg-6.02)，原因见 [为什么仓库里不放二进制](#为什么仓库里不放二进制)。

---

## 这套东西能做什么

| 能力 | 说明 |
|---|---|
| 安装自定义固件 | 绕过相机更新器对固件包的签名校验，装入非官方签名的 `BODYDATA.DAT` |
| 机内 3D-LUT 监看与烘焙 | 6.03 补丁包已实现：硬开关的 17³ MLUT 引擎、`.cube` 导入 User1–16、`显示 LUT` 监看分流、`PPLUT1–4` 烘焙直出、MP4 内嵌 S-LUT |
| 三档扩展录制格式 | `XAVC HS 4K Full`（3.5K 上采样 4K 60p 全画幅）、`XAVC S 3.5K HD`（超采 1080p 60p）、`XAVC HS 3.5K OG`（3456×2304 3:2） |
| **Big 6 主画面（BIG6）** | 把 FX2 的六宫格主页搬到 A7 IV：电影模式自定义键里出现 `HOME`，按下即开。**不在 6.03 补丁包里**，是三个数据字节的开关；Fixed 模式下 FPS 格跳转与格式帧率菜单的修复见 E11 / 6.09。见 [08 BIG6](docs/08-big6.md) |
| 机内 SSH（仅某一份包） | 部分 6.03 包自带 dropbear，`ssh service@<相机IP>`，密码 `123456`，`uid 0`；xcsilent 官方包**不含** |
| 回官方 | 把补丁过的更新器改回普通 USB 后刷官方 6.02 包即可 |

## 这套东西**不能**做什么（先把预期摆正）

- ❌ **不是"官方 6.02 就自带这些功能"。** 机内 LUT 与三档 3.5K 格式都在 6.03 补丁包里；
  原厂固件里那条链路是**留了接口没接线**（4 个空桩 + 指向不存在的 `/dev/nflasha30`），
  补丁把空桩换成实现、把路径改到 `/setting/lut` 才通。逐点对照见 [07 功能清单](docs/07-features.md)。
- ❌ 不改机型码、不改产品级、不伪装成别的机器。
- ❌ 不是索尼官方工具，**不提供任何保修**。刷坏了自己能救回来的概率取决于你有没有先做过分区备份。

---

## 快速开始（三条路，按需选）

### A. 只想读文档

直接看 [`docs/03-flash-workflow.md`](docs/03-flash-workflow.md)，那是完整流程。

### B. 手上已有固件包和工具压缩包

1. 解压 `M4相机工具_1.03_匹配6.03.zip`，进目录双击 **`启动.cmd`**（会弹 UAC，必须点是）
2. 相机普通 USB 模式 + 卡槽 1 + 电量充足 → 工具里勾选确认 → 点「写入补丁」
3. 补丁走完、工具提示「恢复普通 USB」后点它让相机回到存储模式；卡根目录的 `BODYDATA.DAT` 不用改名，直接用相机菜单「固件更新」安装
4. 详见 [`docs/02-tool-setup.md`](docs/02-tool-setup.md)

### C. 什么都没有

先读 [`docs/01-firmware-package.md`](docs/01-firmware-package.md) 搞清楚这个包到底是什么、
为什么它的版本号写着 6.02 却叫"6.03 包"，再决定要不要往下走。

---

## 文档索引

| 文档 | 内容 |
|---|---|
| [01 固件包说明](docs/01-firmware-package.md) | 包的来龙去脉、内部结构、版本号是怎么改的、签名为什么失效 |
| [02 工具安装与启动](docs/02-tool-setup.md) | 工具怎么装、为什么不能双击 exe、环境要求、首次启动会做什么 |
| [03 完整刷机流程](docs/03-flash-workflow.md) | 从零到刷完的每一步，含解锁、刷机、回滚 |
| [04 常见问题](docs/04-troubleshooting.md) | 报错对照表，含本文档作者踩过的坑 |
| [05 原理速览](docs/05-internals.md) | UFU 容器、AES、签名校验点、工具到底改了哪几个字节 |
| [06 法律与免责](docs/06-legal.md) | 版权、保修、风险，请务必读 |
| [07 功能清单与验证](docs/07-features.md) | 每一项功能落在哪个二进制、包内组件哈希、怎么自己验一遍 |
| [08 BIG6 大六项](docs/08-big6.md) | Big 6 主画面是什么、三个字节在哪、三条落地路线（USB / 固件 / SSH）、怎么判定打没打 |
| [09 BIG6 已知问题](docs/09-big6-fixed-fps.md) | Fixed（固定）模式下在 BIG6 里改 FPS 不生效的原因、影响面与最终修复（E11 / 6.09，含 E9 试错与联合包记录） |

## 制品清单

固件与工具包放在 **Release** 里（GitHub 单个 release 附件上限 2 GiB，722 MiB 可以整包放）：

> **→ [pkg-6.02 下载页](https://github.com/chumouxuan/a7m4-custom-firmware-guide/releases/tag/pkg-6.02)**

| 文件 | 大小 | SHA-256 | 在哪 |
|---|---|---|---|
| `BODYDATA_6.02.DAT`（配套包，含 SSH） | 757,480,856 B | `a73ea22b711fdd53c9050276d5b8c762a3fec2ecf025386df0d2b77249b9b908` | Release |
| `M4-camera-tool-1.03-match6.03.zip` | 84,200,339 B | `eb491cb782ea7a774112d304fc38e06f836370c6a5c5d890f44c4264655c6d0a` | Release |
| `BODYDATA.DAT`（源包，6.03） | 757,480,856 B | `9d559872d5216ed0f86e454948ca8faf1681213e2c6f12734e620157cf0e4d83` | 不提供，自行获取 |
| `BODYDATA.DAT`（xcsilent 官方 6.03，不含 SSH） | 757,480,856 B | `c6e66ff4feb84244cbce186eed3384cfa4a93f06adedbe314ec93180ea348ada` | 不提供，自行获取 |
| `BODYDATA_BIG6_E11_v6.09.DAT`（BIG6 + 格式感知 Fixed FPS，**已实机验证**） | 757,480,856 B | `c767314dd1df9762a8799a6d8086a92e095ab749fb9ff976f77c9d5dd7d35f87` | 仓库最新脚本构建，见 [tools/big6/firmware/README.md](tools/big6/firmware/README.md) |

拿到文件第一件事：`Get-FileHash <文件> -Algorithm SHA256` 对一遍。哈希不对就别往下走。

> Release 里的工具包文件名是 ASCII `M4-camera-tool-1.03-match6.03.zip`——GitHub 会把非 ASCII 的附件名替换成 `.`。
> 解压后目录名仍然是 `M4相机工具_1.03\`，内容与文档里的哈希一一对应。
> 旧包 `84,907,729 B / a5e61c83…` **已作废**，别再用。

## 为什么仓库里不放二进制

- 722 MiB 塞进 git 历史，clone 一次就是 700 MB+，而且**每改一次都会再翻一倍**。
- 走 Git LFS 也撑不住（免费额度 1 GiB 存储 + 1 GiB 月流量）。
- 内容本身是**索尼的代码**，公开再分发有法律风险，见 [06 法律与免责](docs/06-legal.md)。

所以：文档与校验信息进仓库，二进制只挂在 **Release 附件**上。

## 环境要求

- Windows 10/11 x64（工具是 Windows 专用；固件刷写本身不依赖工具，见文档 05）
- 相机：ILCE-7M4，固件必须是**官方 6.02**（或已经刷过本仓库配套包）
  —— 工具的菜单补丁按 `appFw.so` 身份放行，6.00 / 6.01 / 官方 6.03 都不在名单里，
  会报「当前相机固件非6.02版本」，见 [04 常见问题](docs/04-troubleshooting.md)
- 一张 ≥ 32 GB 的 SD 卡（卡槽 1）
- 相机电量 ≥ 80%，全程不要断电

## 致谢

- 固件改造思路与工具链来自 Erlla 的 `sony-a7m4-custom-firmware` 以及 xcsilent 的 `a7iv-video-extensions` 等公开逆向工作。
- **Big 6 主画面**的发现、补丁坐标与实机验证来自 [Arcane Lantern](https://github.com/ArcaneLantern)（GPL-3.0-only）；
  本仓库只做中文整理、独立复核与 Windows 侧工具，条款见 [NOTICE-BIG6.md](NOTICE-BIG6.md)。
- 本仓库仅做中文整理、验证记录与踩坑汇总，与上述作者无隶属关系。

## 许可

文档采用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh)；代码片段（如有）采用 MIT。
固件与工具二进制的版权归各自权利人所有，不在本仓库许可范围内。
