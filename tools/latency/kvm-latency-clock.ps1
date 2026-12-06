#Requires -Version 5.1
<#
.SYNOPSIS
  Millisecond wall clock on a Windows HDMI desktop for KVM delay comparison.

.DESCRIPTION
  Same job as the Linux kvm-latency-clock: the window goes out HDMI into the
  KVM; the console line (if you launched from PowerShell) is local.

  Default: fullscreen on the non-primary monitor (usually the HDMI to the KVM).
  Holds SetThreadExecutionState and a 15s mouse-move pulse so Windows does
  not idle-lock while measuring.

  Esc / Q / Ctrl-C quits. From SSH the GUI is started on the active
  console desktop; Esc on that keyboard (or -Stop over SSH) closes it.

.PARAMETER Windowed
  1280x720 window instead of fullscreen.

.PARAMETER NoGui
  Console timestamps only.

.PARAMETER AllowLock
  Do not inhibit sleep / display-off / idle lock.

.PARAMETER ListMonitors
  Print attached monitors and exit.

.PARAMETER Monitor
  1-based monitor index from -ListMonitors. Default: non-primary, else primary.

.PARAMETER PeriodMs
  UI refresh interval in milliseconds (default 16).

.PARAMETER Stop
  Kill a running clock (including one started on the console desktop).

.PARAMETER InDesktopSession
  Internal: already running on the interactive console session.

.EXAMPLE
  powershell -STA -ExecutionPolicy Bypass -File .\kvm-latency-clock.ps1

.EXAMPLE
  .\kvm-latency-clock.cmd -Monitor 2
