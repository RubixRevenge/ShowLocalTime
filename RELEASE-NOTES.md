# ShowLocalTime 1.1.0

Choose your PC clock, the current planet’s local time, or both on the HUD.

With Starfield closed, edit `Data/SFSE/Plugins/ShowLocalTime.ini` under `[Clock]`.

- `TimeSource=PC` keeps the original real-world clock. Older INIs without TimeSource continue to use PC time.
- `TimeSource=Planet` shows local game time on its own.
- `TimeSource=Both` is the default in the supplied INI. It stacks **PC** above **Game** with aligned times.

The game clock hides aboard ships and when planetary time is unavailable. In Both mode the PC clock remains visible. Size, corner, offsets, backing, seconds and 12/24-hour settings apply to both rows.

Replace the previous version and keep a copy of any custom settings. Launch through SFSE.

### Tested requirements

- Starfield for Steam, Windows x64, 1.16.244.0
- SFSE 0.2.21
- [Address Library for SFSE Plugins](https://www.nexusmods.com/starfield/mods/3256), All in one v22 with `versionlib-1-16-244-0.bin`

Planet and Both passed in-game functional checks. Offline checks covered independent time changes, rendering, placement, and loss and recovery of planetary data.

Archive SHA-256 `3437554580d9353a1521dda288afd34a48b6953bf82cd560257ce0da1634d469`
