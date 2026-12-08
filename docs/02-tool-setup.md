# 02 · 工具安装与启动

工具名：**M4 相机工具 1.03**（本仓库附带的分发版已被改造，能识别三种 `appFw.so` 身份）。

---

## 1. 环境要求

| 项 | 要求 |
|---|---|
| 系统 | Windows 10 / 11 x64 |
| 权限 | **必须管理员**（要装驱动签名证书、调 `pnputil`） |
| 磁盘 | ≥ 400 MB |
| 相机 | ILCE-7M4，普通 USB（海量存储）模式，SD 卡插槽 1 |
| 其他 | 关掉 Windows Defender 实时防护、关掉 360/火绒等（会拦驱动安装和进程注入） |

---

## 2. 安装

1. 从 [Release `pkg-6.02`](https://github.com/chumouxuan/a7m4-custom-firmware-guide/releases/tag/pkg-6.02) 下 `M4-camera-tool-1.03-match6.03.zip`，解压到**任意固定目录**（别放下载文件夹，别放中文路径里的临时目录——工具会在同目录创建 `state\`）。
2. 核对哈希：

   ```powershell
   Get-FileHash .\M4-camera-tool-1.03-match6.03.zip -Algorithm SHA256
   # 期望 eb491cb782ea7a774112d304fc38e06f836370c6a5c5d890f44c4264655c6d0a
   ```

3. 解压后目录长这样（Release 附件的文件名是 ASCII，GitHub 会把中文名替换成 `.`；目录名不变）：

   ```
   M4-camera-tool-1.03-match6.03.zip
     M4相机工具_1.03\           ← 这层目录名是中文，别改
       app\           业务代码（本版已改白名单）
       runtime\       内置 Python
       vendor\        squashfs / usb 依赖
       tools\         zig 编译器（打补丁时现场编译）
       licenses\
       M4相机工具.exe   原版启动器（别双击，见下）
       启动.cmd         ★ 用这个
     使用说明-必读.txt        ← 在 zip 根目录，和文件夹同级
   ```

   目录里**没有** `state\`：那是本机运行数据（会话、快照、p1 备份），第一次启动才会创建。

---

## 3. 启动：为什么不能双击 exe

`M4相机工具.exe` 是 PyInstaller 打的，启动时做**三重自校验**：

1. 内嵌 ASCII 清单 `path\0sha256\0`（3,220 项，覆盖 `app\**`、`vendor\**`、`runtime\**`）
2. 两处 UTF-16 固定摘要（文件偏移 434,191 / 436,935），存的是 `app\release.json` 的 sha256
3. `C:\ProgramData\M4CameraToolRuntime\<SID>\<release-sha256>\` 运行时快照目录

**只要 `app\` 里有一个文件被改过，exe 必然弹「软件完整性或运行目录检查未通过」。**
这不是文件坏了，也不是没解压完整——是设计如此。实测把三重全部同步成新值之后，它**仍然**拒启，
exe 里也没有任何 bypass 开关（只有 `NATIVE_ARGUMENT_OR_INTEGRITY_FAILED` 这个报错码）。

所以：**双击 `启动.cmd`**。

```bat
@echo off
setlocal
set "TOOL=%~dp0"
if "%TOOL:~-1%"=="\" set "TOOL=%TOOL:~0,-1%"

fltmc >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

cd /d "%TOOL%"
set "M4_TOOL_DATA_ROOT=%TOOL%\state"
set "PYTHONIOENCODING=utf-8"
start "" "%TOOL%\runtime\python\pythonw.exe" "%TOOL%\app\entry.py"
```

这 12 行做了三件 exe 原本替我们做的事：

| 动作 | 为什么必须有 |
|---|---|
| **UAC 自提权**（`fltmc` 探测 → `Start-Process -Verb RunAs`） | 工具要往「受信任的根证书」/「受信任的发布者」写证书、要 `pnputil` 装驱动；非管理员直接失败 |
| **`M4_TOOL_DATA_ROOT` 环境变量** | `app\workflow\driver_trust.ps1:160` 直接读它再 `GetFullPath`，**空字符串必然抛「路径的形式不合法」** |
| **用 pythonw 跑 `app\entry.py`** | 同一套代码、同样跑 3358 项完整性校验，只是绕开 exe 的硬编码清单 |

启动成功后窗口右上角显示 `1.03`，界面如下：

![工具主界面](../assets/tool-window.png)

---

## 4. 首次启动会做什么

不会碰相机。具体动作：

1. 在工具目录建 `state\`（会话、快照、缓存），**不含任何相机数据**
2. 校验 `app\release.json` 里 3,358 个文件的 sha256（任何一项不符会直接报错退出）
3. 检查 `C:\ProgramData\M4CameraTool\<SID>\` 的本机部署是否与当前软件一致；
   如果检测到旧版部署（比如以前装过 1.00 r3），会**拒绝覆盖**并提示
   `本机已有的驱动组件与当前软件不一致`。这时需要人工清掉旧部署（见 [04 常见问题](04-troubleshooting.md)）
4. 第一次点「写入补丁」时，会检查两张驱动签名证书是否已在受信任存储里；
   缺了就弹一次确认框要求你同意安装（`stores_added` 为空说明早就装过）

---

## 5. 本分发版改了什么

原版工具把 `appFw.so` 的 sha256 写死成单一值，而自定义 6.03 包里的 `appFw.so`
是**第三种身份**，于是被判定为"菜单布局身份已改变"而拒绝。

改造 = 把单一 sha 放宽成**三项白名单**：

| 大小 | SHA-256 | 来源 |
|---|---|---|
| 98,212,632 | `e7565081344ea1dfe4928bbda8d13f26114363b99c68e54a54fa3a50ca87dca2` | 自定义 6.03 包（主身份） |
| 98,212,632 | `1e1b9202eaa69198f20df03dbfdab2f103b206cc4ebcd2e7bd817e6a710018a2` | 官方 6.02 |
| 99,026,944 | `fcb052ef4c33040036db72eba21495441ab1019b968a625b9bc69f9f0bab6a97` | 工具作者自带的自定义构建 |

改到的文件：

```
app\menu_stock\layout.json     appFw.so 增加 accepted[] 白名单
app\menu_custom\layout.json    同上，主身份改为 e7565081…
app\menu_stock\dual_job.py     新增 APP_ACCEPTED，prepare()/validate() 改白名单判定
app\menu_custom\dual_job.py    同上
app\release.json               回填上面 4 个文件的新 sha256
```

**没有放宽的**：锚点字节（`40,219,316` 处 32 B）、补丁偏移（`40,219,336`）、
全局版本偏移（`134,261,208`）、超时与回读策略，全部仍按原样强校验。
两版 `appFw.so` 在这些位置逐字节相同，所以补丁逻辑不需要为它单独做分支。

---

## 6. 校验你的工具是不是完整

不想启动 GUI 也可以直接验。把下面存成 `verify.py`，用工具自带的 Python 跑：

```python
import sys, os
ROOT = r"C:\path\to\M4相机工具_1.03"          # ← 改成你的解压路径
sys.path[:0] = [ROOT] + [os.path.join(ROOT, p) for p in
    ('app', 'app/container', 'app/workflow', 'app/provider', 'app/reader',
     'app/ui', 'app/menu_stock', 'app/menu_custom', 'app/native',
     'vendor/python', 'vendor/squashfs', 'vendor/usb')]
from product_version import VERSION
import product_integrity
product_integrity.verify_release()
print('PASS', VERSION)
import menu_custom.dual_job as dj
print('accepted identities:', len(dj.APP_ACCEPTED))
```

```powershell
$T = "C:\path\to\M4相机工具_1.03"
& "$T\runtime\python\python.exe" .\verify.py
```

期望输出：

```
PASS 1.03
accepted identities: 3
```
