
@echo off
setlocal EnableExtensions
title Automatic Python and Libraries Installer

cd /d "%~dp0"

set "LOG=%~dp0python_install_log.txt"
set "PYEXE="
set "PYTAG="
set "PYVER="
set "PYLAUNCH="
set "WINBUILD="
set "ARCH=amd64"

echo ========================================================== > "%LOG%"
echo Started: %DATE% %TIME% >> "%LOG%"

REM ==========================================================
REM DETECT WINDOWS USING BUILD NUMBER
REM ==========================================================

for /f "tokens=3" %%A in ('reg query "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion" /v CurrentBuildNumber 2^>nul ^| find /i "CurrentBuildNumber"') do set "WINBUILD=%%A"

if not defined WINBUILD (
    echo ERROR: Windows version detection failed.
    echo Detection failed. >> "%LOG%"
    pause
    exit /b 1
)

echo Windows Build: %WINBUILD%
echo Windows Build: %WINBUILD% >> "%LOG%"

if %WINBUILD% LSS 9200 goto WINDOWS7
if %WINBUILD% EQU 9200 goto WINDOWS8
if %WINBUILD% EQU 9600 goto WINDOWS81
if %WINBUILD% LSS 22000 goto WINDOWS10
goto WINDOWS11

REM ==========================================================
REM WINDOWS 7
REM ==========================================================

:WINDOWS7

echo Windows 7 is not supported.
echo Windows 7 is not supported. >> "%LOG%"

powershell -NoProfile -Command "Add-Type -AssemblyName PresentationFramework; [System.Windows.MessageBox]::Show('This software does not work on Windows 7.','Unsupported Windows','OK','Warning')" 2>nul

pause
exit /b 0

REM ==========================================================
REM WINDOWS 8
REM ==========================================================

:WINDOWS8

set "PYVER=3.8.10"
set "PYTAG=38"
set "PYLAUNCH=3.8"
set "PYURL=https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe"
set "PIP_OLD=1"

goto SELECT_ARCH

REM ==========================================================
REM WINDOWS 8.1
REM ==========================================================

:WINDOWS81

set "PYVER=3.12.10"
set "PYTAG=312"
set "PYLAUNCH=3.12"
set "PYURL=https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"

goto SELECT_ARCH

REM ==========================================================
REM WINDOWS 10
REM ==========================================================

:WINDOWS10

set "PYVER=3.14.6"
set "PYTAG=314"
set "PYLAUNCH=3.14"
set "PYURL=https://www.python.org/ftp/python/3.14.6/python-3.14.6-amd64.exe"

goto SELECT_ARCH

REM ==========================================================
REM WINDOWS 11
REM ==========================================================

:WINDOWS11

set "PYVER=3.14.6"
set "PYTAG=314"
set "PYLAUNCH=3.14"
set "PYURL=https://www.python.org/ftp/python/3.14.6/python-3.14.6-amd64.exe"

goto SELECT_ARCH

REM ==========================================================
REM CHECK SYSTEM ARCHITECTURE
REM ==========================================================

:SELECT_ARCH

if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "ARCH=arm64"

if /i "%PROCESSOR_ARCHITECTURE%"=="x86" if not defined PROCESSOR_ARCHITEW6432 set "ARCH=win32"

if "%ARCH%"=="win32" (
    if "%PYTAG%"=="38" set "PYURL=https://www.python.org/ftp/python/3.8.10/python-3.8.10.exe"
    if "%PYTAG%"=="312" set "PYURL=https://www.python.org/ftp/python/3.12.10/python-3.12.10.exe"

    if "%PYTAG%"=="314" (
        echo Python 3.14.6 32-bit installer is not supported by this script.
        echo Please use a supported 64-bit Windows system or a compatible Python version.
        echo 32-bit Python 3.14 is not configured. >> "%LOG%"
        pause
        exit /b 1
    )
)

if "%ARCH%"=="arm64" (
    set "PYURL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-arm64.exe"
)

echo.
echo Windows Architecture: %ARCH%
echo Selected Python: %PYVER%

echo Architecture: %ARCH% >> "%LOG%"
echo Python: %PYVER% >> "%LOG%"


REM ==========================================================
REM CHECK IF PYTHON IS ALREADY INSTALLED
REM ==========================================================

echo.
echo Checking existing Python installation...

REM First check Python Launcher
where py >nul 2>&1

if not errorlevel 1 (
    py -3 --version >nul 2>&1

    if not errorlevel 1 (
        set "PYEXE=py -3"
        echo Existing Python found using Python Launcher.
        goto PYTHON_FOUND
    )
)

REM Check Python command
where python >nul 2>&1

if not errorlevel 1 (
    python -c "import sys; exit(0 if sys.version_info.major == 3 else 1)" >nul 2>&1

    if not errorlevel 1 (
        set "PYEXE=python"
        echo Existing Python found.
        goto PYTHON_FOUND
    )
)

echo Python is not installed.
echo Installing new Python %PYVER%...

REM Continue with Python download and installation.


REM ==========================================================
REM DOWNLOAD PYTHON
REM ==========================================================

