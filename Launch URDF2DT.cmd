@echo off
cd /d "%~dp0"
rem The 1.0 app, if it has been built here (urdf2dt-desktop\BUILD.md); otherwise the old 0.4 app.
if exist "dist\URDF2DT\URDF2DT.exe" (
  start "URDF2DT" "%~dp0dist\URDF2DT\URDF2DT.exe" %*
  exit /b 0
)
if not exist "Windows Application\URDF2DT.exe" (
  echo The Windows application is missing. See START HERE.md.
  pause
  exit /b 1
)
start "URDF2DT" "%~dp0Windows Application\URDF2DT.exe" %*