#>
[CmdletBinding()]
param(
    [switch]$Windowed,
    [switch]$NoGui,
    [switch]$AllowLock,
    [switch]$ListMonitors,
    [switch]$Stop,
    [switch]$InDesktopSession,
    [int]$Monitor = -1,
    [int]$PeriodMs = 16
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-UnixMs {
    return [DateTimeOffset]::Now.ToUnixTimeMilliseconds()
}

function Get-ClockStamp {
    $now = Get-Date
    return '{0:HH:mm:ss}.{1:000}' -f $now, $now.Millisecond
}

function Write-TerminalLine {
    param([string]$Stamp, [int64]$UnixMs)
    if ([Console]::IsOutputRedirected) { return }
    try {
        [Console]::Write("`r{0}  unix_ms={1}   " -f $Stamp, $UnixMs)
    } catch {
    }
}

function Test-QuitKeyPress {
    try {
        if (-not [Console]::KeyAvailable) { return $false }
        $k = [Console]::ReadKey($true)
        return ($k.Key -eq [ConsoleKey]::Escape -or $k.Key -eq [ConsoleKey]::Q)
    } catch {
        return $false
    }
}

function Test-WindowQuitKey {
    param($KeyEvent)
    $key = $KeyEvent.Key
    if ($key -eq [System.Windows.Input.Key]::System) {
        $key = $KeyEvent.SystemKey
    }
    return ($key -eq [System.Windows.Input.Key]::Escape -or
            $key -eq [System.Windows.Input.Key]::Q)
}

function Get-ClockCommandLineFilter {
    return '*kvm-latency-clock.ps1*'
}

function Stop-LatencyClock {
    $filter = Get-ClockCommandLineFilter
    $killed = 0
    try {
        Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" |
            Where-Object {
                $_.ProcessId -ne $PID -and
                $_.CommandLine -and
                $_.CommandLine -like $filter
            } |
            ForEach-Object {
                Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
                $killed++
            }
    } catch {}
    try { Stop-ScheduledTask -TaskName 'OneKVMLatencyClock' -ErrorAction SilentlyContinue } catch {}
    Write-Output ("stopped {0} kvm-latency-clock process(es)" -f $killed)
}

function Get-ActiveConsoleSessionId {
    if (-not ('NativeSession' -as [type])) {
        Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class NativeSession {
    [DllImport("kernel32.dll")]
    public static extern uint WTSGetActiveConsoleSessionId();
}
'@
    }
    return [NativeSession]::WTSGetActiveConsoleSessionId()
}

function Get-ClockPassthroughArgs {
    $argsOut = @()
    if ($Windowed) { $argsOut += '-Windowed' }
    if ($NoGui) { $argsOut += '-NoGui' }
    if ($AllowLock) { $argsOut += '-AllowLock' }
    if ($Monitor -ge 1) { $argsOut += @('-Monitor', "$Monitor") }
    if ($PeriodMs -ne 16) { $argsOut += @('-PeriodMs', "$PeriodMs") }
    return $argsOut
}

function Enter-DesktopSession {
    if ($InDesktopSession -or $NoGui -or $ListMonitors -or $Stop) { return }
    $console = Get-ActiveConsoleSessionId
    if ($console -eq [uint32]::MaxValue) { return }
    $mine = [uint32](Get-Process -Id $PID).SessionId
    if ($mine -eq $console) { return }

    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    if (-not (Test-Path -LiteralPath $exe)) { $exe = 'powershell.exe' }
    $argParts = @(
        '-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass',
        '-File', $PSCommandPath, '-InDesktopSession'
    ) + @(Get-ClockPassthroughArgs)
    $argLine = ($argParts | ForEach-Object {
        if ($_ -match "[\s']") { "'{0}'" -f ($_ -replace "'", "''") } else { $_ }
    }) -join ' '

    Stop-LatencyClock | Out-Null
    try {
        $action = New-ScheduledTaskAction -Execute $exe -Argument $argLine
        $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
        $settings = New-ScheduledTaskSettingsSet `
            -AllowStartIfOnBatteries `
            -DontStopIfGoingOnBatteries `
            -ExecutionTimeLimit ([TimeSpan]::Zero) `
            -MultipleInstances IgnoreNew
        $trigger = New-ScheduledTaskTrigger -Once -At ((Get-Date).AddYears(1))
        Register-ScheduledTask -TaskName 'OneKVMLatencyClock' `
            -Action $action -Principal $principal -Settings $settings `
            -Trigger $trigger -Force | Out-Null
        Start-ScheduledTask -TaskName 'OneKVMLatencyClock'
    } catch {
        $tr = '"{0}" {1}' -f $exe, $argLine
        $null = schtasks.exe /Create /TN OneKVMLatencyClock /TR $tr /SC ONCE /ST 23:59 /F /IT /RL LIMITED
        if ($LASTEXITCODE -ne 0) { throw "failed to start console-desktop clock: $_" }
        $null = schtasks.exe /Run /TN OneKVMLatencyClock
        if ($LASTEXITCODE -ne 0) { throw "failed to run console-desktop clock" }
    }
    Write-Output 'started kvm-latency-clock on the console desktop (Esc/Q quits, or -Stop)'
    exit 0
}

function Ensure-Sta {
    if ([Threading.Thread]::CurrentThread.GetApartmentState() -eq 'STA') {
        return
    }
    $relaunch = @(
        '-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass',
        '-File', $PSCommandPath
    )
    if ($Windowed) { $relaunch += '-Windowed' }
    if ($NoGui) { $relaunch += '-NoGui' }
    if ($AllowLock) { $relaunch += '-AllowLock' }
    if ($ListMonitors) { $relaunch += '-ListMonitors' }
    if ($Stop) { $relaunch += '-Stop' }
    if ($InDesktopSession) { $relaunch += '-InDesktopSession' }
    if ($Monitor -ge 1) { $relaunch += @('-Monitor', "$Monitor") }
    if ($PeriodMs -ne 16) { $relaunch += @('-PeriodMs', "$PeriodMs") }
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    if (-not (Test-Path -LiteralPath $exe)) { $exe = 'powershell.exe' }
    $p = Start-Process -FilePath $exe -ArgumentList $relaunch -NoNewWindow -Wait -PassThru
    exit $p.ExitCode
}

function Get-NativeWakeType {
    if ('NativeWake' -as [type]) { return }
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class NativeWake {
    public const uint ES_CONTINUOUS = 0x80000000;
    public const uint ES_SYSTEM_REQUIRED = 0x00000001;
    public const uint ES_DISPLAY_REQUIRED = 0x00000002;
    public const uint MOUSEEVENTF_MOVE = 0x0001;
    public const uint SPI_GETSCREENSAVEACTIVE = 0x0010;
    public const uint SPI_SETSCREENSAVEACTIVE = 0x0011;

    [DllImport("kernel32.dll")]
    public static extern uint SetThreadExecutionState(uint esFlags);

    [DllImport("user32.dll")]
    public static extern void mouse_event(uint dwFlags, int dx, int dy, uint dwData, UIntPtr dwExtraInfo);

    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfo(uint uiAction, uint uiParam, IntPtr pvParam, uint fWinIni);

    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool SystemParametersInfo(uint uiAction, uint uiParam, ref int pvParam, uint fWinIni);

    public static void KeepAwake() {
        SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED);
    }

    public static void AllowSleep() {
        SetThreadExecutionState(ES_CONTINUOUS);
    }

    public static void PulseInput() {
        mouse_event(MOUSEEVENTF_MOVE, 1, 0, 0, UIntPtr.Zero);
        mouse_event(MOUSEEVENTF_MOVE, -1, 0, 0, UIntPtr.Zero);
    }

    public static bool GetScreenSaveActive() {
        int active = 0;
        if (!SystemParametersInfo(SPI_GETSCREENSAVEACTIVE, 0, ref active, 0)) {
            return true;
        }
        return active != 0;
    }

    public static void SetScreenSaveActive(bool active) {
        SystemParametersInfo(SPI_SETSCREENSAVEACTIVE, (uint)(active ? 1 : 0), IntPtr.Zero, 0);
    }
}
'@
}

