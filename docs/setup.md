# Windows setup

## Guided setup

Close older Dashboard windows and Revolution before the first setup. Extract Dashboard.zip into a permanent, writable folder that all your trusted RDP accounts can access. Install Python 3.11 or newer with the Windows launcher and Tcl/Tk, and Node.js LTS with npm if missing. Run **start.bat** from the extracted folder. Allow the first build to finish.

Select Main or the appropriate Alt, verify the displayed EXE path and click **Open and connect**. Use Browse if necessary. An EXE from the standard Downloads or Desktop folder is copied to RevolutionMacro\RevolutionMacro.exe under the current Windows user profile. Existing files are preserved. If that destination already exists, select the existing installation. An EXE already in its own folder stays there.

Check your preset in Revolution and start gathering. Setup checks for fresh activity every three seconds. When exactly one active log folder is found it remembers the link and opens Dashboard. Verify the task, account and honey match in Macro Accounts and My Analytics. If more than one folder is active, choose the correct log folder manually. Keep the launcher running.

Run **start.bat** from that same folder in each RDP desktop. Assign a distinct slot and log folder each time. To skip EXE setup, select **Link an existing log manually** and choose the folder containing the active log.

## Daily use and updates

Use **start.bat** or the Dashboard shortcut. The launcher moves to the Windows notification area when the worker starts. Right-click the honey icon for status, account settings, logs, ZIP installation or exit. Closing the status window keeps the worker running. Exit the desktop that started the shared services last. Revolution stays open.

When the shared services are stopped, startup checks for a newer **updates/Dashboard.zip** in the installation and then the latest public GitHub release of **austin-sorrell/Natro-Macro-Dashboard**. Releases need a tag like **v1.7.1**, matching package version, and a **Dashboard.zip** asset with a GitHub SHA-256 digest. Dashboard stages new files separately, activates them after a successful build and keeps the installed version if the check or build fails. Local ZIPs must come from a trusted source. Keep the installation writable only by trusted users. **Install update ZIP…** in the tray also accepts a newer ZIP directly. Automatic updates do not change Revolution.

For a same-version replacement, exit Dashboard in all desktops and back up the installation. Merge the extracted Dashboard folder into the existing one, replacing matching files. Keep the original backend/.env, telemetry.sqlite3, uploads and .session directory. The previous Setup.bat, Choose-account.bat, Update.bat and initalize.bat can be removed. Open start.bat.

## Access and recovery

The default website listens on this PC only. To enable access over a trusted private network, set a new strong DASHBOARD_PASSWORD in backend/.env before startup. A password enables listening on all network interfaces. Restrict inbound access to trusted devices and use HTTPS for remote access. Keep the collector on loopback. Never forward ports 3000 or 8000 to the internet.

If the dashboard cannot start, use View log in the launcher. Check for a previous installation occupying ports 3000 or 8000. If an account is stale, verify that its worker is running, its folder is readable and only one log is updating. Multiple recent logs briefly suspend ingestion to avoid mixing accounts. For rollback close all new launchers, stop Revolution on that desktop, then reopen the previous installation. Keep the two databases separate.

## My Analytics and Live

**My Analytics → Runs & activity** follows the account and time window selected in the dashboard. Kills, quests and tokens expand into recorded breakdowns. A missing field stays unassigned. Tokens count only recognized game pickup messages. Older logs that did not record them cannot supply retrospective counts. All Accounts combines activity and identifies the account in each run.

- **Runs** groups observations from entering a field through conversion. Expand a row to inspect its timeline. If an unmarked run used a different pattern, save a profile name for that run. Clear the name to restore automatic labeling. Labels never change Revolution settings. An unmarked honey run defaults to Kettle. A recognized Polar Bear trip has no assumed pattern. The dashboard looks for a Polar Bear marker on the trip or gather. A missing marker can require a manual label.
- **Profile comparison** groups by field, purpose and profile. The hourly figure is total observed gains divided by total active hours across eligible cycles. Each must have a conversion, at least 60 active seconds, no warning flags and distinct balance samples within 90 seconds of both ends. Older data without sample timestamps cannot qualify. The overview rate covers the session and can differ. History covers up to 300 cycles or 20,000 events in the selected window.
- **Review** flags a field mismatch when a clear travel destination differs from the next gathering field. Explicit off-field messages, resets, stalls and disconnects are separate clues. An ordinary exit does not imply drift. Missing messages do not establish that a run stayed in bounds.
- **Live** plots reported samples from the last hour. Hover a chart to inspect its time, value and activity. Gaps indicate missing data. The honey bar uses the last accepted balance. Pollen uses a recent percentage when available, then a validated HUD capture.
- **Event Logs** groups matching Revolution errors over five minutes. Expand the entry for its count and last occurrence. Check the Revolution log on the affected desktop at the displayed time for the original message. Dashboard does not expose raw error lines that could contain private data.
- **Beesmas** toggles snow with the present button. Sweep the pointer along the snowy edge of a card to pack a snowball. Drag it and release it above a card to scatter the snow.

