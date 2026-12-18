# FA Secure Launcher (C++, embedded browser)

A compiled Win32 port of `fa_launcher.py`. Shows the server login page inside an
embedded browser window (the built-in Windows Internet Explorer / MSHTML
WebBrowser control), intercepts the ticket download, writes it directly to
the game folder as `ticket.vr1`, and launches `FA.exe`.

## Files

| File               | Purpose                                                       |
|--------------------|---------------------------------------------------------------|
| fa_launcher.exe    | The launcher (already built, self-contained).                 |
| launcher.ini       | MUST sit next to the exe. Server URL + settings.              |
| fa_launcher.cpp    | Source.                                                        |
| build_mingw.bat    | Build with MinGW-w64 (static, self-contained exe).            |
| build_msvc.bat     | Build with Visual Studio cl.exe (/MT, no redist needed).      |

## What it does

1. Reads launcher.ini (next to the exe).
2. Opens a window with the login page embedded (no external browser).
3. You log in on that page. When it navigates to the ticket download
   (/download, served as ticket_<pid>.vr1), the launcher cancels the browser
   download and fetches the bytes itself - using the embedded browser's own
   session cookies - writing straight to GameDir\ticket.vr1.
4. It reads <pid> from the download and launches
   FA.exe /NET /Name:<pid> <LaunchArgs> from GameDir, then closes.

The ticket never touches the Downloads folder - it goes directly into the game
directory, exactly like the original Python launcher.

## launcher.ini

    [Launcher]
    LoginUrl=http://192.168.1.50/login
    GameDir=C:\games\FA
    ClientExe=FA.exe
    LaunchArgs=/MK:0 "/MCD1:0 /MCD2:0 /MTD:0 /NoPreload /PPS:5 /FPS:50 /SDM:1000"
    WindowWidth=460
    WindowHeight=640

Change LoginUrl to point at any host/IP/port - no recompile needed.

## Error handling

Each failure shows a message box and exits non-zero:

- launcher.ini missing/unreadable, or GameDir doesn't exist.
- Embedded browser control couldn't be created.
- Login page (or a sub-page) failed to load.
- Ticket download failed, or couldn't be written to GameDir\ticket.vr1.
- PID couldn't be read from the download URL.
- FA.exe missing, or CreateProcess failed (with the OS error code).

## Requirements

- Windows with the built-in Internet Explorer/MSHTML control present. This is
  standard on Windows 7 through Windows 11 (even where the IE browser is
  "removed", the WebBrowser control remains for app hosting).
- The login page is a simple HTML form, which renders fine in this control. If
  you later make the page depend on very modern JS/CSS, consider a WebView2
  variant instead (ask and I'll produce it).

### Optional: modern document mode

The MSHTML control defaults to an old IE compatibility mode. The current login
page doesn't need anything newer, but if you ever want it to render in IE11
mode, add a FEATURE_BROWSER_EMULATION registry value for fa_launcher.exe
(DWORD 11001). Not required for the current server pages.

## Building

MinGW-w64 (recommended - one self-contained exe):

    build_mingw.bat

Visual Studio (from an "x64 Native Tools Command Prompt"):

    build_msvc.bat

The provided fa_launcher.exe was built with MinGW-w64 and links the runtime
statically, so only standard Windows DLLs are needed at run time
(kernel32, user32, ole32, oleaut32, urlmon, msvcrt).

## Saved password (v5.7, optional)

The 'Save password' checkbox under the login page is off by default. When it
is ticked, the account name and password of a login that produced a ticket are
written to `savedlogin.dat` next to the exe and filled into the login form on
the next start. The file is a Windows DPAPI blob (CryptProtectData, per-user)
with the PC's MachineGuid mixed in as a second secret, stored as hex after a
`FALOGIN1` line: it can only be decrypted by the same Windows user on the same
Windows installation. Unticking the checkbox deletes the file. The checkbox
state is `SavePassword=1/0` in launcher.ini. Link with `-lcrypt32`.

## Japanese (v5.9, L-FIX-17)

The game client starts in Japanese when `/Japan` is on its command line: menus, dialogs, help, tips,
plane descriptions and key names are read from the Japanese folders of the game's own data files (they
are part of every install), drawn with Windows' own MS UI Gothic / MS PGothic. The third checkbox of the
strip under the login page,

    [ ] 日本語 / Japanese  (start the game in Japanese)

puts the switch right after `/NET /Name:<pid>` and is remembered as `Japanese=1` / `0` in launcher.ini.

- The box decides alone. A `/Japan` typed into `LaunchArgs` by hand is taken out of the line.
- First start, no `Japanese=` in the ini yet: ticked when `LaunchArgs` already carries `/Japan`, or
  when Windows itself is Japanese (the rule of the 2009 launcher: regional setting `sLanguage` = JPN,
  or the system / user locale is 0x0411). The first click writes the key.
