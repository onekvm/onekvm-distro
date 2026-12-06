@echo off
setlocal
rem Fullscreen millisecond clock for the Windows HDMI source (KVM latency).
rem Double-click, or: kvm-latency-clock.cmd -Monitor 2
rem Esc / Q quits. From SSH: kvm-latency-clock.cmd -Stop
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0kvm-latency-clock.ps1" %*
endlocal
