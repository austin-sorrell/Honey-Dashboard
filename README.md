# Dashboard

A local Windows dashboard for monitoring Revolution Macro across separate Windows desktops. This independent preview builds on the Bloom dashboard. It reads logs and requests images from the visible Roblox window. It never edits Revolution, sends keys, controls movement or attempts to rejoin Roblox.

**start.bat** handles setup, automatic release checks and daily startup for each Windows desktop. The honey icon in the notification area opens Dashboard, shows status, changes the linked account or EXE, installs a trusted ZIP and exits the session.

[Windows setup and verification](docs/setup.md) · [iPhone](ios/README.md)

## Data sources

- Each worker follows one selected folder. A shared SQLite database holds account settings, event history, readings and log positions. Workers store a digest of the selected path in SQLite. The path itself stays in the Windows profile.
- Session honey is the accumulated positive change in accepted balance readings since observation began. Large discontinuities need confirmation and reset the baseline. This can miss genuine large gains. The hourly rate uses measured active time after the first minute. A pause or a gap over 90 seconds contributes no elapsed time. Log timestamps use the worker’s local Windows time.
- Graphs displays original Revolution hourly report images imported from each configured Discord channel. No reports are generated from honey samples. The gallery shows the channel sync status.
- The analytics page requests a window capture at most once per five seconds per viewed account. It checks both game labels and gold text before saving a crop. Different Roblox scaling, hidden windows, minimized sessions and disconnected RDP displays may prevent capture. Live screenshots are separate and requested on demand.
- My Analytics tracks Kettle cycles, quest runs, profile comparisons, field checks, kills and recognized token pickups. Optional read-only Discord sync imports hourly report images and structured buff, nectar and planter values. Missing data stays unavailable. See [setup](docs/setup.md) for source limits and configuration.

## Compatibility

One active Revolution log and one Roblox window per Windows desktop. Multi-account relay in a single log is unsupported. The initial read covers up to the latest 8 MiB of the newest log. A replaced or truncated file begins fresh observation. Up to 512 KiB is processed per poll. A log rotation may split a running session. Log messages can change between releases.

The integration uses public [Revolution releases](https://github.com/nosyliam/revolution-macro/releases), [capture documentation](https://revolutionmacro.com/docs/settings/capture-and-diagnostics/), [hotkey documentation](https://revolutionmacro.com/docs/settings/hotkeys/), [Discord documentation](https://revolutionmacro.com/docs/settings/discord-webhook-and-bot/) and log format examples from [Cobalt](https://github.com/WickedSoftworks/cobalt). The release repository did not expose the full application implementation. No macro binaries or private credentials are bundled.

The Windows launcher and real RDP capture require on-device verification. The regression suite uses synthetic logs and HUD images. From the backend directory run `.venv\Scripts\python.exe -m unittest -v`.
