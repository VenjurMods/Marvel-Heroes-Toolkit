# Marvel Heroes Toolkit v2.5.0

## MHServerEmu account database compatibility and interface overhaul

This update introduces support for the schema-7 account database format, a redesigned interface and improved safeguards for working with player account data.

### What's new

- Built-in database schema and multiple JSON account imports.
- Database merging with account previews, duplicate detection, and Skip or Replace options.
- Export selected player accounts to JSON.
- Staged writes, database integrity verification, and verified backups before confirmed replacement.
- File verification, account comparison and 50 synthetic diagnostics checks.
- Original toolkit icon and three selectable themes: Black, Red & Silver (default), Black & Gold, and Icon Match.
- Saved theme preferences and drag-and-drop file selection.

### Installation

Download the Windows x64 ZIP, extract it completely and launch `MarvelHeroesToolkit.exe`. Requires Windows 10 or 11 x64, .NET Framework 4.8 and Microsoft Edge WebView2 Runtime. Python is included. The launcher is unsigned.

Use offline copies of your databases and keep a complete backup. The toolkit writes standard schema 7; compatible older schemas 3–6 can be read with limitations. See [build and test notes](Development/BUILD-AND-TESTS.txt) for details. Individual JSON exports contain sensitive login data and do not include server-wide guild data or unresolved inventory records.

The toolkit remains free and open source under the MIT license.

Developed and maintained by **VenjurMods**.

Thank you to the Marvel Heroes community and the MHServerEmu development team.
