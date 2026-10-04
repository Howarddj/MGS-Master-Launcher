@echo off
setlocal EnableExtensions
cd /d "%~dp0"

REM ------------------------------------------------------------
REM Set to 1 to write a valid PE checksum into the EXEs after building.
REM Off by default: it did not reduce antivirus detections in testing.
REM ------------------------------------------------------------
set "FIX_CHECKSUM=0"

echo ============================================================
echo MGS RELEASE BUILD  (folder / one-dir)
echo ============================================================
echo.
echo This build deliberately avoids UPX and avoids collecting the
echo complete pygame/Pillow distributions.
echo.

REM ------------------------------------------------------------
REM Find Python. Prefers 3.13, then any Python 3 via the "py"
REM launcher, then plain "python".
REM ------------------------------------------------------------
set "PYCMD="

py -3.13 --version >nul 2>nul
if not errorlevel 1 set "PYCMD=py -3.13"

if not defined PYCMD (
    py -3 --version >nul 2>nul
    if not errorlevel 1 set "PYCMD=py -3"
)

if not defined PYCMD (
    python --version >nul 2>nul
    if not errorlevel 1 set "PYCMD=python"
)

if not defined PYCMD (
    echo ERROR: Python was not found on this PC.
    echo.
    echo Install Python 3.13 from https://www.python.org/downloads/
    echo During setup, tick "Add python.exe to PATH" and keep the
    echo "py launcher" option ticked, then run this file again.
    goto BUILD_FAIL
)

echo Using Python command: %PYCMD%
%PYCMD% --version

set "PYVER="
for /f "tokens=2" %%V in ('%PYCMD% --version 2^>^&1') do set "PYVER=%%V"
echo %PYVER% | findstr /b "3.13" >nul
if errorlevel 1 (
    echo.
    echo WARNING: This build is tested with Python 3.13.x but found %PYVER%.
    echo If pygame fails to install, install Python 3.13 and run again.
)
echo.

if not exist ".buildenv\Scripts\python.exe" (
    echo Creating isolated Python build environment...
    %PYCMD% -m venv .buildenv
    if errorlevel 1 goto BUILD_FAIL
)

call ".buildenv\Scripts\activate.bat"
if errorlevel 1 goto BUILD_FAIL

python -m pip install --upgrade pip
if errorlevel 1 goto BUILD_FAIL

python -m pip install -r requirements-build.txt
if errorlevel 1 goto BUILD_FAIL

echo.
echo Python / PyInstaller versions:
python --version
python -m PyInstaller --version

echo.
echo Cleaning previous release output...
if exist "build" rmdir /S /Q "build"
if exist "dist" rmdir /S /Q "dist"

REM ------------------------------------------------------------
REM Backgrounds: the spec file only bundles files that are inside
REM a "backgrounds" folder. If the PNGs are sitting next to this
REM .bat, copy them into that folder automatically.
REM ------------------------------------------------------------
if not exist "backgrounds" mkdir "backgrounds"
for %%F in (metal_gear metal_gear_2 mgs mgs2 mgs3 mgs4 peace_walker ghost_babel ground_zeroes phantom_pain) do (
    if not exist "backgrounds\%%F.png" if exist "%%F.png" copy /Y "%%F.png" "backgrounds\%%F.png" >nul
)

if not exist "backgrounds\mgs3.png" (
    echo WARNING: No background images found in the backgrounds folder.
    echo The launcher will still build, but it will not contain
    echo game backgrounds.
)

if not exist "controller_mappings.json" (
    echo WARNING: controller_mappings.json not found. A fresh database will
    echo be created beside the EXE after the first imported mapping.
)

echo.
echo Syntax checking application sources...
python -m py_compile MGS_Master_Launcher.py MGS_Controller_Mapper.py fix_pe_checksum.py
if errorlevel 1 goto BUILD_FAIL

