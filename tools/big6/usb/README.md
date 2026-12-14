# BIG6（Sony Big 6 主画面）— A7 IV 一键上机工具

**状态：已在你这台 A7 IV（固件 6.02）上实测生效。** 日志最后一行：

```
Level 37 (apply, big6_v1 in appFw.so at 0x7f5ec8d000-0x7f63d4a000 r-xp): DONE:
every site holds the target bytes. Guards 4 as in the file, 0 not;
sites 3 stock, 0 target, 0 other; 3 written and read back
DONE: Big 6 step APPLIED (RAM only).
```

---

## 1. 这个功能是什么

Sony 给 FX3 / FX30 / A7S III 这类机型做了一个「Big 6」快速参数面板：在电影模式下按一个键，屏幕上直接弹出六个最常改的参数——**帧率、快门、ISO、白平衡、光圈、图片配置文件（Picture Profile）**，不用一层层进菜单。

A7 IV 的固件里其实带着同一套界面（screen 6），只是没给它的照片/视频菜单开这个入口。BIG6 做的事：把 A7 IV「电影模式自定义键」表里某一项的**类型字节**从「无功能」改成「HOME」，于是这个键就变成 Big 6 主画面的开关。

- 只改 **3 个字节**，改的是 `appFw.so` 里那张 20 列 × 14 字节的自定义键表，第 19 列（电影模式）的 key-type 字节：
  - 记录 id `0x058A`（表内 data index 1418），表基址 `0x3F92E68`，条目步长 `0x11C`
  - 三个字节偏移：`0x3F92F7C`、`0x3F92F7D`、`0x3F92F81`（原值全 `00`，目标 `01 01 00 00 00 01 00 00` 窗口）
- 写的是**主处理器运行中的内存**（`im.elf` 进程里映射的 `appFw.so` 段），不是闪存。**掉电即恢复**，不动固件、不动保修、不留痕迹。

配合的规则（Sony 自己定的，不是我加的）：

- **电影模式**下这个键才有效；
- **拍照模式**、**Direct Rec** 下 Sony 会自己屏蔽它并给提示；
- 相机原本把 **C3** 给了变形宽银幕（de-squeeze）预览循环，所以**别占用 C3**，用 C1/C2/C4/方向键等。

---

## 2. 怎么用

1. 相机开机，拨到**拍照档**（拨盘在 M/S/A/P 那一档），`MENU > 网络 > USB > USB 连接 = 大容量存储`，插上 USB 线。
2. 双击 **`BIG6-USB.cmd`**（会要管理员权限，UAC 点「是」）。脚本会：核对/安装 USB 驱动 → 显示相机状态 → 等你回车 → 自动切服务模式、认证、下发并写入、读回校验。
3. 看到 `完成：Big 6 已经写入相机内存` 后**拔掉 USB 线**（不要关机、不要拔电池），在相机上：
   - `MENU > 设置 > 自定义键` → 选 **「电影」** 那一栏 → 挑一个不是 C3 的键 → 功能设为 **`HOME`**
   - 拨到电影模式，按这个键 → 弹出 Big 6 主画面；再按一次或拨到拍照模式退出。

> 自定义键列表里出现 `HOME` 这一项，本身就是三个字节写进去了的直接证据。

**恢复原样**：电池取出等 10 秒再装回，全部恢复官方状态（本工具从不写闪存）。

---

## 3. 它到底做了什么（执行链路）

```
BIG6-USB.cmd
 └─ big6-usb.ps1
     ├─ 装/核对 WinUSB 驱动：054C:0DA5（大容量存储接口）、054C:0336（服务模式接口）
     ├─ 设 PATH 让 pyusb 找到 libusb-1.0.dll
     └─ Windows\.venv\Scripts\python.exe -I -B open_gate_apply.py --big6-only
          ├─ 结构检查 + 模拟机自检（不通过就一个字节都不发）
          ├─ phase A：MSC 句柄 → Sony 厂商请求 → 相机重枚举为 054C:0336 服务模式 → Senser 认证
          ├─ 已知答案校验：读回 DeviceInfo.xml，与 6.02 的原文件逐字节比对（这一步同时确认了你的固件确实是 6.02）
          ├─ 上传 libJit.so（17832 字节，SHA-256 由套件内 pin 校验）到相机 RAM 盘
          ├─ libJit 被载入主处理器应用进程 im.elf，在进程内用 /proc/self/mem 改 appFw.so 映射页的 3 个字节
          └─ 读回校验：3 个站点 stock→target，守卫 4 条，全部通过
```

关键事实：`appFw.so` 在相机里的**文件偏移 == 虚拟地址**（ELF 第一个 PT_LOAD 的 `p_offset == p_vaddr == 0`），所以本工具里的 `0x3F92F7C` 既是文件偏移也是 VA。

