# 04 · 常见问题

按"你看到的报错"排的。左边是原文，右边是原因和解法。

---

## 启动阶段

### `软件完整性或运行目录检查未通过。请重新完整解压可信安装包后重试。`

**你双击了 `M4相机工具.exe`。**

exe 内置 3,220 项哈希清单 + 两处固定摘要 + ProgramData 快照三重校验，
`app\` 里只要改过一个文件它就必然拒启，改不回来（这是设计，不是坏了）。

👉 改用 **`启动.cmd`**。

### `发布清单已改变，请重新完整解压。`

同样是 exe 的另一条校验链（`app\release.json` 的固定摘要）。

👉 改用 `启动.cmd`。

### 双击 `启动.cmd` 没反应 / 闪一下就没了

两种可能：

1. **UAC 弹窗被忽略了** —— 脚本在提权那一步就退出了。重新双击，注意看任务栏有没有闪烁的盾牌图标。
2. **`state\` 目录被占用** —— 关掉所有残留的 `pythonw.exe`：

   ```powershell
   Get-Process pythonw | Where-Object { $_.Path -like '*M4相机工具*' } | Stop-Process -Force
   ```

### `本机已有的驱动组件与当前软件不一致，已停止覆盖，请保留运行记录。`

工具在 `C:\ProgramData\M4CameraTool\<SID>\` 发现了**旧版部署**（典型是以前装过 1.00 r3）。

旧部署里有 `camera_driver_native.dll`，新版换成了 `camera_storage.ps1`，两者不能共存。
工具故意不覆盖，是保护措施——它怕把你原来的驱动状态搞乱。

👉 处理：

```powershell
$sid = (New-Object Security.Principal.WindowsIdentity).User.Value
$p = "C:\ProgramData\M4CameraTool\$sid"

# 1) 先备份
Copy-Item $p "C:\backup-M4CameraTool-$sid" -Recurse

# 2) 注销旧任务
schtasks /delete /tn "\M4CameraTool\$sid\Restore"  /f
schtasks /delete /tn "\M4CameraTool\$sid\SelfTest" /f
schtasks /delete /tn "\M4CameraTool\$sid\StageBind" /f
#    （用 PowerShell 的 Get-ScheduledTask 时，任务路径结尾才必须带反斜杠：
#      Get-ScheduledTask -TaskPath "\M4CameraTool\$sid\"）

# 3) 挪走旧部署
Rename-Item $p "${p}_stale_$(Get-Date -Format yyyyMMdd)"
```

然后重新双击 `启动.cmd`，工具会重新走一次 `enroll`。

---

## 打补丁阶段

### `driver_trust.ps1 : 使用"1"个参数调用"GetFullPath"时发生异常:"路径的形式不合法。"`

**原因**：`M4_TOOL_DATA_ROOT` 环境变量是空的。

细节：`app\data_paths.py` 在环境变量缺失时会回落到 `<工具目录>\state`，所以 Python 侧一切正常；
但 `app\workflow\driver_trust.ps1:160` **直接**读这个变量再 `GetFullPath`，空字符串必定抛异常。

**为什么用 exe 启动就没这问题**：exe 会自动把变量塞给子进程；用 python 入口不会。

👉 解法：用本仓库分发的 `启动.cmd`（里面已经 `set "M4_TOOL_DATA_ROOT=%TOOL%\state"`）。
如果你用的是自己写的启动脚本，把这一行补上。

### `Administrator authorization is required.` / 驱动装不上

**原因**：没提权。

👉 `启动.cmd` 已经带 `fltmc` 探测 + `Start-Process -Verb RunAs` 自提权；
如果 UAC 点了「否」，一定失败。

### `Connect one normal camera before preparing its driver.`

**原因**：工具要求**恰好一台** `USB\VID_054C&PID_0DA5` 在场，且**不能有** `PID_0336`（服务模式）设备。

👉 检查：

```powershell
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\VID_054C*' } |
  Select-Object Status,FriendlyName,InstanceId
