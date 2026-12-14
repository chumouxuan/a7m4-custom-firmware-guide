# BIG6 (Sony Big 6 Home Screen) for the A7 IV - USB launcher
#
# Sends Arcane Lantern's big6_v1 step to the camera over USB.
# It writes three bytes into the main processor's memory (appFw.so, im.elf process).
# RAM only: a cold boot (battery out for 10 seconds) restores stock. Flash is never touched.
#
# The step, its pinned library and the open gate test kit are Arcane Lantern's work:
#   https://github.com/ArcaneLantern   GPL-3.0-only with additional terms (see NOTICE)
# This wrapper (driver handling, checks, launcher) is ours. The kit itself is unmodified.

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Say($t)  { Write-Host $t }
function Ok($t)   { Write-Host $t -ForegroundColor Green }
function Warn($t) { Write-Host $t -ForegroundColor Yellow }
function Die($t)  { Write-Host $t -ForegroundColor Red; exit 2 }

# ---------------------------------------------------------------- locate the kit
$kitWin = Join-Path $here '..\al\a7iv-open-gate-test-main\windows'
if (-not (Test-Path (Join-Path $kitWin 'tools'))) {
    $probe = Get-ChildItem -Path $here, (Split-Path $here -Parent) -Directory -ErrorAction SilentlyContinue |
             Where-Object { Test-Path (Join-Path $_.FullName 'a7iv-open-gate-test-main\windows\tools') }
    if ($probe) { $kitWin = Join-Path $probe[0].FullName 'a7iv-open-gate-test-main\windows' }
}
$kitWin = [IO.Path]::GetFullPath($kitWin)

$py     = Join-Path $kitWin '.venv\Scripts\python.exe'
$kit    = Join-Path $kitWin 'tools\camera_tests\CT6_memory_read_check\open_gate_apply.py'
$lister = Join-Path $kitWin 'tools\camera_tests\CT1_usb_first_contact\ct1_stage2_service.py'
$libdir = Join-Path $kitWin '.venv\Lib\site-packages\libusb_package'
$drv    = Join-Path $here 'drivers'
$logDir = Join-Path $here 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

Say ''
Say '=============================================================='
Say ' Big 6 Home Screen on a movie custom key  (big6_v1, RAM only)'
Say ' based on the A7 IV open gate test kit by Arcane Lantern'
Say ' https://github.com/ArcaneLantern   GPL-3.0-only + NOTICE'
Say '=============================================================='
Say ''

if (-not (Test-Path $py))      { Die "找不到套件的 Python 环境：`n  $py`n请先运行 windows\setup.cmd，或把 a7iv-open-gate-test-main 放回 al\ 下。" }
if (-not (Test-Path $kit))     { Die "找不到 open_gate_apply.py：`n  $kit" }
if (-not (Test-Path $lister))  { Die "找不到相机检测脚本：`n  $lister" }
if (-not (Test-Path $libdir))  { Die "找不到 libusb：`n  $libdir" }
if (-not (Test-Path (Join-Path $drv 'ilce-7m4.inf'))) { Die "找不到驱动文件：$drv" }

# pyusb on Windows looks for libusb-1.0.dll on PATH; the kit's child process inherits it.
$env:PATH = $libdir + ';' + $env:PATH
$env:PYTHONIOENCODING = 'utf-8'