## Optional hourly report sync

Graphs requires Discord sync to import original Revolution reports. The local log reader alone cannot supply the images.

1. In Revolution, send each account’s hourly webhook to its own private Discord text channel. Keep the webhook URL inside Revolution. See [Revolution’s Discord guide](https://revolutionmacro.com/docs/settings/discord-webhook-and-bot/).
2. In the [Discord developer portal](https://discord.com/developers/applications) create a separate bot for reading those channels. Enable Message Content Intent under Bot. Install it with the bot scope and restrict permissions to View Channel and Read Message History in the selected channels. Administrator and Send Messages are unnecessary.
3. In Discord enable Developer Mode in Advanced settings. Right-click each channel and copy its channel ID. Copy the server ID to enable the optional channel shortcut.
4. Set these variables on the Windows account that starts the shared dashboard server. Windows user environment variables keep the token outside the shared folder. Restart the launcher after changing them. A private backend/.env also works if every person with access to that folder is trusted. Never send bot tokens or webhook URLs in screenshots.

```dotenv
REVO_REPORT_TOKEN=
REVO_SERVER_ID=
REVO_CHANNEL_MAIN=
REVO_CHANNEL_ALT1=
REVO_CHANNEL_ALT2=
REVO_CHANNEL_ALT3=
```

Use the raw token without a Bot prefix. Optionally set REVO_WEBHOOK_ID_MAIN or the corresponding alt variable to the numeric ID of a single allowed webhook. A webhook ID is different from its URL and token. Channel IDs must be unique per slot.

5. Start the dashboard host first. Check **Graphs** for the selected account’s sync status. Connected means Discord accepted the channel history request. The first read checks the latest 100 messages. The collector polls again every minute for newer messages. It imports webhook embeds titled Hourly Report. For direct bot posts, configure REVO_REPORT_BOT_ID_MAIN or the corresponding alt variable with the author’s bot ID. A webhook filter restricts imports to that webhook. On Windows the main slot can also use a locally protected report connection in %LOCALAPPDATA%\Dashboard\main-reports.dpapi. Remove that file and restart to unlink it. Image-only reports cannot supply precise buff numbers. Check the channel, message intent and webhook filter if imports remain empty. A 401 indicates a token issue and a 403 usually means missing channel access.

## Commands

Choose the account at the top of Commands. Take screenshot captures Roblox on that Windows desktop. Session status, planters, buffs, events and runs read the selected account’s saved telemetry. Hourly report opens its latest saved Revolution graph. None of these buttons sends messages or requires a bot token. If there are no readings yet, the result explains what is missing.

For local shortcuts, record the following combinations once in Revolution on each desktop that needs them. These are Dashboard assignments. Check for collisions with existing shortcuts first.

| Revolution action | Keys |
| --- | --- |
| Open Field Picker | Ctrl + Shift + 1 |
| Close Field Picker | Ctrl + Shift + 2 |
| Move Alt 1 | Ctrl + Shift + 3 |
| Move Alt 2 | Ctrl + Shift + 4 |
| Move Alt 3 | Ctrl + Shift + 5 |
| Execute Pattern | Ctrl + Shift + 6 |

The first five are under [Tools → RBC Gather → Hotkeys](https://revolutionmacro.com/docs/tools/rbc-alt-gather/). Queue a field before moving a Fuzzy Alt. Execute Pattern is optional and requires [Developer Mode → Settings → Macro → Hotkeys](https://revolutionmacro.com/docs/settings/hotkeys/). These controls do not change normal gathering patterns.

In Commands, expand **Set up this desktop** and enable shortcuts for that account and browser. Run start.bat on that desktop. Use localhost on the host or set DASHBOARD_PASSWORD in backend/.env and restart for access from another device. Leave Revolution or Roblox in front. If Dashboard is in front, the worker tries to focus a single visible Revolution window. Locked desktops or Windows focus restrictions may block input. Sent means Windows accepted the shortcut. Check Revolution for completion. Unclaimed requests expire after seven seconds.

[Hold, Harvest and Smoke](https://github.com/nosyliam/revolution-macro/releases/tag/v0.9d-hotfix2) are documented as bot commands and have no documented local binding. They are unavailable here.

The Ladybug and Polar Bear icons use the supplied artwork. The Honey Token icon comes from the Bee Swarm Simulator Wiki. Game artwork belongs to Onett and its creators.
