# ShowLocalTime

ShowLocalTime 1.0.0 displays PC local time in the HUD. SFSE registers the plugin as ShowLocalTime. The author is Rubix Engineering.

## Player requirements

| Requirement | Supported version |
| --- | --- |
| Starfield (Steam, Windows x64) | 1.16.244.0 |
| Starfield Script Extender (SFSE) | 0.2.21 |
| [Address Library for SFSE Plugins](https://www.nexusmods.com/starfield/mods/3256) | Database for 1.16.244.0, verified with All in one v22 |

Start Starfield through SFSE. ShowLocalTime needs `Data/SFSE/Plugins/versionlib-1-16-244-0.bin` to resolve the HUD functions. If the file is missing or its contents differ from the supported database, the plugin stops before registering the clock. The verified file has SHA-256 `299ea1b4da35b42e9bf1b8ed94fa980694a4dcbebfc7693201619c4c08fa49d8`. The “v5” text in the 1.0.0 diagnostic log is not a download version.

Edit ShowLocalTime.ini with Starfield closed. Players do not need Visual Studio, Python or the build tools.

## Package contents

Keep these three files together when deploying ShowLocalTime.

- `Data/SFSE/Plugins/ShowLocalTime.dll`
- `Data/SFSE/Plugins/ShowLocalTime.ini`
- `Data/Interface/ShowLocalTime100.swf`

The diagnostic log is `ShowLocalTime100.log`.

## Building from a clean checkout

Install Visual Studio 2026 with Desktop development with C++, MSVC v145 x64, the Windows SDK and Python 3.14 with python.exe on PATH. Only the Python standard library is used. Open ShowLocalTime.slnx and select x64. No game installation, personal initialization script, administrator rights or package manager is required to compile.

| Build Solution configuration | Result |
| --- | --- |
| Release | Builds the movie, INI, DLL and matching private PDB. Checks the DLL metadata and symbols. |
| Tests | Also runs native and movie tests with synthetic inputs, including rejection of an invalid database. |

Each build creates a fresh directory under build. The installable files are under stage/Data. Keep the PDB with the build that produced it. Set SLT_OUTPUT_ROOT before launching Visual Studio or set it in an ignored ShowLocalTime.local.props file to redirect output. The console prints the actual directory.

### Command line

Run the following from the repository root in Windows PowerShell. A normal shell uses the Visual Studio Installer's vswhere and VsDevCmd to find the x64 tools. An initialized x64 developer prompt also works.

```powershell
powershell.exe -NoProfile -File .\Build.ps1
powershell.exe -NoProfile -File .\Build.ps1 -TestsOnly
powershell.exe -NoProfile -File .\Build.ps1 -Package
powershell.exe -NoProfile -File .\Build.ps1 -TestsOnly -GameRoot '<absolute path to the Starfield installation>'
```

Packaging requires 7z.exe on PATH or an explicit -SevenZip path. It extracts the archive, compares each file and tests the extracted payload. No command installs the mod or launches the game.

The optional -GameRoot check reads the installed executable, SFSE files and Address Library and verifies their expected hashes. It enables the real database acceptance and fault tests. It can also be combined with -Package. Without it the build makes no claim about the installed runtime. The DLL always enforces its own compatibility checks in game. Confirm visibility and timekeeping in gameplay separately.

### Reproducing 1.0.0

The reference build used MSVC 14.52.37025, Windows SDK 10.0.26100.0, Python 3.14.11 and 7-Zip 24.08 x64. Compare the archive SHA-256 to LICENSE.txt. Run the following with two extracted package roots, each containing Data, for an exact file comparison.

```powershell
python -B tests/verify_portability.py --baseline "reference" --candidate "candidate"
```

The private PDB can differ across build directories. Its GUID and age must match the DLL. The release does not include the PDB.

## License

[ShowLocalTime Source-Available Noncommercial License](LICENSE.txt)

You may build, modify and extend ShowLocalTime privately for free and submit patches to the official project. Do not sell it, put it behind a paywall or use it in a mod or collection earning Nexus Mods Donation Points. Reposting source, builds or modified versions elsewhere requires prior written permission, subject to the existing rights in the license. Please link to the official project instead.