function New-ScreenWake {
    param([bool]$Enabled)
    $state = @{
        Enabled = $Enabled
        HadScreensaver = $true
        ChangedScreensaver = $false
    }
    if (-not $Enabled) { return $state }
    Get-NativeWakeType
    [NativeWake]::KeepAwake()
    $state.HadScreensaver = [NativeWake]::GetScreenSaveActive()
    if ($state.HadScreensaver) {
        [NativeWake]::SetScreenSaveActive($false)
        $state.ChangedScreensaver = $true
    }
    [NativeWake]::PulseInput()
    return $state
}

function Update-ScreenWake {
    param($Wake)
    if (-not $Wake.Enabled) { return }
    [NativeWake]::KeepAwake()
    [NativeWake]::PulseInput()
}

function Close-ScreenWake {
    param($Wake)
    if (-not $Wake -or -not $Wake.Enabled) { return }
    $Wake.Enabled = $false
    if ($Wake.ChangedScreensaver) {
        [NativeWake]::SetScreenSaveActive($Wake.HadScreensaver)
    }
    [NativeWake]::AllowSleep()
}

function Get-TargetScreen {
    param([int]$Index)
    Add-Type -AssemblyName System.Windows.Forms
    $screens = @([System.Windows.Forms.Screen]::AllScreens)
    if ($Index -ge 1) {
        if ($Index -gt $screens.Length) {
            throw "Monitor $Index does not exist. Use -ListMonitors."
        }
        return $screens[$Index - 1]
    }
    foreach ($screen in $screens) {
        if (-not $screen.Primary) { return $screen }
    }
    return [System.Windows.Forms.Screen]::PrimaryScreen
}

