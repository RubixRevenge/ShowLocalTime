# ShowLocalTime

The solution builds Rubix Clock 1.0.0. Its SFSE identity, installed filenames and INI settings remain unchanged.

Build ShowLocalTime.slnx with VS 2026 x64 and the workstation C++ development profile, Python, 7-Zip and the pinned Steam 1.16.244 / SFSE 0.2.21 / Address Library installation checked by Build.ps1. Tests builds and checks the staged payload without packaging. Release verifies the extracted archive too. Find each build under F:/EngineeringWorkspace/ProductionTransition/outputs/ShowLocalTime. Neither command deploys.

Edit src/v020/RubixClock100.ini for release defaults. The package uses RubixClock.ini. The movie samples PC local time and draws outlined digits. Offline checks cannot establish in-game visibility.
