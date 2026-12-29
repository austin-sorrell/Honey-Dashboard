# Dashboard

Monitor [Revolution Macro](https://github.com/nosyliam/revolution-macro/releases) across up to five Windows sessions on one PC. See which accounts are gathering, how much honey each session has earned, and when each account last reported.

[Download Dashboard for Windows](https://github.com/austin-sorrell/Honey-Dashboard/releases/latest/download/Dashboard.zip) · [Setup guide](docs/setup.md) · [iPhone setup](ios/README.md) · [Release notes](https://github.com/austin-sorrell/Honey-Dashboard/releases)

<p align="center">
  <img src="docs/laptop.png" width="96%" alt="Dashboard Overview showing session honey, time by activity, and four accounts with their current fields and hourly rates">
</p>

## Get started

1. Install Python 3.11 or newer with the Windows launcher and Tcl/Tk, plus Node.js LTS with npm.
2. Extract **Dashboard.zip** to a permanent folder. Run **start.bat**, select **Main**, and link your Revolution Macro executable or log folder.
3. For each additional Remote Desktop session, run **start.bat** from the same folder and choose a different account slot.

Right-click the honey icon in the Windows notification area to open Dashboard, change account settings, or select **Auto Update**. Dashboard updates leave Revolution Macro unchanged.

## Monitoring

| Page | What you can check |
| --- | --- |
| **Overview** | Compare account status, current field, honey per hour, and the age of each reading. |
| **My Analytics** | Review individual runs, balloon refreshes, kills, quests, tokens, and available buff and nectar readings. |
| **[Nectars](docs/setup.md#nectars)** | Replay recorded nectar levels and planter activity over 12, 24 or 48 hours. See the most recent Revolution schedule automatically. |
| **Live & Screenshots** | Follow incoming readings and events in Live. Request a capture of the selected Roblox window in Screenshots. |
| **Graphs** | Browse and zoom original hourly report images from Revolution Macro. [Connect a Discord report channel](docs/setup.md#optional-hourly-report-sync) for each account. Local logs alone cannot supply these images. |
| **Commands** | Check an account or request a screenshot. [Optional shortcuts](docs/setup.md#commands) can send configured keys to the selected Windows desktop. |
| **Hardware** | View host sensor readings alongside the 3D PC model. |

## On iPhone

<p align="center">
  <img src="docs/overview.png" width="35%" alt="iPhone Overview with account tabs, session honey and time breakdown">
  &nbsp;&nbsp;&nbsp;
  <img src="docs/accounts.png" width="35%" alt="Macro Accounts on iPhone showing linked profiles, heartbeat times and account controls">
</p>
<p align="center"><sub>Desktop and phone previews use the current web interface with sample accounts.</sub></p>

Keep Dashboard running on the PC. Follow the [private access instructions](docs/setup.md#access-and-recovery), then open your trusted HTTPS address in Safari and choose **Share → Add to Home Screen**. Never forward ports 3000 or 8000 to the internet.

## How readings work

Each Windows session follows one Revolution log and captures one visible Roblox window. The local collector stores readings, account settings, and event history in SQLite. Minimized windows and disconnected Remote Desktop sessions can interrupt captures.

Session honey counts positive changes in the observed balance. Large jumps require confirmation, so genuine gains can be missed. The hourly rate uses active time after the first minute and excludes pauses and gaps longer than 90 seconds. See [measurement details](docs/setup.md#my-analytics-and-live).

Dashboard is an independent project. Revolution Macro and Discord credentials are not included.
