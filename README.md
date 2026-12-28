# Marvel Heroes Toolkit v2.5.0

An unofficial, offline Windows utility for managing Marvel Heroes account data with [MHServerEmu](https://github.com/Crypto137/MHServerEmu). Developed and maintained by **VenjurMods**.

[Releases and Windows downloads](https://github.com/VenjurMods/Marvel-Heroes-Toolkit/releases) · [What's new](RELEASE-NOTES.md) · [Full changelog](changelog.txt)

## What's new in v2.5.0

- Updated for the MHServerEmu schema-7 account database format, with the standard schema built in.
- Import one or multiple account JSON exports into a single SQLite database.
- Preview and merge accounts, handle duplicate identities with Skip or Replace, and save a new verified database.
- Export a selected player account as JSON.
- Verify databases and JSON files, compare account data, and run offline diagnostics.
- Staged writes, integrity checks and verified backups before confirmed replacement.
- Redesigned interface with drag-and-drop, the original toolkit icon, three selectable themes, and saved theme preferences.

## Installation

For the v2.5.0 Windows build, download `Marvel-Heroes-Toolkit-2.5.0-Windows-x64.zip` when it is available on the [Releases page](https://github.com/VenjurMods/Marvel-Heroes-Toolkit/releases). Extract the entire ZIP, then launch `MarvelHeroesToolkit.exe`.

Requirements:
- 64-bit Windows 10 or 11
- .NET Framework 4.8
- Microsoft Edge WebView2 Runtime

Python is bundled in the Windows package. The launcher is unsigned, so Windows may display a security prompt.

## Compatibility and safety

Use closed, consistent offline database copies and keep a full backup. The toolkit emits standard schema 7. Compatible older schemas 3–6 can be read, subject to the limitations in [build and test notes](Development/BUILD-AND-TESTS.txt). Unknown layouts are rejected. Custom indexes, triggers and views are not copied to new databases. Per-account JSON exports omit server-wide guild data and unresolved inventory records, and contain sensitive login data; keep them private.

## Source and testing

- [Runtime](Runtime/) contains the Python conversion engine and synthetic tests.
- [Development](Development/) contains the WinForms host, interface, embedded schema, icon and build instructions.
- [Build from source](Development/BUILD-FROM-SOURCE.md)

All 50 synthetic regression checks pass. The final release launcher was cross-built from the approved RC3 source; native Windows smoke testing of the final launcher is recommended.

## License and credits

Original toolkit and icon by VenjurMods. The toolkit source remains free and open source under the [MIT license](LICENSE). Separate license notices apply to third-party runtime components.

Thank you to the Marvel Heroes community and MHServerEmu development team. This is an unofficial, noncommercial fan utility. Marvel Heroes and associated marks belong to their respective owners; no endorsement or affiliation is implied.
