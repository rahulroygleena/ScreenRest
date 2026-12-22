# ScreenRest

A Windows desktop app for eye and movement reminders. It works offline and stores preferences and break history locally.

![ScreenRest dashboard with sample activity](docs/overview.png)

## Install on Windows 10 or 11 x64

Download the setup EXE from [Releases](https://github.com/rahulroygleena/ScreenRest/releases). Quit any old copy from the tray before installation. Setup includes Python and Qt, installs for your account, and runs an offline check with temporary data. Version 2.0.1 is unsigned. Check any warning carefully. If Windows reports a specific threat, stop and report the detection name.

Use the Start menu or desktop shortcut to open ScreenRest. The Start menu also contains the installation check report and uninstaller. To change an existing startup entry to the new location, disable startup, save, then enable it and save again. Uninstalling keeps your preferences and history.

## Code signing policy

**Status** — Trusted signing is awaiting provider onboarding. The existing 2.0.1 release has no verified publisher. This project has no approved certificate or sponsorship to announce.

[rahulroygleena](https://github.com/rahulroygleena) is the repository maintainer, reviewer and release approver. External changes require review before signing. Production signing is manual from main. The release workflow checks the expected signer, Windows trust, timestamps and installed file hashes. It never requests new signatures for bundled third-party libraries. Ordinary CI builds are unsigned test artifacts.

**Privacy** — The installed program works offline. Settings and usage counts remain in the local Windows profile. ScreenRest sends no telemetry. Installing from source downloads dependencies during setup.

### Configure signing for 2.0.2

1. Apply through [SignPath Foundation](https://signpath.org/apply) or use a SignPath project with a publicly trusted certificate. After approval, update this policy with the actual issuer and provider attribution. Configure the GitHub integration to accept only reviewed main-branch builds of the Windows installer workflow and require manual signing approval.
2. Configure two ZIP artifact configurations with timestamped SHA-256 Authenticode signing. Restrict **screenrest-programs** to ScreenRest.exe and Uninstall.exe and **screenrest-setup** to ScreenRest_2.0.2_Setup_x64.exe. Require ProductName ScreenRest and ProductVersion 2.0.2.0. Reject unexpected files.
3. In repository Actions settings add SIGNPATH_API_TOKEN as a **secret** with request-only access. Set SIGNPATH_ORGANIZATION_ID, SIGNPATH_PROJECT, SIGNPATH_POLICY and SIGNPATH_SUBJECT as variables. The subject must exactly match the expected Windows signing certificate subject. Never commit tokens or private keys.
4. Trigger **Windows installer** from main with **publish** selected. Review the commit and both requests before approving. Only the final verified installer and SHA-256 checksum go to Releases.

## Open-source license

ScreenRest code and graphics are MIT licensed. Bundled libraries retain their own licenses. See [third-party notices](installer/licenses/NOTICE.txt).

## Build and test the installer

Run `bash installer/build-linux.sh` on x86-64 Linux with Python 3.10+, pip, curl, dpkg-deb and sha256sum. The script downloads pinned dependencies, checks their hashes and writes the installer and checksum under `out/`. The GitHub workflow tests this package on a clean Windows runner before a release. The Windows test script is intended only for that disposable runner.


## Run from source

1. If ScreenRest is already running, right-click its eye icon near the Windows clock and choose Quit. Look under the hidden-icons arrow if necessary.
2. Extract the source ZIP into a new permanent folder. Keep the assets folder with screenrest.py.
3. Double-click **Start_ScreenRest.bat**. You need Python 3.10 or later with the Windows Python launcher or Python on PATH. The first launch installs Qt in a private environment and requires internet access. Subsequent launches work offline.
4. The dashboard opens on manual launch. To reopen a running copy, click its tray icon. To troubleshoot, run Debug_ScreenRest.bat after setup.

The original settings and daily counts in `%APPDATA%\ScreenRest` load automatically. The new and old versions share this profile. If you have enabled Windows sign-in startup in an older folder, turn it off in Preferences, save, then turn it on and save again from your permanent new folder. This updates the startup path. An automatic sign-in launch stays in the tray.

## Daily use

- **Overview** shows remaining active work time for each reminder. The bars fill as you work. Choose either break at any time. The defaults are 20 minutes between eye breaks with a 20-second countdown, and 60 minutes between movement breaks with a two-minute countdown.
- **Pause reminders** pauses both work timers until you resume. **Pause for** offers 15, 30 and 60 minutes with automatic resumption. Manual breaks remain available. The tray menu also includes both break types and pause controls.
- **Start break** begins the countdown. The preview immediately switches to a ring. Completion is recorded when the countdown ends. ScreenRest does not verify physical activity.
- **Snooze 5 min**, Escape and the reminder window close button delay all prompts by five elapsed minutes. Work time can still accrue. **Cancel snooze** allows any due reminder to appear again. A voluntary early break can be snoozed without forcing a new reminder before its normal due time.
- **Skip this break** and **End early** count as skipped. Completing or skipping an eye break resets only its timer. Completing or skipping movement resets both. Movement takes priority if both are due.
- **Activity** shows today and the previous six calendar days. Zero means no outcome was recorded. No sample records are installed.
- **Preferences** shows unsaved changes until you save or discard them. Restoring defaults leaves the startup choice alone. Saving a shorter interval may cause an immediate reminder. An already running countdown keeps its original duration.
- With idle pause enabled, one minute without keyboard or mouse input pauses the timers. This can include watching a video. Sleep gaps over five seconds do not count as work or break time. Quitting resets the current timers, timed pause and snooze.
- Closing the main window keeps ScreenRest in the tray when available. Choose Quit ScreenRest from the tray to exit. If no tray exists, closing the dashboard quits the app.

## Privacy and removal

Settings and history stay in settings.json and history.json in the profile folder above. Idle detection asks Windows for the time since last input. ScreenRest does not capture keystrokes or use a camera, account or analytics. Windows startup is optional and uses the current user's Run registry entry named ScreenRest. To remove the app, disable startup and save, quit and remove the extracted folder. Keep the profile folder to retain your history.

## Optional single-file PyInstaller build

This package contains Python source and Windows launch and build scripts. After running the app once, quit via the tray and double-click **Build_EXE.bat**. This installs PyInstaller into the private environment and builds `dist\ScreenRest.exe` with its icon and control assets. The resulting local executable is unsigned.

## Verification

Run `.venv\Scripts\python.exe -m unittest discover -s tests -v` in the extracted folder after setup. Tests use temporary profiles. The automated suite uses offscreen Qt. Check Explorer tray interaction, idle input, sign-in startup and system sound on your own desktop.

For a quick Windows check, open and close the dashboard, restore it from the tray, try both manual breaks and confirm pause and snooze. To test an automatic reminder, temporarily set the eye interval to one minute and turn off idle pause. Restore your preferences afterward.

## Desk comfort references from the original application

ScreenRest provides reminders and does not diagnose or treat health conditions.

- https://www.aoa.org/AOA/Images/Patients/Eye%20Conditions/20-20-20-rule.pdf
- https://www.hse.gov.uk/msd/dse/work-routine.htm
- https://www.hse.gov.uk/pubns/ck1.htm
