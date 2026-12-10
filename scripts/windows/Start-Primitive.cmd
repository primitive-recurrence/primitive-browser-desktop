@echo off
setlocal
set "PRIMITIVE_PREVIEW_PROFILE=%LOCALAPPDATA%\Primitive\ZenPreview\Profile"
if not exist "%PRIMITIVE_PREVIEW_PROFILE%" mkdir "%PRIMITIVE_PREVIEW_PROFILE%"
if not exist "%PRIMITIVE_PREVIEW_PROFILE%" exit /b 1
start "" "%~dp0zen\zen.exe" -no-remote -profile "%PRIMITIVE_PREVIEW_PROFILE%"