---

## 4. 为什么必须动 USB 驱动（一次性，且可还原）

Windows 把相机的「大容量存储」接口默认绑给 `USBSTOR`，服务模式接口默认无驱动。libusb 只能驱动 **WinUSB** 绑定的设备，所以：

| 接口 | 硬件 ID | 正常驱动 | 本工具绑定 |
|---|---|---|---|
| 大容量存储 | `USB\VID_054C&PID_0DA5` | USBSTOR（当 U 盘） | WinUSB（`ilce-7m4.inf`，libwdi 签名） |
| 服务模式 | `USB\VID_054C&PID_0336` | 无 | WinUSB（`ilce-7m4-svc.inf`，需要 `amd64\WdfCoInstaller01011.dll` + `WinUSBCoInstaller2.dll`） |

两个 INF 都是从你机器上那份 M4 相机工具里取的**已签名**驱动包（`tools\driver\`），跟 Zadig 装的是同一类东西。

**副作用**：绑定 WinUSB 后，这台电脑上相机插上去**不会再在资源管理器里当 U 盘出现**（换一台电脑不受影响）。
**还原**：双击 **`RESTORE-USB.cmd`**（删掉 `oem79.inf` / `oem83.inf` 这些驱动包并重新扫描硬件），相机就恢复成普通 U 盘。

---

## 5. 目录

```
tools\big6\usb\
├─ BIG6-USB.cmd          一键：自提权 + 调用 ps1
├─ big6-usb.ps1          驱动核对、相机状态、下发 BIG6
├─ RESTORE-USB.cmd       一键：把相机恢复成普通 U 盘（删 WinUSB 绑定）
├─ restore-usb.ps1
├─ drivers\              已签名的 WinUSB INF/CAT + amd64 协安装器
└─ logs\big6-*.log       每次运行的完整日志（含套件输出）
```

套件本体在 `..\al\a7iv-open-gate-test-main\windows\`（含 `.venv`、pinned 库、日志在 `windows\camera_private\CT6_*`）。

---

## 6. 限制与注意

- **RAM only**：相机断电（拔电池 10 秒）就没了，每次想用都要重新下发一次（一条命令，30 秒）。
- **不要占 C3**：C3 被变形宽银幕预览循环占用，占它会互相顶掉。
- 拍照模式 / Direct Rec 下 Sony 会屏蔽并提示，这是 Sony 的规则，不是补丁失败。
- 固件版本必须是 **6.02**：套件在写入前用 DeviceInfo.xml 的已知答案校验，不匹配直接停，相机不会有任何改动。
- 工具会在相机 RAM 盘临时放 `libJit.so`，用完自动删（日志里 `Confirmed: /tmp/jiritsu/libJit.so is not on the camera`）。
- 第一次在一台新电脑上跑，可能需要跑两遍：第一遍把相机切到服务模式、Windows 才绑定 0336 的 WinUSB 驱动，第二遍才写。

---

## 7. 另一条没走的路（留档）

想不重复下发、把 HOME 永久写进固件，只能重打包 `BODYDATA.DAT` 刷自定义固件。这条路分析了但没走通：

- 官方 6.02 包里 **SSH 是关着的**，相机不在局域网内（全网段扫描没找到它，`.185` 是别的机器），所以走不了 SSH 改文件；
- 重打包需要重新加密 ~751 MB 的 CBC 数据段，而 AES 密钥不在包里任何明文位置（`trykeys.py` 试过 `k4345`/`kC1AA` 两组候选，全部失败），且 `payload.bin` 是普通 UDTRFIRM、没有 RSA 签名可绕过——加密这一关过不去。

所以最终选的是「服务模式 + 内存补丁」，也就是 Arcane Lantern 官方套件的做法，实测有效。

---

## 8. 致谢与许可

本工具链里的 **Big 6 步骤、pinned 库（`libJit_level37_big6_v1.so`）、USB 服务模式协议、`open_gate_apply.py` 等都是 Arcane Lantern 的工作**，来自：

- https://github.com/ArcaneLantern （A7 IV open gate test kit）
- 许可：**GPL-3.0-only**，并带 NOTICE 里的附加条款（第 7 节）

我这边只写了外层：驱动安装/核对（`big6-usb.ps1`、`restore-usb.ps1`）、启动器（`BIG6-USB.cmd`）、以及把他们的套件接到你这台电脑上的环境适配（venv、libusb DLL 路径、两个 WinUSB INF）。**套件源码未做任何修改**；如果分发，请保留他们的 LICENSE/NOTICE 与署名，并标明本工具是基于 Arcane Lantern 的工作。

写入的具体坐标与值（`0x3F92F7C` / `0x3F92F7D` / `0x3F92F81` → `01`）同样出自他们的 `modding/designs/big6_v1.json`，这里只是记录。
