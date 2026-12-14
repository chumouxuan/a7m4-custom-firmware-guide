# USB 驱动文件（不放仓库，自行复制）

路线 A 需要把相机的两个 USB 接口从 Windows 自带的 `USBSTOR` 换到 **WinUSB**，
`big6-usb.ps1` 会用这里放的 INF 去做这件事。仓库策略是**不提交二进制**，
所以这两个驱动包要你自己从固件配套的工具里复制过来。

## 需要复制哪些文件

从

```
M4相机工具_1.03\M4相机工具_1.03 (增加白名单)\tools\driver\
```

复制到本目录（`tools\big6\usb\drivers\`），保持结构：

```
drivers\
├─ ilce-7m4.inf                ← 绑 USB\VID_054C&PID_0DA5（相机"大容量存储"模式）
├─ ILCE-7M4.cat
├─ ilce-7m4-svc.inf            ← 绑 USB\VID_054C&PID_0336（相机"服务模式"）
├─ ILCE-7M4-SVC.cat
└─ amd64\
   ├─ WdfCoInstaller01011.dll
   └─ WinUSBCoInstaller2.dll
```

校验（可选的交叉核对，大小以你手上的包为准）：

| 文件 | 大小 |
|---|---|
| `ilce-7m4.inf` | 4,716 B |
| `ILCE-7M4.cat` | 4,995 B |
| `ilce-7m4-svc.inf` | 4,528 B |
| `ILCE-7M4-SVC.cat` | 4,063 B |
| `amd64\WdfCoInstaller01011.dll` | 1,795,952 B |
| `amd64\WinUSBCoInstaller2.dll` | 1,002,728 B |

没有这份工具包也可以：`big6-usb.ps1` 会先检测驱动是否已绑定，
只要系统里已经有 `oem*.inf` 把 `VID_054C&PID_0DA5` 绑到 WinUSB（比如你之前用过 Zadig），
它就不会再装一次。

## 装完的副作用

相机的存储接口一旦绑到 WinUSB，Windows 就不会再把它当 U 盘显示。
刷完回到普通 USB 模式即可，或者跑一次 `..\RESTORE-USB.cmd` 把它还原成 `USBSTOR`。
