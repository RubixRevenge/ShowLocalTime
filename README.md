# ShowLocalTime

ShowLocalTime 1.0.0 displays PC local time in the HUD. SFSE registers the plugin as ShowLocalTime. The author is Rubix Engineering.

## Package contents

Keep these three files together when deploying ShowLocalTime.

- `Data/SFSE/Plugins/ShowLocalTime.dll`
- `Data/SFSE/Plugins/ShowLocalTime.ini`
- `Data/Interface/ShowLocalTime100.swf`

The diagnostic log is `ShowLocalTime100.log`.

## Build and verify

Build ShowLocalTime.slnx with VS 2026 x64 and the workstation C++ development profile, Python, 7-Zip and the pinned Steam 1.16.244 / SFSE 0.2.21 / Address Library installation checked by Build.ps1. Tests builds and checks the staged payload without packaging. Release verifies the extracted archive too. Find each build under F:/EngineeringWorkspace/ProductionTransition/outputs/ShowLocalTime. Neither command deploys.

Edit src/v020/ShowLocalTime100.ini for release defaults. The package uses ShowLocalTime.ini. The movie samples PC local time and draws outlined digits. Offline checks cannot establish in-game visibility.

## License

[ShowLocalTime Source-Available Noncommercial License](LICENSE.txt)

You may build, modify and extend ShowLocalTime privately for free and submit patches to the official project. Do not sell it, put it behind a paywall or use it in a mod or collection earning Nexus Mods Donation Points. Reposting source, builds or modified versions elsewhere requires prior written permission, subject to the existing rights in the license. Please link to the official project instead.
