# Windows setup

## Guided setup

Close older Dashboard windows and Revolution before the first setup. Extract Dashboard.zip into a permanent, writable folder that all your trusted RDP accounts can access. Install Python 3.11 or newer with the Windows launcher and Tcl/Tk, and Node.js LTS with npm if missing. Run **start.bat** from the extracted folder. Allow the first build to finish.

Select Main or the appropriate Alt, verify the displayed EXE path and click **Open and connect**. Use Browse if necessary. An EXE from the standard Downloads or Desktop folder is copied to RevolutionMacro\RevolutionMacro.exe under the current Windows user profile. Existing files are preserved. If that destination already exists, select the existing installation. An EXE already in its own folder stays there.

Check your preset in Revolution and start gathering. Setup checks for fresh activity every three seconds. When exactly one active log folder is found it remembers the link and opens Dashboard. Verify the task, account and honey match in Macro Accounts and My Analytics. If more than one folder is active, choose the correct log folder manually. Keep the launcher running.

Run **start.bat** from that same folder in each RDP desktop. Assign a distinct slot and log folder each time. To skip EXE setup, select **Link an existing log manually** and choose the folder containing the active log.

## Daily use and updates

During the startup check, **Skip update** continues with the installed version. **Esc** closes the launcher. The check times out after 15 seconds. Tray **Auto Update** allows 45 seconds, and cancelling it keeps Dashboard running. Once installation begins, let it finish.

If an older launcher cannot check GitHub, exit it and run `start.bat --update` from the installation folder to select a trusted Dashboard.zip without a network check.

Use **start.bat** or the Dashboard shortcut. The launcher moves to the Windows notification area when the worker starts. Right-click the honey icon for status, account settings, logs, ZIP installation or exit. Closing the status window keeps the worker running. Exit the desktop that started the shared services last. Revolution stays open.

When the shared services are stopped, startup checks for a newer **updates/Dashboard.zip** in the installation and then the latest public GitHub release of **austin-sorrell/Honey-Dashboard**. Releases need a tag like **v1.7.1**, matching package version, and a **Dashboard.zip** asset with a GitHub SHA-256 digest. Dashboard stages new files separately, activates them after a successful build and keeps the installed version if the check or build fails. Local ZIPs must come from a trusted source. Keep the installation writable only by trusted users. **Install update ZIP…** in the tray also accepts a newer ZIP directly. Automatic updates do not change Revolution.

For a same-version replacement, exit Dashboard in all desktops and back up the installation. Merge the extracted Dashboard folder into the existing one, replacing matching files. Keep the original backend/.env, telemetry.sqlite3, uploads and .session directory. The previous Setup.bat, Choose-account.bat, Update.bat and initalize.bat can be removed. Open start.bat.

### Updating Revolution Macro on Windows

On the Dashboard host, open **localhost → Releases → Revolution Macro** and choose **Update Revolution Macro**. Dashboard checks the linked EXE against GitHub’s stable release checksums and downloads the matching Windows asset. If Revolution is running, close it normally within ten minutes. The download continues if you leave the page. Keep Dashboard running until installation finishes, then reopen Revolution as usual.

Only the configured EXE changes. Its folder, filename (including numbered copies), shortcuts and settings files stay in place. Dashboard keeps the previous executable beside it with a `.dashboard.bak` suffix. To restore it, close Revolution, move the new EXE aside and remove that suffix. Revolution may migrate its own settings when it launches.

If only **Download for Windows** appears, check that you opened localhost, the linked copy is an older verified stable build, and the release feed is current. Use **Change account or EXE** in the tray to select your copy if necessary. The updater never chooses a different running copy or an RDP account’s file.

## Access and recovery

The default website listens on this PC only. To enable access over a trusted private network, set a new strong DASHBOARD_PASSWORD in backend/.env before startup. A password enables listening on all network interfaces. Restrict inbound access to trusted devices and use HTTPS for remote access. Keep the collector on loopback. Never forward ports 3000 or 8000 to the internet.

If the dashboard cannot start, use View log in the launcher. Check for a previous installation occupying ports 3000 or 8000. If an account is stale, verify that its worker is running, its folder is readable and only one log is updating. Multiple recent logs briefly suspend ingestion to avoid mixing accounts. For rollback close all new launchers, stop Revolution on that desktop, then reopen the previous installation. Keep the two databases separate.

## My Analytics and Live

**My Analytics → Runs & activity** follows the account and time window selected in the dashboard. Kills, quests and tokens expand into recorded breakdowns. Kills require a logged defeat. During gathering, a kill without an explicit field uses the active gathering field. Otherwise the field stays unassigned. The macro may omit incidental kills. Tokens count only recognized game pickup messages. Older logs that did not record them cannot supply retrospective counts. All Accounts combines activity and identifies the account in each run.