function Show-MonitorList {
    Add-Type -AssemblyName System.Windows.Forms
    $i = 1
    foreach ($screen in @([System.Windows.Forms.Screen]::AllScreens)) {
        $role = if ($screen.Primary) { 'primary' } else { 'secondary' }
        $b = $screen.Bounds
        Write-Output ('{0}  {1}  {2}x{3}+{4}+{5}  {6}' -f `
            $i, $role, $b.Width, $b.Height, $b.X, $b.Y, $screen.DeviceName)
        $i++
    }
}

function Start-TerminalOnly {
    param([int]$PeriodMs, $Wake)
    $period = [Math]::Max($PeriodMs, 1) / 1000.0
    $pulseAt = [datetime]::UtcNow.AddSeconds(15)
    try {
        while ($true) {
            if (Test-QuitKeyPress) { break }
            $stamp = Get-ClockStamp
            Write-TerminalLine -Stamp $stamp -UnixMs (Get-UnixMs)
            if ([datetime]::UtcNow -ge $pulseAt) {
                Update-ScreenWake -Wake $Wake
                $pulseAt = [datetime]::UtcNow.AddSeconds(15)
            }
            Start-Sleep -Seconds $period
        }
    } finally {
        Write-Host ''
        Close-ScreenWake -Wake $Wake
    }
}

function Start-ClockGui {
    param(
        [int]$PeriodMs,
        [bool]$Windowed,
        $Screen,
        $Wake
    )

    Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase

    $xaml = @"
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation"
        xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="KVM latency clock"
        Background="#000000"
        WindowStyle="None"
        ResizeMode="NoResize"
        Topmost="True"
        ShowInTaskbar="False"
        WindowStartupLocation="Manual"
        Cursor="None"
        Focusable="True">
  <Grid>
    <StackPanel VerticalAlignment="Center" HorizontalAlignment="Center">
      <TextBlock x:Name="TimeLabel"
                 Foreground="#D7FF3C"
                 FontFamily="Consolas"
                 FontSize="110"
                 FontWeight="Bold"
                 HorizontalAlignment="Center"/>
      <TextBlock x:Name="MsLabel"
                 Foreground="#F4F7EA"
                 FontFamily="Consolas"
                 FontSize="48"
                 Margin="0,12,0,0"
                 HorizontalAlignment="Center"/>
      <TextBlock x:Name="HintLabel"
                 Foreground="#7A8470"
                 FontFamily="Segoe UI"
                 FontSize="18"
                 Margin="0,16,0,0"
                 HorizontalAlignment="Center"
                 Text="Esc 退出 · 本机终端是本机时间 · 这个窗口走 HDMI/KVM"/>
    </StackPanel>
  </Grid>
</Window>
"@

    $window = [Windows.Markup.XamlReader]::Parse($xaml)
    $timeLabel = $window.FindName('TimeLabel')
    $msLabel = $window.FindName('MsLabel')
    $hintLabel = $window.FindName('HintLabel')
    $bounds = $Screen.Bounds

    if ($Wake.Enabled) {
        $hintLabel.Text = 'Esc 退出 · 本机终端是本机时间 · 这个窗口走 HDMI/KVM · 已禁止锁屏'
    } else {
        $hintLabel.Text = 'Esc 退出 · 本机终端是本机时间 · 这个窗口走 HDMI/KVM'
    }

    $applyBounds = {
        $dipX = 1.0
        $dipY = 1.0
        $source = [System.Windows.PresentationSource]::FromVisual($window)
        if ($source -and $source.CompositionTarget) {
            $from = $source.CompositionTarget.TransformFromDevice
            $dipX = $from.M11
            $dipY = $from.M22
        }
        $window.Left = $bounds.X * $dipX
        $window.Top = $bounds.Y * $dipY
        if ($Windowed) {
            $window.Width = 1280
            $window.Height = 720
            $window.Cursor = [System.Windows.Input.Cursors]::Arrow
            $window.ShowInTaskbar = $true
            $window.ResizeMode = [System.Windows.ResizeMode]::CanResize
        } else {
            $window.Width = $bounds.Width * $dipX
            $window.Height = $bounds.Height * $dipY
        }
    }

    $window.Add_SourceInitialized($applyBounds)
    $quitWindow = {
        param($sender, $e)
        if (Test-WindowQuitKey $e) {
            $e.Handled = $true
            $window.Close()
        }
    }

    $window.Add_Loaded({
        & $applyBounds
        $window.Activate() | Out-Null
        $null = $window.Focus()
        try { [void][System.Windows.Input.Keyboard]::Focus($window) } catch {}
    })

    $window.Add_PreviewKeyDown($quitWindow)
    $window.Add_KeyDown($quitWindow)

    $window.Add_Closed({
        Close-ScreenWake -Wake $Wake
        try { [Console]::WriteLine() } catch {}
    })

    $tick = {
        if (Test-QuitKeyPress) {
            $window.Close()
            return
        }
        $stamp = Get-ClockStamp
        $unixMs = Get-UnixMs
        $timeLabel.Text = $stamp
        $msLabel.Text = "$unixMs"
        Write-TerminalLine -Stamp $stamp -UnixMs $unixMs
    }
    & $tick

    $uiTimer = New-Object System.Windows.Threading.DispatcherTimer
    $uiTimer.Interval = [TimeSpan]::FromMilliseconds([Math]::Max($PeriodMs, 8))
    $uiTimer.Add_Tick($tick)
    $uiTimer.Start()

    $pulseTimer = New-Object System.Windows.Threading.DispatcherTimer
    $pulseTimer.Interval = [TimeSpan]::FromSeconds(15)
    $pulseTimer.Add_Tick({ Update-ScreenWake -Wake $Wake })
    $pulseTimer.Start()

    $app = New-Object System.Windows.Application
    try {
        [void]$app.Run($window)
    } finally {
        $uiTimer.Stop()
        $pulseTimer.Stop()
        Close-ScreenWake -Wake $Wake
    }
}

Ensure-Sta

if ($Stop) {
    Stop-LatencyClock
    exit 0
}

if ($ListMonitors) {
    Show-MonitorList
    exit 0
}

Enter-DesktopSession

$wake = New-ScreenWake -Enabled:(-not $AllowLock)
try {
    if ($NoGui) {
        Start-TerminalOnly -PeriodMs $PeriodMs -Wake $wake
        exit 0
    }
    $screen = Get-TargetScreen -Index $Monitor
    Start-ClockGui -PeriodMs $PeriodMs -Windowed:$Windowed -Screen $screen -Wake $wake
} catch {
    Close-ScreenWake -Wake $wake
    Write-Error $_
    exit 1
}