```

- 一台都没有 → 相机没连上、或休眠掉线，重新插拔 / 半按快门唤醒
- 出现两台 → 拔掉多余设备
- 出现 `PID_0336` → 相机停在服务模式，断电重启

### `Driver preparation requires the current storage connection.`

**原因**：相机既不是 `USBSTOR`+`usbstor.inf`，也不是工具认可的 WinUSB（`oem*.inf` 且哈希 `501B7C68…`）。

👉 先在工具里点「恢复普通 USB」，回到存储模式再试。

### 卡在 "相机 USB 驱动准备未完成" 且日志里 `[Errno 2] Entity not found`

**原因**：WinUSB 刚绑定，系统还处于 pending reboot 状态，控制传输全部失败（errno 2 / -5）。

👉 **重启一次电脑**，然后重试。（这是实测最有效的一条，别折腾别的）

### `读取器完整性校验通过` 之后立刻失败

p1 分区的读取本身成功了（25,100,288 B / 766 块 ×2 次），失败在后面的身份探测环节。
先按上一条重启再试；仍失败就看 `state\sessions\<id>\ui\tasks\<id>\receipt.json` 里的 traceback。

---

## 刷机阶段

### 相机说「已是最新版本」，不让我刷

**原因**：包内版本 6.02 == 机内版本 6.02，版本门判定无需更新。

👉 补丁已经把版本门打掉了（`version_policy: consistent_runtime_encodings`），
通常允许同版本重刷；如果还是拒绝，把包头版本改成 6.03 或 6.04 再封装一次
（改法见 [01 文档第 2 节](01-firmware-package.md#2-版本号是怎么改的)，全流只动 7 个字节）。

### 相机说「无法更新」/「文件已损坏」

按顺序排查：

1. 卡根的文件名**必须**是 `BODYDATA.DAT`（不是 `.DAT` 的双扩展名、不是 `BODYDATA_6.02.DAT`）
2. 哈希对不上 → 文件被截断或改坏了，重新拷
3. 验签补丁没打上 → 回阶段 1 重做
4. 卡槽 1 而不是卡槽 2；卡是 FAT32/exFAT 都行，但**不要**用 NTFS

### 刷到一半断电了

**别慌，也别马上反复重启。** 先接上电源等 15 分钟，很多时候它自己会走完或者回滚。
真的不动了再长按电源 10 秒强制关机，然后重刷。

如果开机只亮灯、屏幕全黑 → 进 [03 文档"出事了怎么办"](03-flash-workflow.md#出事了怎么办) 第 3 条。

---

## SSH 阶段

### `ssh: connect to host ... port 22: Connection refused`

- 相机没联网（菜单里看 Wi-Fi 状态）
- 或者刷的是官方包，没有 SSH

### `Permission denied (publickey,password)`

密码是 `123456`，用户名 `service`。注意不是 `root`。
如果你的终端拿旧 known_hosts 匹配，先 `ssh-keygen -R <相机IP>`。

### 连上了但不是 root

`/ssh/ssh_name_password` 里定义的 uid 是 0。如果 `id` 显示不是 root，
说明你连的不是这套固件的 SSH——检查是不是刷错包了。

---

## 想彻底放弃

```powershell
# 1) 相机回官方固件（工具「恢复普通 USB」→ 刷官方 6.02 包）
# 2) 卸载工具
#    删掉工具目录即可，state\ 是它自己建的
# 3) 清掉 ProgramData 部署
$sid = (New-Object Security.Principal.WindowsIdentity).User.Value
Remove-Item "C:\ProgramData\M4CameraTool\$sid" -Recurse -Force
Remove-Item "C:\ProgramData\M4CameraToolRuntime\$sid" -Recurse -Force
# 4) 删掉两张驱动证书（可选，装过就会一直在）
#    certlm.msc → 受信任的根证书 / 受信任的发布者 → 删除 libwdi 相关项
```