- **Run history** groups observations from entering a field through conversion. Expand a row to see its item pickups and timeline. **Gain** counts recognized inventory pickups during gathering only. **Total** shows the inventory reported with the last pickup of that item, or a dash if unavailable. Buff tokens and pickups during travel or conversion are excluded. The log must include named pickups for the table to populate.
- **Profile comparison** groups by field, purpose and profile. The hourly figure is total observed gains divided by total active hours across eligible cycles. Each must have a conversion, at least 60 active seconds, no warning flags and distinct balance samples within 90 seconds of both ends. Older data without sample timestamps cannot qualify. The overview rate covers the session and can differ. History covers up to 300 cycles or 20,000 events in the selected window.
- **Review** flags a field mismatch when a clear travel destination differs from the next gathering field. Explicit off-field messages, resets, stalls and disconnects are separate clues. An ordinary exit does not imply drift. Missing messages do not establish that a run stayed in bounds.
- **Live** plots reported samples from the last hour. Hover a chart to inspect its time, value and activity. Gaps indicate missing data. The honey bar uses the last accepted balance. Pollen accepts logged percentages or current/capacity readings. After 90 seconds without a reading, the Windows worker can estimate fill from the standard visible game meter while Live is open. Estimates are labeled and unsupported captures leave gaps.
- **Event Logs** groups matching Revolution errors over five minutes. Expand the entry for its count and last occurrence. Check the Revolution log on the affected desktop at the displayed time for the original message. Dashboard does not expose raw error lines that could contain private data.
- **Beesmas** toggles snow with the present button. Sweep the pointer along the snowy edge of a card to pack a snowball. Drag it and release it above a card to scatter the snow.

## Nectars

Select one account. Drag the red marker or the 48-hour slider to review the last available reading for each nectar at that time. Use the arrows beside the slider to step between observations. **Latest** returns to the most recent check.

- Each ring shows the percentage and original reading time. The duration converts that percentage to a share of the 24-hour cap. A dash means no reading is available. Older timestamps turn amber after 75 minutes.
- Readings come from [synced hourly reports](#optional-hourly-report-sync), explicit percentages when available in local logs, and connected telemetry. Dashboard keeps the last measurement per minute for incoming telemetry. Planter growth alone cannot establish how much nectar you received.
- Colored bars connect recorded observations of the same planter. Dots show plantings, growth checks, reports and harvests. The rows describe history. They do not represent Revolution's three future cycles.

For the actual schedule, open **Planters** in one unminimized Revolution window on the linked Windows desktop. Confirm the correct account in Revolution. Choose **Read Planters tab** in Dashboard. The worker checks for the standard Planters layout and returns a cropped snapshot of the visible interval, cursor and rings. It sends no keystrokes and changes no settings. If the layout isn't recognized, close any dialog and restore the normal window size. Remote capture requires a Dashboard password.

Change the displayed interval in Revolution and choose **Refresh snapshot** to see another interval. The snapshot stays at its capture time when you move the history slider. The connected logs and hourly reports do not provide the full future rotation.

## Optional hourly report sync

Graphs requires Discord sync to import original Revolution reports. The local log reader alone cannot supply the images.

1. Give each Revolution account its own Discord report channel. Enable hourly reports in Revolution. The bot needs View Channel and Read Message History. Enable Message Content Intent in the Discord Developer Portal to read webhook embeds.
2. Open Dashboard at localhost on the host PC. In **Macro Accounts**, click **Discord** beside the profile. Remote settings require password-protected HTTPS.
3. Enter a bot token and channel ID. User ID is optional and saved for reference only. The report reader sends no messages. Never share the token. Reset any exposed token in Discord and update Revolution if it uses the same bot.
4. Click **Test & save**. Dashboard checks the bot identity and channel history endpoint before saving. A failed check leaves the previous connection intact. Check **Graphs** for sync status. The first sync checks up to 100 recent messages and repeats every minute.
5. Repeat for each alt from the same Dashboard. Keep the Windows host account consistent when starting shared services. Windows protects the settings per user in %LOCALAPPDATA%\Dashboard. Disconnect clears the profile connection and retains imported reports.

Reports must include an Hourly Report embed from the configured bot or a webhook. Images alone cannot supply precise buff numbers. Existing environment settings remain available until a profile is configured or disconnected in Dashboard. A configured REVO_WEBHOOK_ID_MAIN or equivalent alt filter limits imports to that webhook.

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
