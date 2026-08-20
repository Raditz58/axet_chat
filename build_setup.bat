@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================
echo   aXet Chat - Kurulum Paketi Olusturuluyor
echo ============================================

echo.
echo [1/4] Bagimliliklar kuruluyor...
python -m pip install -r requirements.txt
python -m pip install pyinstaller

echo.
echo [2/4] EXE derleniyor (PyInstaller)...
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build
python -m PyInstaller --noconsole --onefile --name AxetChat main.py
if not exist "dist\AxetChat.exe" (
    echo.
    echo HATA: dist\AxetChat.exe olusmadi. Yukaridaki PyInstaller ciktisina bakin.
    pause
    exit /b 1
)

echo.
echo [3/4] Inno Setup derleyici (ISCC.exe) araniyor...
set "ISCC="
set "LOCAL_ISCC=%LOCALAPPDATA%\InnoSetup6\ISCC.exe"
for %%P in (
    "%LOCAL_ISCC%"
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    "C:\Program Files\Inno Setup 6\ISCC.exe"
) do (
    if exist %%P set "ISCC=%%~P"
)

if not defined ISCC (
    echo Inno Setup bulunamadi, indiriliyor ve sessizce kuruluyor...
    set "ISS_INSTALLER=%TEMP%\innosetup-installer.exe"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://github.com/jrsoftware/issrc/releases/download/is-7_1_0/innosetup-7.1.0-x64.exe' -OutFile '%ISS_INSTALLER%'"
    if not exist "%ISS_INSTALLER%" (
        echo HATA: Inno Setup indirilemedi. Manuel kurun: https://jrsoftware.org/isdl.php
        pause
        exit /b 1
    )
    REM Yonetici hakki gerektirmeyen, kullaniciya ozel kurulum (Program Files'a yazma ihtiyaci yok)
    "%ISS_INSTALLER%" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CURRENTUSER "/DIR=%LOCALAPPDATA%\InnoSetup6"
    if exist "%LOCAL_ISCC%" set "ISCC=%LOCAL_ISCC%"
)

if not defined ISCC (
    echo HATA: Inno Setup kurulumu sonrasi ISCC.exe bulunamadi.
    echo Manuel kurun: https://jrsoftware.org/isdl.php ve build_setup.bat'i tekrar calistirin.
    pause
    exit /b 1
)

echo.
echo [4/4] Kurulum paketi (Setup.exe) derleniyor...
if exist Output rmdir /s /q Output
"%ISCC%" installer.iss
if not exist "Output\AxetChatSetup.exe" (
    echo HATA: Kurulum paketi olusturulamadi.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   BASARILI: Output\AxetChatSetup.exe
echo   Bu dosyayi kullanicilara dagitabilirsiniz.
echo   Calistirinca masaustune kisayol ekler.
echo ============================================
pause
