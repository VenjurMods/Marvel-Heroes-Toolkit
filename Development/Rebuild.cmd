@echo off
setlocal
cd /d "%~dp0"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" exit /b 1
"%CSC%" /nologo /codepage:65001 /platform:x64 /target:winexe /optimize+ /win32icon:marvel_toolkit.ico /win32manifest:app.manifest /resource:app.html,app.html /r:System.Web.Extensions.dll /r:..\Microsoft.Web.WebView2.Core.dll /r:..\Microsoft.Web.WebView2.WinForms.dll /out:..\MarvelHeroesToolkit-Rebuilt.exe /r:System.dll /r:System.Core.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll Toolkit.cs ThemeStore.cs
if errorlevel 1 exit /b 1
cd ..\Runtime
python.exe -I -B -X utf8 -m marvel_heroes_gui selftest
if errorlevel 1 exit /b 1
python.exe -I -B -X utf8 -m unittest -v test_toolkit test_rc2
