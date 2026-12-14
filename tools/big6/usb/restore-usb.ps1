# Put the camera's normal USB drivers back on this PC.
#
# The BIG6 toolkit bound WinUSB to the A7 IV's mass-storage interface (054C:0DA5)
# and to its service-mode interface (054C:0336), because libusb cannot drive them
# otherwise. This removes those driver packages from the Windows driver store and
# lets Windows re-detect with its own in-box drivers (USBSTOR -> the camera shows
# up in Explorer as a normal USB drive again).

$ErrorActionPreference = 'Continue'

function Say($t)  { Write-Host $t }
function Ok($t)   { Write-Host $t -ForegroundColor Green }
function Warn($t) { Write-Host $t -ForegroundColor Yellow }

$ids = @('VID_054C&PID_0DA5', 'VID_054C&PID_0336')

Say ''
Say '=== 还原相机的普通 USB 驱动（USBSTOR / 恢复正常 U 盘） ==='
Say ''

$infDir = Join-Path $env:SystemRoot 'INF'
$targets = @()
foreach ($f in Get-ChildItem -Path $infDir -Filter 'oem*.inf' -ErrorAction SilentlyContinue) {
    $text = ''
    try { $text = [IO.File]::ReadAllText($f.FullName) } catch { continue }
    foreach ($id in $ids) {
        if ($text -match [regex]::Escape($id)) { $targets += $f; break }
    }
}

if (-not $targets) {
    Ok '没找到我们装的 WinUSB 驱动包（可能已经还原过了）。'
} else {
    foreach ($t in $targets) {
        Say ("删除驱动包 " + $t.Name + " ...")
        & pnputil.exe /delete-driver $t.Name /uninstall /force 2>&1 | ForEach-Object { '  ' + $_ }
    }
}

Say ''
Say '重新扫描硬件 ...'
& pnputil.exe /scan-devices 2>&1 | ForEach-Object { '  ' + $_ }
Start-Sleep -Seconds 3

Say ''
Say '当前相机设备：'
$found = $false
Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like '*VID_054C*' } | ForEach-Object {
    $found = $true
    $svc = ''
    try { $svc = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_Service' -ErrorAction Stop).Data } catch { }
    Say ("  {0,-8} {1,-10} {2,-22} {3}" -f $_.Status, $_.Class, ($svc + ' '), $_.InstanceId)
}
if (-not $found) { Warn '  没看到 Sony 设备：把相机拔下来再插一次。' }

Say ''
Say '完成。相机若还显示为 WinUSB（或资源管理器里没有相机），把 USB 线拔了重插一次即可。'
Say '注：这只影响这台电脑上的驱动绑定，不改相机本身。'
Say ''
exit 0