# ------------------------------------------------------------- driver plumbing
function Get-Cam([string]$hwid) {
    $d = Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue |
         Where-Object { $_.InstanceId -like ("USB\" + $hwid + "\*") } | Select-Object -First 1
    if (-not $d) { return [pscustomobject]@{ Present = $false; Service = $null; Instance = $null } }
    $svc = $null
    try { $svc = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_Service' -ErrorAction Stop).Data } catch { }
    [pscustomobject]@{ Present = $true; Service = $svc; Instance = $d.InstanceId }
}

function Ensure-Driver([string]$inf, [string]$hwid, [string]$label) {
    $cam = Get-Cam $hwid
    if ($cam.Present -and $cam.Service -eq 'WINUSB') { Ok "  $label 已经是 WinUSB 驱动"; return }
    Say "  给 $label 安装 WinUSB 驱动 ..."
    & pnputil.exe /add-driver $inf /install 2>&1 | ForEach-Object { '    ' + $_ }
    Start-Sleep -Milliseconds 700
    $cam = Get-Cam $hwid
    if ($cam.Present -and $cam.Service -eq 'WINUSB') { Ok "  $label -> WinUSB OK" }
    elseif (-not $cam.Present) { Say "  $label 现在不在线（已登记，等它出现时自动绑定）" }
    else { Warn "  $label 驱动状态：$($cam.Service)（若后面报 no libusb driver，再跑一次本脚本）" }
}

Say '[1/3] 检查 USB 驱动（相机 054C:0DA5 大容量存储 / 054C:0336 服务模式）'
Ensure-Driver (Join-Path $drv 'ilce-7m4.inf')     'VID_054C&PID_0DA5' '相机存储接口'
Ensure-Driver (Join-Path $drv 'ilce-7m4-svc.inf') 'VID_054C&PID_0336' '相机服务接口'
Say ''

# ------------------------------------------------------------------ camera now
Say '[2/3] 当前相机状态'
$listOut = & $py -I -B $lister --list 2>&1
$listOut | ForEach-Object { '  ' + $_ }
$state = ($listOut -join "`n")
if ($state -match 'libusb sees: 1 Sony mass-storage device') {
    Ok '  可以开始了：相机在大容量存储模式。'
} elseif ($state -match 'libusb sees: 0 Sony mass-storage.*1 Sony service device') {
    Warn '  相机现在已经在服务模式。请拔掉 USB 线、相机里把 USB 连接重新设为「大容量存储」、再插上。'
} else {
    Warn '  没看到相机的大容量存储接口。检查：相机开机、拨到拍照档、MENU > 网络 > USB > USB 连接 = 大容量存储、USB 线插在相机上。'
}
Say ''

# -------------------------------------------------------------------- run kit
Say '[3/3] 下发 Big 6（相机固件需为 6.02；套件会自己校验，不匹配就什么都不写）'
$answer = Read-Host '相机已在大容量存储并且插好？直接回车继续，输入 n 退出'
if ($answer -match '^\s*n') { Say '已取消。'; exit 3 }

$stamp  = Get-Date -Format 'yyyyMMdd-HHmmss'
$log    = Join-Path $logDir ("big6-$stamp.log")
$inFile = Join-Path $env:TEMP 'big6_stdin.txt'
"6.02`r`nYES`r`n" | Set-Content -Path $inFile -Encoding ASCII

Say ''
$cmdline = 'type "' + $inFile + '" | "' + $py + '" -u -I -B "' + $kit + '" --big6-only'
& cmd.exe /c $cmdline 2>&1 | Tee-Object -FilePath $log
$code = $LASTEXITCODE
Say ''
Say "日志：$log"

if ($code -ne 0) {
    Warn '没有完成。常见原因：'
    Warn '  - 相机不在大容量存储：拔线 -> 相机里设「大容量存储」-> 再插上，然后重跑本脚本'
    Warn '  - 服务接口没驱动（提示 no libusb driver）：再跑一次本脚本，第二次即可'
    Warn '  - 相机固件不是 6.02：套件会在写入前拒绝，相机不会有任何改变'
    exit $code
}

Ok '=============================================================='
Ok ' 完成：Big 6 已经写入相机内存（RAM only，掉电即恢复）'
Ok '=============================================================='
Say ''
Say '接下来在相机上：'
Say '  1. 拔掉 USB 线（不要关机、不要拔电池）'
Say '  2. MENU > 设置 > 自定义键，选「电影」那一栏，挑一个不是 C3 的键，功能设为 HOME'
Say '  3. 拨到电影模式，按这个键：弹出 Big 6 主画面（帧率/快门/ISO/白平衡/光圈/图片配置文件）'
Say '  4. 再按一次，或拨到拍照模式，退出'
Say ''
Warn '注意：C3 不要占用；拍照模式和 Direct Rec 下 Sony 会屏蔽它并给提示；电池取出 10 秒后恢复原样。'
Say ''
exit 0