set "INSTALLER=%TEMP%\python-%PYVER%-installer.exe"

echo.
echo Downloading Python %PYVER% ...

echo Download URL: %PYURL% >> "%LOG%"

powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -Uri '%PYURL%' -OutFile '%INSTALLER%' -UseBasicParsing; exit 0 } catch { Write-Error $_; exit 1 }" >> "%LOG%" 2>&1

if errorlevel 1 (
    echo ERROR: Python download failed.
    echo Download failed. >> "%LOG%"
    pause
    exit /b 1
)

if not exist "%INSTALLER%" (
    echo ERROR: Installer file not found.
    pause
    exit /b 1
)

REM ==========================================================
REM INSTALL PYTHON
REM ==========================================================

echo.
echo Installing Python %PYVER% ...

"%INSTALLER%" /quiet InstallAllUsers=1 PrependPath=1 Include_test=0 Include_launcher=1

if errorlevel 1 (
    echo ERROR: Python installation failed.
    echo Installation failed. >> "%LOG%"
    pause
    exit /b 1
)

REM ==========================================================
REM FIND PYTHON EXECUTABLE
REM ==========================================================

if "%ARCH%"=="amd64" set "PYEXE=%ProgramFiles%\Python%PYTAG%\python.exe"

if "%ARCH%"=="win32" set "PYEXE=%ProgramFiles(x86)%\Python%PYTAG%\python.exe"

if "%ARCH%"=="arm64" set "PYEXE=%ProgramFiles%\Python%PYTAG%\python.exe"

if exist "%PYEXE%" goto PYTHON_FOUND

REM IMPORTANT: Clear invalid path before using launcher.

set "PYEXE="

where py >nul 2>&1

if errorlevel 1 (
    echo ERROR: Python executable not found.
    echo Python executable not found. >> "%LOG%"
    pause
    exit /b 1
)

set "PYEXE=py -%PYLAUNCH%"

:PYTHON_FOUND

echo.
echo Python executable: %PYEXE%

%PYEXE% --version

if errorlevel 1 (
    echo ERROR: Python is not working.
    pause
    exit /b 1
)

REM ==========================================================
REM PREPARE PIP
REM ==========================================================

echo.
echo Preparing pip...

%PYEXE% -m ensurepip --upgrade >> "%LOG%" 2>&1

if "%PIP_OLD%"=="1" (
    %PYEXE% -m pip install --upgrade "pip<25.1" >> "%LOG%" 2>&1
) else (
    %PYEXE% -m pip install --upgrade pip >> "%LOG%" 2>&1
)

REM ==========================================================
REM CHECK BUILT-IN MODULES
REM ==========================================================

echo.
echo Checking built-in Python modules...

%PYEXE% -c "import tkinter, tkinter.colorchooser, wave, functools; from functools import lru_cache; print('Built-in modules OK')" >> "%LOG%" 2>&1

if errorlevel 1 (
    echo WARNING: Built-in module check failed.
    echo Check Tkinter installation.
    echo Built-in module check failed. >> "%LOG%"
) else (
    echo Built-in modules OK.
)

REM ==========================================================
REM INSTALL THIRD-PARTY LIBRARIES
REM ==========================================================

echo.
echo Installing Python libraries...

call :INSTALL_PACKAGE gamepy
call :INSTALL_PACKAGE python-docx
call :INSTALL_PACKAGE openpyxl
call :INSTALL_PACKAGE PyMuPDF
call :INSTALL_PACKAGE google-api-python-client
call :INSTALL_PACKAGE google-auth-httplib2
call :INSTALL_PACKAGE google-auth-oauthlib
call :INSTALL_PACKAGE psutil
call :INSTALL_PACKAGE faster-whisper
call :INSTALL_PACKAGE argostranslate
call :INSTALL_PACKAGE pyttsx3
call :INSTALL_PACKAGE beautifulsoup4
call :INSTALL_PACKAGE exception
call :INSTALL_PACKAGE yt-dlp
call :INSTALL_PACKAGE python-vlc
call :INSTALL_PACKAGE pypdf
call :INSTALL_PACKAGE Pillow
call :INSTALL_PACKAGE pyserial

REM ==========================================================
REM FINISHED
REM ==========================================================

echo.
echo ==========================================================
echo INSTALLATION FINISHED
echo ==========================================================
echo Windows Build: %WINBUILD%
echo Python Version: %PYVER%
echo Log File: %LOG%
echo ==========================================================

echo Finished: %DATE% %TIME% >> "%LOG%"

pause
exit /b 0

REM ==========================================================
REM PACKAGE INSTALL FUNCTION
REM ==========================================================

:INSTALL_PACKAGE

echo.
echo Installing %~1 ...

echo [PACKAGE] %~1 >> "%LOG%"

%PYEXE% -m pip install "%~1" >> "%LOG%" 2>&1

if errorlevel 1 (
    echo FAILED: %~1
    echo [FAILED] %~1 >> "%LOG%"
) else (
    echo SUCCESS: %~1
    echo [SUCCESS] %~1 >> "%LOG%"
)

exit /b 0
