$ErrorActionPreference = 'Continue'
$Host.UI.RawUI.WindowTitle = 'BIG6 - Sony A7M4 大六项解锁'
chcp 65001 > $null 2>&1
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Cfg  = Join-Path $Root 'config.json'
$Py   = Join-Path $Root 'big6_patch.py'
$Libs = if ($env:BIG6_PYLIBS) { $env:BIG6_PYLIBS } else { Join-Path $Root 'pylibs' }

function Line { Write-Host ('-' * 66) -ForegroundColor DarkGray }
function Title($t) { Write-Host ''; Line; Write-Host "  $t" -ForegroundColor White; Line }

function Get-Python {
    foreach ($c in @('python', 'py')) {
        $p = Get-Command $c -ErrorAction SilentlyContinue
        if ($p) { return $p.Source }
    }
    foreach ($cand in @((Join-Path $env:LOCALAPPDATA 'Python\bin\python.exe'), (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'), 'C:\Python312\python.exe')) { if ($cand -and (Test-Path $cand)) { return $cand } }
    if (Test-Path $cand) { return $cand }
    return $null
}

function Load-Cfg {
    if (Test-Path $Cfg) {
        try { return (Get-Content $Cfg -Raw -Encoding UTF8 | ConvertFrom-Json) } catch { }
    }
    return [pscustomobject]@{ ip = ''; user = 'service'; password = '123456' }
}

function Save-Cfg($c) {
    ($c | ConvertTo-Json) | Set-Content -Path $Cfg -Encoding UTF8
}

function Run-Patch([string]$action, [switch]$yes) {
    $py = Get-Python
    if (-not $py) { Write-Host '找不到 python，请先安装 Python 3（勾选 Add to PATH）。' -ForegroundColor Red; return }
    $c = Load-Cfg
    $argv = @($Py, '--action', $action)
    if ($c.ip) { $argv += @('--ip', $c.ip) }
    if ($c.user) { $argv += @('--user', $c.user) }
    if ($c.password) { $argv += @('--password', $c.password) }
    if ($yes) { $argv += '--yes' }
    $env:PYTHONPATH = $Libs
    & $py @argv
    $env:PYTHONPATH = $null
}

function Get-LocalNet {
    $out = @()
    foreach ($a in [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($a.OperationalStatus -ne 'Up') { continue }
        if ($a.NetworkInterfaceType -eq 'Loopback') { continue }
        foreach ($u in $a.GetIPProperties().UnicastAddresses) {
            if ($u.Address.AddressFamily -eq 'InterNetwork') {
                $out += [pscustomobject]@{ Ip = $u.Address.ToString(); Mask = $u.IPv4Mask.ToString(); Nic = $a.Name }
            }
        }
    }
    return $out
}

function Test-Port([string]$ip, [int]$port, [int]$ms = 350) {
    $t = $null
    try {
        $t = New-Object System.Net.Sockets.TcpClient
        $iar = $t.BeginConnect($ip, $port, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne($ms, $false) -and $t.Connected) { return $true }
        return $false
    } catch { return $false } finally { if ($t) { try { $t.Close() } catch { } } }
}

function Invoke-NetDiag {
    Title '网络诊断：找相机'
    $nets = Get-LocalNet
    if (-not $nets) { Write-Host '没有可用的网卡。' -ForegroundColor Red; return }
    foreach ($n in $nets) { Write-Host ("  本机 {0,-16} 掩码 {1,-16} [{2}]" -f $n.Ip, $n.Mask, $n.If) }

    $sub = $null
    foreach ($n in $nets) { if ($n.Ip -like '192.168.*' -or $n.Ip -like '10.*' -or $n.Ip -like '172.*') { $sub = $n; break } }
    if (-not $sub) { $sub = $nets[0] }
    $oct = $sub.Ip.Split('.')
    $prefix = "$($oct[0]).$($oct[1]).$($oct[2])"

    Write-Host ''
    Write-Host "扫描 $prefix.1-254 的 SSH(22) / HTTP(80) / PTP(15740) ..." -ForegroundColor DarkGray
    $hits = @()
    for ($i = 1; $i -le 254; $i++) {
        $ip = "$prefix.$i"
        if ($ip -eq $sub.Ip) { continue }
        $p22 = Test-Port $ip 22 250
        if (-not $p22) { continue }
        $p80 = Test-Port $ip 80 150
        $p15740 = Test-Port $ip 15740 150
        $hits += [pscustomobject]@{ Ip = $ip; Port22 = $p22; Port80 = $p80; PTP = $p15740 }
        Write-Host ("  [+] {0,-15} 22=开" -f $ip) -ForegroundColor Green
    }
    if (-not $hits) {
        Write-Host ''
        Write-Host '没有找到开放 22 端口的主机。' -ForegroundColor Yellow
        Write-Host '请确认：相机已开机 + 已连到同一个 WiFi + 固件里的 sshd 是开着的。'
        Write-Host '也可以直接去路由器后台的「DHCP 客户端列表」里找 Sony 设备，把 IP 填进 5) 设置。'
        return
    }
    Write-Host ''
    Write-Host '以下是开放 22 的主机，按顺序试：' -ForegroundColor White
    $hits | Format-Table -AutoSize | Out-String | Write-Host
    $first = $hits[0].Ip
    Write-Host "是否把 $first 设为相机 IP？(y/n) " -NoNewline -ForegroundColor Yellow
    if ((Read-Host) -match '^[Yy]') {
        $c = Load-Cfg; $c.ip = $first; Save-Cfg $c
        Write-Host "已保存 IP = $first" -ForegroundColor Green
    }
}

function Show-Menu {
    $c = Load-Cfg
    Clear-Host
    Write-Host ''
    Write-Host '  ██████  BIG6   Sony A7M4  大六项解锁' -ForegroundColor Cyan
    Write-Host "  相机 IP : $($c.ip)    账号 : $($c.user)" -ForegroundColor DarkGray
    Write-Host ''
    Write-Host '  1) 检查相机状态（只读，安全）'
    Write-Host '  2) 写入 BIG6（解锁大六项，重启后生效）'
    Write-Host '  3) 还原官方（把三个字节改回 0）'
    Write-Host '  4) 网络诊断（自动扫同网段找相机）'
    Write-Host '  5) 设置 IP / 账号 / 密码'
    Write-Host '  6) 打开说明文档 README.md'
    Write-Host '  0) 退出'
    Write-Host ''
    Write-Host '  请选择: ' -NoNewline -ForegroundColor Yellow
}

function Edit-Cfg {
    $c = Load-Cfg
    $v = Read-Host "相机 IP（现在: $($c.ip)）"
    if ($v) { $c.ip = $v.Trim() }
    $v = Read-Host "账号（现在: $($c.user)，回车不变）"
    if ($v) { $c.user = $v.Trim() }
    $v = Read-Host "密码（现在: $($c.password)，回车不变）"
    if ($v) { $c.password = $v.Trim() }
    Save-Cfg $c
    Write-Host '已保存。' -ForegroundColor Green
    Start-Sleep -Milliseconds 800
}

while ($true) {
    Show-Menu
    $k = Read-Host
    switch ($k) {
        '1' { Run-Patch 'status'; Write-Host ''; Read-Host '按回车返回菜单' | Out-Null }
        '2' { Run-Patch 'apply'; Write-Host ''; Read-Host '按回车返回菜单' | Out-Null }
        '3' { Run-Patch 'revert'; Write-Host ''; Read-Host '按回车返回菜单' | Out-Null }
        '4' { Invoke-NetDiag; Write-Host ''; Read-Host '按回车返回菜单' | Out-Null }
        '5' { Edit-Cfg }
        '6' { $p = Join-Path $Root 'README.md'; if (Test-Path $p) { & notepad.exe $p } else { Write-Host 'README.md 不存在。' -ForegroundColor Yellow; Start-Sleep 1 } }
        '0' { return }
        default { }
    }
}
