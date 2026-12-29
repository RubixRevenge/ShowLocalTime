# ShowLocalTime

ShowLocalTime 1.0.0 displays PC local time in the HUD. SFSE registers the plugin as ShowLocalTime. The author is Rubix Engineering.

## Switching from Rubix Clock

Close Starfield and disable the old mod before deploying this one. The two DLLs have distinct filenames and could both load. Keep a copy of any custom settings and transfer the values to ShowLocalTime.ini. The setting names and defaults are unchanged. The new plugin does not read the old INI.

The package contains Data/SFSE/Plugins/ShowLocalTime.dll, Data/SFSE/Plugins/ShowLocalTime.ini and Data/Interface/ShowLocalTime100.swf. Keep all three together. The diagnostic log is ShowLocalTime100.log.

## Build and verify

Build ShowLocalTime.slnx with VS 2026 x64 and the workstation C++ development profile, Python, 7-Zip and the pinned Steam 1.16.244 / SFSE 0.2.21 / Address Library installation checked by Build.ps1. Tests builds and checks the staged payload without packaging. Release verifies the extracted archive too. Find each build under F:/EngineeringWorkspace/ProductionTransition/outputs/ShowLocalTime. Neither command deploys.

Edit src/v020/ShowLocalTime100.ini for release defaults. The package uses ShowLocalTime.ini. The movie samples PC local time and draws outlined digits. Offline checks cannot establish in-game visibility.

## License

[ShowLocalTime Source-Available Noncommercial License](LICENSE.txt)

You may build, modify and extend ShowLocalTime privately for free and submit patches to the official project. Do not sell it, put it behind a paywall or use it in a mod or collection earning Nexus Mods Donation Points. Reposting source, builds or modified versions elsewhere requires prior written permission, subject to the existing rights in the license. Please link to the official project instead.
