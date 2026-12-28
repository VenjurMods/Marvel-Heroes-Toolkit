# Build from source

Use Windows x64 with .NET Framework 4.8 and its C# compiler, plus the
Microsoft Edge WebView2 Runtime for running the finished app.

Retrieve the official CPython 3.14.11 Windows x64 embeddable ZIP
(https://www.python.org/downloads/release/python-31411/). Its expected
SHA-256 is 52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964.
Extract it into Runtime alongside the Python source and its own LICENSE.txt.

Download the Microsoft.Web.WebView2 SDK version 1.0.3537.50 from
https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3537.50.
Extract Microsoft.Web.WebView2.Core.dll and Microsoft.Web.WebView2.WinForms.dll
from the net462 library directory, and WebView2Loader.dll for win-x64.
Place these three files in the repository root. Retain the SDK license notice.

Run Development/Rebuild.cmd. It creates MarvelHeroesToolkit-Rebuilt.exe in
the root and runs the 50 synthetic tests. The Python runtime and WebView2
SDK libraries must remain beside the built launcher as described.
The Windows rebuild script was inherited from RC3 and still requires
execution on a Windows machine. The provided release binary was compiled
using Roslyn with .NET Framework 4.8 reference assemblies.