- `launcher_stage.txt` shows it: `C: Japanese ON ...`, `L2: JAPANESE - /Japan goes on the client's
  command line`, and the `L3: cmd =` line itself.

The server speaks English to everybody; a pilot's name is Latin letters and digits in either language.

## Fly offline (v6.0, L-FIX-18)

A native push button, the fourth row of the strip under the login page (it is part of the launcher's own
window, not of the web page, so it is there whatever the login page shows - also when the server cannot
be reached):

    [ Fly offline / オフライン  (start the game without logging in) ]

It starts the same client exe a login would start - the local game folder (`GameDir`, or `InstallTarget`),
`FA42D.EXE` when *Debug mode* is ticked, otherwise the release client - with a bare command line: no
`/NET`, no `/Name:<pid>`, nothing of `LaunchArgs`. That is how the game runs offline. No ticket is
fetched and the server is not contacted. The one switch that still goes on the line is `/Japan` when the
*Japanese* box is ticked (the game's language, not an online parameter). After the start the launcher
closes, as after an online start.

- Refused with a message while the game is being installed, and when no client exe is in the game folder.
- `launcher_stage.txt` shows it: `O1: FLY OFFLINE - ...`, `O2: cmd = <exe>   [no /NET, no /Name, no
  LaunchArgs]`, `O3: the game is started offline - the launcher closes`.
- The window is 34 px taller for the new row. It is centred in the work area (the screen without the
  taskbar) and never taller than it, so on a 768-line screen the button stays above the taskbar and the
  login page gives way instead.

## Releasing a launcher build (sign, publish, manifest)

`release_launcher.bat <version> "notes shown to pilots" [nosign]` does the whole release on this PC:
it signs `fa_launcher_v<version>.exe` with `osslsigncode` (the copy in this folder), copies the result
to `compiled\fa_launcher.exe` (and `compiled\fa_launcher_v<version>.exe`), and runs `make_manifest.bat`
so `launcher_version.txt` carries the sha256 of the SIGNED file (signing changes the hash). Nothing in
`compiled\` or the manifest is touched when the signing fails. Then commit + push
`compiled\fa_launcher.exe` and `launcher_version.txt` - launchers v5.6+ update themselves from those two.

### Signing

Which certificate the script uses:

- `set SIGN_PFX=C:\path\codesign.pfx` - a code-signing certificate (its password is asked for), or
- `set SIGN_CERT=...pem` + `set SIGN_KEY=...key`, or
- nothing set: `..\fa-re-srv_ddns_net.pem` + `..\privateKey.key`, the files the signature of
  2026-09-09 (`fa_launcher_signed.exe`, `FighterAce42_Setup.exe`) was made with.

That last pair is the WEB SERVER's TLS certificate (CN=fa-re-srv.ddns.net, issued by the No-IP TLS CA,
allowed usage: server authentication only). Windows shows such a signature on the Digital Signatures
tab but does not accept it as a code signature (the certificate is not valid for that usage), so it
earns no SmartScreen / Defender reputation. A signature Windows honours needs a code-signing
certificate (e.g. Certum Open Source Code Signing, Azure Trusted Signing) - point `SIGN_PFX` at it.
`nosign` publishes the exe as built; v5.6 was published that way.


## Files of the setup that must win over the disc (v5.8, L-FIX-16)

`payload\vcncnet.ini` is the project's modified copy. The setup writes it to the GAME ROOT (always,
also on a reinstall) and keeps a pristine copy in `launcher\redist`, next to `d3d8.dll` / `d3d9.dll`.
The copy-install later copies the whole game folder of the ISO into the game root and overwrites
without asking, and the disc has a `vcncnet.ini` of its own. Launcher v5.8+ therefore copies every
file that lies directly in `launcher\redist` over the game root again, right after the ISO copy
(also after a failed or cancelled copy). `launcher_stage.txt` then has
`I: kept over the disc copy: vcncnet.ini`. This happens at install time only; a normal start never
touches these files. To protect another game-root file the same way: put it in `payload\` and add
two `File` lines to `installer.nsi` (game root + `launcher\redist`) - no launcher change.

## Building the setup

`makensis installer.nsi` in this folder. It packs `compiled\fa_launcher.exe` (the released, signed
launcher) and everything listed from `payload\`: `aria2c.exe`, `aria2-COPYING.txt`, `launcher.ini`,
`d3d8.dll`, `d3d9.dll`, `vcncnet.ini`. The build stops when `compiled\fa_launcher.exe` is older than
v5.8 (read from its version resource; every launcher before v5.8 says 4.1) or when a payload file
is missing. So: `release_launcher.bat 5.8 "..."` first, then `makensis installer.nsi`.
