@echo off
:wait
tasklist /FI "PID eq 13284" | find "13284" >nul
if not errorlevel 1 (
    timeout /t 1 /nobreak >nul
    goto wait
)
move /y "D:\Python\YouTubeDownloader\dist\YouTubeDownloader.exe.new" "D:\Python\YouTubeDownloader\dist\YouTubeDownloader.exe"
start "" "D:\Python\YouTubeDownloader\dist\YouTubeDownloader.exe"
del "%~f0"