echo.
echo ============================================================
echo BUILDING MASTER LAUNCHER
echo ============================================================
python -m PyInstaller --clean --noconfirm MGS_Master_Launcher.spec
if errorlevel 1 goto BUILD_FAIL

if not exist "dist\MGS Master Launcher\MGS Master Launcher.exe" (
    echo ERROR: Master Launcher EXE was not created.
    goto BUILD_FAIL
)

echo.
echo ============================================================
echo BUILDING CONTROLLER MAPPER
echo ============================================================
python -m PyInstaller --clean --noconfirm MGS_Controller_Mapper.spec
if errorlevel 1 goto BUILD_FAIL

if not exist "dist\MGS Controller Mapper\MGS Controller Mapper.exe" (
    echo ERROR: Controller Mapper EXE was not created.
    goto BUILD_FAIL
)

REM Optional PE checksum step. Must run BEFORE zipping and hashing.
if "%FIX_CHECKSUM%"=="1" call :FIX_CHECKSUMS

REM Keep the writable mapping database beside the Launcher EXE.
if exist "controller_mappings.json" copy /Y "controller_mappings.json" "dist\MGS Master Launcher\controller_mappings.json" >nul

copy /Y "README_RELEASE.txt" "dist\MGS Master Launcher\README_RELEASE.txt" >nul
copy /Y "README_RELEASE.txt" "dist\MGS Controller Mapper\README_RELEASE.txt" >nul

echo.
echo ============================================================
echo CREATING ZIP FILES
echo ============================================================
powershell -NoProfile -Command "Compress-Archive -Path 'dist\MGS Master Launcher' -DestinationPath 'dist\MGS_Master_Launcher.zip' -Force"
if errorlevel 1 goto BUILD_FAIL
powershell -NoProfile -Command "Compress-Archive -Path 'dist\MGS Controller Mapper' -DestinationPath 'dist\MGS_Controller_Mapper.zip' -Force"
if errorlevel 1 goto BUILD_FAIL

REM Produce hashes for Nexus Mods / release verification.
> "dist\SHA256SUMS.txt" echo MGS release SHA-256 hashes
>>"dist\SHA256SUMS.txt" echo.
call :HASH_FILE "dist\MGS Master Launcher\MGS Master Launcher.exe"
call :HASH_FILE "dist\MGS Controller Mapper\MGS Controller Mapper.exe"
call :HASH_FILE "dist\MGS_Master_Launcher.zip"
call :HASH_FILE "dist\MGS_Controller_Mapper.zip"

echo.
echo ============================================================
echo BUILD COMPLETE
echo ============================================================
echo.
echo dist\MGS_Master_Launcher.zip      (upload this)
echo dist\MGS_Controller_Mapper.zip     (upload this)
echo dist\SHA256SUMS.txt
echo.
echo For VirusTotal, scan the EXE inside each folder:
echo dist\MGS Master Launcher\MGS Master Launcher.exe
echo dist\MGS Controller Mapper\MGS Controller Mapper.exe

echo.
pause
exit /b 0

:FIX_CHECKSUMS
echo.
echo ============================================================
echo FIXING PE CHECKSUMS
echo ============================================================
python fix_pe_checksum.py "dist\MGS Master Launcher\MGS Master Launcher.exe" "dist\MGS Controller Mapper\MGS Controller Mapper.exe"
if errorlevel 1 (
    echo.
    echo WARNING: PE checksum step failed. See messages above.
)
exit /b 0

:HASH_FILE
for /f "skip=1 tokens=*" %%H in ('certutil -hashfile "%~1" SHA256') do (
    if not defined HASH_DONE (
        echo %~nx1  %%H>>"dist\SHA256SUMS.txt"
        set "HASH_DONE=1"
    )
)
set "HASH_DONE="
exit /b 0

:BUILD_FAIL
echo.
echo ============================================================
echo BUILD FAILED
echo ============================================================
echo.
pause
exit /b 1
