# Fighter Ace Server — Moderation

Documentation of the moderator/sysop system as currently enabled on the LAN server
(`fa with web server.py`). Covers how rights are granted, the in-game `##` commands, and
the server-console commands.

Last updated for server **v968f9k** (banked 2026-11-18). Sections carry the version they were written for.

---

## 1. How moderator power works

Moderator power in Fighter Ace is **server-granted**, not client-side. Three mechanisms,
all reverse-engineered from `FA.exe`, cooperate:

1. **`MyRights` (server → client).** The login-channel message **218 (0xDA)** carries a
   `u32` at payload offset **+9**. The client stores it to the global `0xc6e8b0` and logs
   `**** MyRights=%i ****`. That global has exactly **one writer** in the whole binary and
   its only source is this message — so **a client cannot promote itself**. Rights exist
   only because the server sends them.

2. **The chat parser gate.** The client only accepts the `##<command>` admin group when
   `MyRights != 0`. A non-moderator who types `##ban …` has the line fall through to
   ordinary chat (the server logs this as `CMDPROBE`).

3. **Server-side re-validation.** Even when the client sends an admin packet, the server
   **re-checks the sender's stored rights** before acting. The client's flag is never
   trusted on its own.

**Rights model:** a single per-pilot integer `admin_rights` in the `pilots` table
(default **0** = ordinary player). **Any non-zero value = full moderator.** It is settable
**only from the server console** — no network path can write it.

> Note: the legacy `rights` column (default 1) is unrelated and unused; moderator status
> lives in the separate `admin_rights` column.

---

## 2. Granting moderator status (server console)

| Command | Effect |
| --- | --- |
| `mod <pilot> [rights]` | Grant moderator rights to a pilot. `rights` defaults to 1; any non-zero value = full mod. If the pilot is online, the grant is pushed live; otherwise it applies at their next pilot-select. |
| `unmod <pilot>` | Revoke moderator rights. |
| `mods` | List all defined moderators and whether each is currently online. |

**Notes**

- The pilot must already exist (see `list`).
- `mod <pilot> 0` is refused — use `unmod` to revoke.
- **Revoke does not take effect until reconnect.** The client caches `MyRights` for the
  whole session; the server cannot clear it remotely. An online moderator keeps powers
  until they disconnect. The console warns you when you `unmod` someone who is online.

---

## 3. In-game `##` commands (issued by a moderator in chat)

A moderator (a pilot with `admin_rights != 0`) types these in the game chat. The client sends
a packet to the server, which re-validates rights and acts. **v950f5 rewrote this layer** after
the wire was re-read from the client's own command handlers (see change.log v950f5).

### The wire (for the record)

All ban/gag commands send one 41-byte record `[op][name 32 B][A i32][B i32]`:

| | meaning |
| --- | --- |
| `op` | `0x55` = **BAN family**, `0x56` = **GAG family** |
| `name` | the target; **empty = the whole room** (`##GagRoom` / `##UnGagRoom`) |
| `A` | `-1` = this room only (`##Ban`, `##Gag`), `0` = all rooms (`##BanAll`, `##GagAll`) |
| `B` | hours to apply (`0` = soft boot), `-1` = release (`##UnBan`, `##UnGag` …) |

The server answers with the client's **native notices** on the same opcodes, `[op][u32 minutes]`:
`0x56` locks the target's chat input and prints *You are gagged for N minutes* (0 = *You are
ungagged*); `0x55` puts up the client's own *You are banned for N hour(s) M minute(s)* dialog
(0 = *You are banned. You can reenter this game right after exiting.*) and takes it back to the
lobby. No session is killed — that is how the 2009 host did it.

### Enabled and enforced

| In-game command | Effect |
| --- | --- |
| `##Gag <player> <hours>` | Mute in **this arena** for N hours (max 12). Input locked on the client, lines dropped by the server. |
| `##GagAll <player> <hours>` | Mute **everywhere** (every arena and the lobby). |
| `##UnGag <player>` / `##UnGagAll <player>` | Lift the gag; the client is told *You are ungagged*. |
| `##GagRoom` / `##UnGagRoom` | Gag (1 h) / ungag every non-moderator currently in the room. |
| `##Ban <player> <hours>` | Native boot to the lobby + no re-entry to **this arena** for N hours. `0` = soft boot (can return at once). |
| `##BanAll <player> <hours>` | Native boot + no entry to **any arena** for N hours (also kicked at pilot select). |
| `##UnBan <player>` / `##UnBanAll <player>` | Lift the ban. |
| `##JoinDisable` / `##JoinEnable` (also `##EnableFlyButton`) | While disabled a non-moderator's Fly ask is refused (*Joining is disabled by the host*); the room is told either way. |
| `##FlyDisable` / `##FlyEnable` | Server-side words, any arena (v968f9j): msg 0x74 `[0x74][disabled u8]` to the room and to joiners - the client's JOIN ENABLED flag (DAT_00c1cdb8, handler FUN_004ee470; a client with moderator rights ignores 'disabled'), which the HQ dialog reads for the Fly button and redraws at once. Toggles both ways. For a pilot who enters later the same flag comes from the arena list: 0xd2 row flag bit 0x04 (the red X icon) -> arena record +0x24 -> set when the join completes (v968f9k); the state is also re-sent when his HQ screen opens. The server also refuses non-sysop Fly asks while off. An arena reset clears it. |
| `##EventOpen [s]`, `##EventClose`, `##EventFight` (`##EventGo`), `##EventHold`, `##EventEnd [winner]`, `##EventReset`, `##EventStatus` | v968f9g, server-side words: the console's `event` verbs for the arena the sysop is in. Answer only in arenas with tournament or event mode (status everywhere). See EVENTS.md. |
| `##Flag <pilot>`, `##Flag remove <pilot>`, `##Flag clear`, `##Flag` (`##Flags`) | v968f13k, server-side word: the FLAG pilots of a Kill The Flag event script (one per side; the start of a name is enough). Without arguments: who they are. See EVENT_SCRIPTING.md, *Flags*. |
| `##EventScores` | v968f13k, server-side word: the event script's standings - an update to the arena now, the full board (round, flags, top pilots) to the sysop. The console's `event scores <room>`. |
| `##ResetGame` | Runs the arena reset (announce, countdown, boot, rebuild). |
| `##AllChatOn` / `##AllChatOff` | Recorded for the room. |
| `##killp` / `##ejectp` / `##crumblep` / `##nofuelp <player>` | Relayed natively to the target's client, which runs the death / bail-out / fuel loss itself. |
| `##GSM <player> <text>` | Private global message (relayed). |

### Chime sound indices (`##ChimeP <pilot> <idx>` / `##ChimeAll <idx>`)

The index is the client's sound table (`SOUNDS\Sounds.str`), sent raw by the client (`atoi` of
the typed number). The chimes are a block of 22 short 44.1 kHz samples at **500..521**. (A first
listing had them at 379..400: the `.str` format skips indices with a `\0<n>` pair, and the pair in
front of Chime01 jumps 118 entries - that is why nothing played.) The server also accepts the plain
chime number: `##ChimeP X 7` plays Chime07 (1..22 are mapped to 500..521; anything else is passed
through as a raw index).

| idx | # | file | length | character (auto-analysed) |
| --- | --- | --- | --- | --- |
| 500 | 1 | Chime01 | 1.0 s | very high bright tinkle (G#9-D#10), loud attack, fades |
| 501 | 2 | Chime02 | 0.6 s | quick double hit, C5 / A#5 |
| 502 | 3 | Chime03 | 0.6 s | low, soft (A2) |
| 503 | 4 | Chime04 | 0.6 s | high D#6 ping over a low tone |
| 504 | 5 | Chime05 | 0.5 s | mid F4, falling |
| 505 | 6 | Chime06 | 0.9 s | very high C8 tick + low C3 |
| 506 | 7 | Chime07 | 0.5 s | two high A6 pings |
| 507 | 8 | Chime08 | 0.9 s | C#5 / E5 with a low tail |
| 508 | 9 | Chime09 | 0.5 s | E6-C#6-E6 triple |
| 509 | 10 | Chime10 | 1.0 s | four-note phrase D4 C#3 F3 A4 |
| 510 | 11 | Chime11 | 1.0 s | six hits, C#6 E5 F#5 D4 |
| 511 | 12 | Chime12 | 0.6 s | low buzz B2 / B4 |
| 512 | 13 | Chime13 | 1.2 s | loud F4 with G#2 tail (loudest of the set) |
| 513 | 14 | Chime14 | 1.0 s | D#4-F#4-F#4-D#4 phrase |
| 514 | 15 | Chime15 | 1.0 s | D#4-F#4-D#4 phrase |
| 515 | 16 | Chime16 | 1.0 s | very high F7/F8 sparkle, quiet |
| 516 | 17 | Chime17 | 1.0 s | high G#7/F#7 sparkle, quiet |
| 517 | 18 | Chime18 | 1.3 s | E6 / A6 bell, loud |
| 518 | 19 | Chime19 | 1.5 s | D6 A#5 G5 descending, loud (longest) |
| 519 | 20 | Chime20 | 1.0 s | A5 A6 D7 rising, loud |
| 520 | 21 | Chime21 | 1.0 s | F6 G#6 D6 |
| 521 | 22 | Chime22 | 0.5 s | single high E7 ping |

Only the chime block is usable: the client plays the sound as a 3-D source parked at the world
origin (the chime helper object @0xc84a54 reports position (0, 1, 0)), and the chime `.snd`
definitions carry MaxDistance = 1,000,000 m so they are heard anywhere on the map. Every other
sound (Beep/BadBeep 200 m, explosions, the Stuka siren, ...) has a normal range and is inaudible
unless the pilot happens to be flying over the map origin - that is why `##ChimeP X 2` is silent.
Gaps in the table (e.g. 382..499) are silent as well.

A banned pilot who enters a barred arena is granted the entry (the join grant cannot be refused
cleanly) and two seconds later his own ban dialog takes him out again. **Moderators are never
gagged or booted.** Bans and gags persist in `moderation_state.json` across restarts.

### Where the broadcast banner shows (`:B`, `say`, `broadcast`)

The "blinking message across the screen" is the yellow centre-screen line of the **cockpit (3-D)
view** - Msn_Serv.cpp FUN_00474e90 draws it blinking (200 ms) in colour 14 for the 10 s the msg-20
channel-4 handler arms (FUN_0046a8a0(text, 10000)). It is not drawn on the HQ, map, plane-select or
chat screens, and switching to any of those frees the text (0x44296d / 0x45f720). It also yields to
every higher-priority centre message: server-shutdown / exit countdowns, "Bailing out!", "Your pilot
has been killed!!!", "Fueling and Arming Plane... N" (the 15 s after a re-arm request), "Loading
Cargo", "Your view is returning to cockpit mode", "Waiting Start Place On Airfield", take-off queue
lines, competition timers. The magenta `NAME: TEXT` line in the chat pane is always printed. So to
see the banner the receiver must be in the cockpit with none of those active - the 19:55 test had
Taurus on the HQ screen and Alon parked right after a repair request.

**Whose name is on it** (v968f10q). The channel-4 banner is a chat line, and the client always prints a chat line as
`<name>: TEXT` for a player on its roster - no nameless form, and every roster player is listed in the pilots
window. So a banner the server makes itself (`FIGHT!`, `GUNS COLD - WEAPONS HOLD`, `EVENT STARTED`, `X HAS WON`,
poll results, console `say`, `broadcast`, the update countdown) no longer uses channel 4: it goes out as the
game's own flash message (FlashP, the one `##GSM` uses) with the text `HOST: GUNS COLD - WEAPONS HOLD`. The pilot
sees it flash on the screen for 7 s in red and reads the same red line in the event pane; nothing appears in the
magenta operator pane and there is no HOST in any pilots list. A sysop's own `:B` broadcast is unchanged (his
name, magenta, yellow banner). Console `bannerhost [flash|host|sysop|self]`: `flash` is the default; `host` = the
v968f10p form (a roster player named HOST given at arena entry: magenta `HOST: TEXT` + yellow 10 s banner, HOST
visible in the pilots window); `sysop` = the sysop who gave the last `##` command signs; `self` = the reader's own
name (the form before v968f10o).

### Server polls (v951f5)

The client ships a complete poll UI that the 2009 event scripts drove (script ops `CreatePoll` /
`GetPollVotes`); the server now drives it from the console (terminal or web-admin console):

```
poll start <room|all> <seconds> <question> | <choice 0> | <choice 1> [| ...]
poll status [room]        poll end [room]        poll cancel [room]
```

What the pilots see: yellow system lines with the question and `!!vote N = choice` list, the
client's own poll record (msg 0x93 - Chime20 and an automatic print if the player has those two
Options toggles on), and `!!poll` prints it any time ("Current Poll Criteria", "Choice N - ...",
"Poll is active for N seconds more"). They answer with `!!vote N` (0-9); the client refuses a
second vote, a closed poll or a bad number itself, and sends 0x94 `[id][choice]`. The server keeps
one vote per pilot name (a reconnect does not reset it), acks with "Vote counted: N - choice",
relays the 0x94 to the room so the clients' counters stay in step, re-sends the poll to pilots
entering the arena while it runs, and when time is up prints the counts per choice and flashes
the winner as a banner (`POLL: <choice> (n of m)`), or a tie line. Up to 10 choices, 10 s - 1 h,
one poll per room; `all` opens the same poll in every room with in-game pilots. Poll ids run
1..99 (the client's limit).

Wire: 0x93 is a fixed 0x245-byte record `[0x93][id u32][3 x u32 unused][0 u32][duration s u32]
[44 x 00][text 0x200]` with `question|choice|choice...`; 0x94 is `[0x94][id u32][choice u32]` both
ways (client vote in, relay out; the client tallies per poll @0xc6f52c but never displays it).

### Tournament mode (v952f5)

The step-by-step event command chain (prepare, gather, clock, weapons lock, discipline, reset) is in
**EVENTS.md** next to this file.


The arena-creation dialog's Tournament group (enabled / number of lives / ghosting) plus the hidden
template values (joining window 5 min, shooting 2 min later, allow tabbing off, last one flying wins
on) are editable per arena on the web (Tournament section) and are served in the GAME_DEF. The server
runs the clock: it starts at the first ordinary pilot's spawn (never a sysop's, v968f9g; never by a spawn in
an event-mode arena, v968f8m) or with `event open <room> [joining seconds]` / `##EventOpen [seconds]`, every
pilot receives the same start (msg 0x5c, late joiners at ServerConfirm), the cockpit counts down the
joining window and then the shooting delay (no guns, no collisions until then). Pilots who ask to fly
after the joining window closed are refused unless they were already in; a pilot out of lives is
refused too, or, with ghosting, flies on as a ghost (the server ghosts his new plane). With "last one
flying wins" the server declares the winner (msg 0x30: "<name> has won") and flashes the banner.
`event close <room>` closes joining now (the shooting countdown then runs); `event fight <room>`
skips both countdowns (joining closes, the competition starts now - "FIGHT!"); `event status [room]`
shows phase, deaths and ghosts; `event end <room> [winner]` closes it by hand; `event reset <room>`
(and an arena reset) clears it so the next spawn restarts. v955f5: one `event` command family drives
both the tournament clock and the weapons lock - see EVENTS.md. v968f9g: a number on `event open` is the
joining window of that run in seconds (the start is placed so that the clients' own "Time until end of
joining" counts exactly that; with a 0-minute window the start lies in the future, which the client's
signed clock arithmetic handles), and when the clock reaches the competition the server itself closes
joining, frees the event lock or ends a guns-cold hold, and announces the fight.
Moderators never count as participants and are never refused.

### Event mode - the lock (v953f5, rewritten for v968f9k)

The game's [Event] section, served only to arenas with **event mode** ticked on the web (Tournament
section); all other arenas carry no event flag, no timers and no entry message. The command chain is in
EVENTS.md; this is how it works.

**The lock.** With `DelaysActive` in the GAME_DEF every client checks each ACTION by itself - engine
start, guns, rockets, bombs / supplies, taxi:

    refused while   no event start is known,   or   now < start + (Event.StartDelay + the action's minutes) min

The action's minutes come from the [EventParam<Fighters|Bombers|Support><camp>] table of the GAME_DEF
(EngineStart, FireGuns, FireRockets, DropBombs|DropSupply, Taxi; 3 classes x 8 camps; empty in every
template). The start is msg 0x83 `[0x83][fly enable u8][start NET ms u32]`; start 0 = "no start".

| Arena setting | GAME_DEF served | Locked | Fight |
| --- | --- | --- | --- |
| "Engines free while locked" unticked (the old lock) | no table, Event.StartDelay = the arena's "unlock N min" | start 0: every action refused, "... after Event starts" | the real start (10 s back-dated): everything free after the unlock delay |
| ticked (weapons-only lock, v968f9g/h) | 24 records `[0x20 + class*8 + camp][EngineStart -120][0][0][0][Taxi -120]` (each byte value + 0x80) at the list byte, +144 bytes; Event.StartDelay = 120 | a start in the PAST: engines and taxi net 0 minutes = free; weapons 120 minutes = "You'll be able to open fire in MM:SS" | `fight time - 120 min`: weapons free at the fight time (the arena's unlock delay is added by the server) |

- The HUD event clock is `now - (start + Event.StartDelay)`: with the weapons-only lock it counts down to
  the fight and up from 0:00 after it. While locked the cockpit prints "Event will be started in MM:SS"
  every 15 s (the old lock: "Event not started yet!").
- The locked start is `scheduled fight - 120 min` when the fight time is known (tournament clock
  running, `event open <room> <seconds>`, `event fight <room> in <s>`) - the clients then free the
  weapons at that moment themselves and the server announces FIGHT; with nothing scheduled it is 30
  minutes in the past, re-sent every 20 minutes (a 90..70 minute placeholder on the clients).
- Each pilot gets the form that fits the GAME_DEF HE was served (recorded when the 212 is sent): one who
  entered before the box was ticked gets the old lock and is told to re-enter. If the table cannot be
  inserted (unknown tail layout) or would push the GAME_DEF message past 1320 bytes, the arena is served
  without it and keeps the old lock - the log says so.
- The state is sent at arena entry and on every change. While an event is on hold the server also drops
  the room's damage reports (v968f8z).
- When the tournament clock reaches the competition, or a countdown runs out, the server starts the
  event by itself (v968f9g/i).

**The Fly button - two separate flags in the client** (HQ dialog, FUN_006de570):

| Flag | Set by | Behaviour |
| --- | --- | --- |
| event "Fly button enabled" (DAT_00c1cdbc) | GAME_DEF `FlyButtonEnabled` (the arena setting "Fly button enabled from the start", served only with event mode on) and the enable byte of msg 0x83 | ONE WAY: the byte can only light the button, and a client that got it once keeps a lit button in every arena until the game is restarted (FUN_00440b40, HQ init 0x6e1b9b). The server sends the byte only to a client whose own GAME_DEF said "off", when a host enables the button or the fight starts |
| JOIN ENABLED (DAT_00c1cdb8) | msg 0x74 `[0x74][disabled u8]` (FUN_004ee470; a client with moderator rights ignores "disabled"), and at the moment a join completes the arena-list row's flag bit 0x04 (the red X icon; FUN_006af7b0) | TWO WAY, any number of times, on pilots already in HQ. This is what `##FlyDisable` / `##FlyEnable` / `event fly <room> on|off` drive (v968f9j/k): 0x74 to the room, bit 0x04 in the 0xd2 list while off, and the state again when a client opens its HQ screen |

The server also refuses a non-sysop Fly ask while the button is off. `##JoinDisable` / `##JoinEnable`
(client opcode 0x5f) are server-side only: the button stays lit, the spawn is refused. An arena reset
returns everything to the arena's own state.

### The Chat tab's filter boxes - what each one really switches (v961f5, from the EXE)

Flight_Chat has a HUD row and a LOG row of boxes: Chat (All, Team, Squad), Logins, Hits, AI, Score,
Help, News, Events, Weather, Hints. Two mechanisms:

- **Logins, Hits, AI** are decided by the line's PRINTER. Logins = the msg-62/63 join-leave lines,
  Hits = the hit lines, **AI = the server's AI-text messages msg 66 (0x42) and msg 121 (0x79)**:
  `[0x42][3 bytes][text]` -> the client prints `AI: <text>` (Texts.str 0x108) in the AI colour. The 2009
  server pushed seven such lines (90-105 chars each) at every arena entry - the arena news. The TC AI
  lines (`tc_say`) now use msg 66, so they read `AI: ...` natively and the AI box hides them (before
  they rode chat channel 3 and showed as `AI (O):`). Console: `ai <room|all> <text>`.
- **Score, Help, News, Events, Weather, Hints** are TEXT PREFIX filters: every printer searches the
  finished line for `SCORE:`, `HELP:`, `NEWS:`, `EVENT:`, `WEATHER:`, `HINT:` and honours the matching
  box. The prefix is the server's to write, on any transport (chat, AI line, yellow system line). Used
  now: MOTD lines `NEWS: ...`; event-script score lines `SCORE: ...`; event start/update/final/win,
  tournament, weapons lock and guns-cold lines `EVENT: ...`. Free for later: `WEATHER:` (wind/clouds/time
  changes), `HINT:` (tips), `HELP:` (a `!!help` answer).
- Chat All/Team/Squad follow the msg-20 channel byte (0/1/2; 3 Operator and 4 Broadcast are separate).

### Live weather - `##Weather` (v962f5, field-verified 2026-10-23; Cumulus guard v968f13g / v968f13h)

FA msg 137 changes the clouds, rain and wind of everyone in the arena at once (the client rebuilds its
wind and cloud objects; no re-entry).

**Not over Cumulus at a pilot's spawn (v968f13h).** A client that shows Cumulus clouds can crash when
msg 137 arrives while clouds are still being added to its scene - which is what happens in the seconds
after a spawn (`TrnWorld.cpp:325 IsPresentObject`; four clients lost that way, all to the message the
server used to send right after every spawn; none of 83 messages to pilots already flying). So the
server keeps track of the weather each client holds (the GAME_DEF it was served, then every msg 137) and
- serves an arena that has live weather with that weather in its GAME_DEF: a pilot enters with it and
  needs no message at his spawn;
- sends msg 137 to a pilot whose client shows Cumulus only when he is 30 s past his last spawn and his
  arrival in the arena - until then it is held back and sent when the time is up (logged);
- sends nothing to a pilot who has that weather already, and changes the weather at an arena-settings
  save only when the forecast or the dynamic-weather switch changed.
Console `weather <room> guard spawn|strict|off` (all arenas). `spawn` is the default. `strict` goes
further: no msg 137 at all to a client that shows Cumulus and none that carries Cumulus, the dynamic
weather walks clear -> high overcast -> overcast -> low overcast -> rain -> storm, and scattered /
broken / clouds cumulus are refused - for the day a crash in flight is seen. `off` = as before v968f13g.

Sysop in game: `##Weather status`, `##Weather clear|scattered|broken|overcast|rain|storm`, `##Weather
clouds <none|cumulus|stratus> <density%> <min m> <max m> [rain]`, `##Weather rain on|off` (rain only draws
under Stratus), `##Weather wind <m/s> <deg>`, `##Weather reset` (back to the arena's forecast). Console:
`weather <room> ...` with the same words, plus `guard` and `constwind on|off` (v968f8u). The reply says
how many pilots got the change and how many get it once they are past their spawn. Every change is
announced as an AI line `WEATHER: ...` (the Weather box). Per-arena *Dynamic weather every N min*
(Reality/Weather tab) walks clear -> scattered -> broken -> overcast -> rain -> storm one rung at a time.
A Stratus layer never sits below 1000 m on the client, and its density is not drawn. An arena reset
returns to the forecast.

### Guns cold / guns hot - the weapons hold for ordinary arenas (v960f5)

`##GunsCold` and `##GunsHot`, typed in the arena chat by a sysop, are SERVER-SIDE `##` commands: the
client passes a `##` word it does not know through as plain chat (its own table is fixed, FUN_0044d180),
the server recognises the word, acts and answers the sender only - the line is never reflected to the
room, and a non-sysop gets `Sysops only.` Since v968f9a they are the weapons hold in EVERY arena and
never touch the event state: engines stay on, the event and tournament clocks keep running. The event
lock (engines and weapons locked on the clients) is a separate word, `##EventHold` (console `event hold
<room>`), lifted by `##StartEvent` / `event fight <room>` - which also ends a guns-cold hold. While an
event is on hold the server drops the room's damage reports too (v968f8z). A guns-cold hold also ends
when the tournament clock reaches the competition and at `##EventReset` (v968f9g).
The guns-cold hold is server-side: the clients keep firing but the
server drops every damage report that leaves the room (msg 28 plane hits, msg 29 canopy hits, msg 31
ground damage - bombs and rockets included), so nothing registers and no kill is booked; collisions
remain. Broadcast + cockpit banner on each change, a spawn notice for joiners, a reminder to a shooter
every 8 s, `##GunsStatus` for the state. Console: `guns <room> cold|hot|status`, `guns status`; an arena
reset returns the room to guns hot. More server-side `##` words can be added to CHAT_SERVER_COMMANDS.

### Relayed pilot effects (field-verified 2026-10-21)

`##GhostP <pilot>` / `##GhostAll` (ghost mode, toggle), `##SmokeP <pilot> <0-7>` (decorative smoke -
the bit field selects the colour; all three colours and their mixes work) and `##ChimeP` / `##ChimeAll`
(see the chime table above) are relayed by the server to the named pilot's client, which applies them
to its own plane. All verified in game.

### Not modelled

`##ClearScores` (arena scores live in the ladder; the command is logged only) and the long 0xDA form
that would show *banned for all games* in the lobby dialogs.

---

## 4. Server-console / admin-panel moderation commands

| Command | Effect |
| --- | --- |
| `kick <pilot> [text]` | Soft boot through the native dialog; nothing recorded, he can return at once. |
| `ban <pilot> [hours] [message...]` / `banall …` | Native boot + no arena entry for N hours (omit = open-ended, `0` = soft boot, max 12). A non-numeric token after the name starts the message. |
| `unban <pilot>` / `unbanall <pilot>` | Lift a ban. |
| `bans` | Active bans with scope and remaining time. |
| `gag <pilot> [hours]` / `gagall …` | Mute everywhere (default 1 h); the client's input locks. |
| `ungag <pilot>` / `ungagall <pilot>` | Lift a gag. |
| `gags` | Active gags with scope. |
| `say <room|all> <text>` | Yellow system line **and** the ~10 s on-screen banner. |
| `broadcast <text>` | Server-wide banner (in-game) + *Server:* chat (lobby). |
| `boot <pilot> [text]` | EShutDown with text (the client exits the game). |
| `event open\|close\|fight\|hold\|end\|reset\|fly\|status\|scores <room> ...` | The event toolbox - see EVENTS.md. In game: `##EventOpen [s]`, `##EventClose`, `##EventFight`, `##EventHold`, `##EventEnd [winner]`, `##EventReset`, `##EventStatus`, `##FlyEnable`, `##FlyDisable`. |
| `event flag <room> [<pilot> \| remove <pilot> \| clear]` | v968f13k: the FLAG pilots of a Kill The Flag event script (in game `##Flag ...`); without a name: who they are. |
| `guns <room> cold\|hot\|status` | Server-side weapons hold (in game `##GunsCold` / `##GunsHot` / `##GunsStatus`). |
| `rankguns [on\|off]` | v968f13b, hot guns by rank - the rookie arena. Server switch (ON) for the arena setting **Edit Arena > General > Hot guns by rank** (a tick box and the highest rank that keeps hot guns, First Lieutenant unless changed). In such an arena the server looks at every pilot of the ACCOUNT each time a pilot spawns: all at or below the rank = hot guns; any pilot above it = cold guns for that pilot there - his damage reports are dropped exactly as under `##GunsCold` (plane hits, canopy hits, ground damage) and so is his hit report (tanks, trains, lorries, ships, hits on record). He can still be hit; collisions stay. A pilot's rank here is the higher of his stored rank and the rank of his career score (fighter + bomber). The pilot is told once per arena entry which guns he has and reminded at most every 8 s while his hits are dropped; `[GUNS]` lines in the log. A promotion in flight counts from the next spawn; a changed setting within 30 s. An AI host is never held; a room-wide `##GunsCold` comes first. The server knows accounts, not people: a veteran on a new account has hot guns. `rankguns` alone lists the arenas with the rule and who is in them with which guns. |
| `portpin [on\|off]` | v968f13f (ON). A session is at home on the port it logged in from. Another port of the same IP is still taken over at once (a router that changed his port), but when his own port speaks again there are two game clients on that address (a copy of the game that never closed, or a second PC): the session goes back, is pinned, and packets from other ports of that IP are dropped while his own answers (pin lifted after 20 s of silence). The command lists the pinned sessions. Off = the old rule (every packet of the second client moved the session - Bama 12-14, Yoto_Moto / Forever_Sgt). |
| `iplog [on\|off]` | v968f13d, staff only (ON). Every game login is kept as (account, address, first seen, last seen, count) in the table `account_ips`; the website adds the address an account was registered from and its website logins. The lookup is the web admin page **/admin/ips** (admins only): new accounts and which known accounts were seen on their addresses, addresses used by more than one account, lookup by account / pilot / address. Old run logs (addresses since v968f6l) are read in by `fa_ip_backfill.py` - the button on that page. An address is a hint, not proof (households, carriers, VPNs share one). The login is queued and written by the stats thread; no client message changes. |
| `scoretype <pilot>` | v968f13i. Scores are kept per game type: Dogfighting (Nations at War and Free For All), Territorial Combat, Events - each with its own points, rank, aces, kill streak and counters; in an arena the game shows the set of that arena's type (HQ Scores, rank and aces beside the name, the rank a kill and a loss are valued by). The Total (v968f13s) is the three added up - fighter score, bomber score, kills / deaths / aces / counters - and its rank is what the added points give, so it can be higher than the rank in any one game type (v968f13i..r: rank and scores were the best of the three); rank limits (`rankguns`) go by the Total. `SCORE_TOTAL_SUM = False` in server.py and a restart put the old rule back. This command prints a pilot's three sets, his Total and his record from before the split (table `pilots_pre_split`, which counts for the Total until the release reset empties it). Website: the ladder tabs and **Edit Pilot Stats**. |
| `pilottrace [on\|off]` | v968f13c, log only (ON). While a session has no pilot selected - the Choose Pilot dialog: pilot list, create, delete, rename, select - every reliable message it sends is one `[PTRACE]` line at INFO: seconds since its first message, the wrapper value (`cmd`), the length, the inner type and sub with its name (CREATE pilot, SELECT pilot ..), the name in it, the first 56 bytes. At most 60 lines a session, only in its first 15 minutes; a returning pilot costs three or four lines per login. For the 'timeout' a new account sometimes meets at its first pilot: together with the `[PILOT]` and `[RELKEEP]` lines the log then shows what the client sent and what was left unanswered. Nothing is answered differently. |
| `poll start\|status\|end\|cancel ...` | Server polls (above). |
| `help [word]` | Every console command by section; `help ban` filters. |

### 4b. Operational console commands added up to v968f9k (not moderation)

| Command | Effect |
| --- | --- |
| `lagwatch [on\|off]`, `lagwatch notify on\|off` | The lag watch: finds a pilot whose game handles what it is sent late (a slipped input queue), logs the episode, dumps the recorder. |
| `pad`, `pad on\|off`, `pad <pilot> <datagrams/s> [seconds]`, `pad <pilot> off` | Padding: empty datagrams that push a slipped queue through. Automatic since v968f9d - on when a pilot is late, off when he is in step again; the manual forms are for tests. |
| `slipcatch`, `slipcatch on\|off`, `slipcatch test <pilot>`, `slipcatch hammer <pilot> <pairs/s> [minutes]` / `... off` | v968f9l, OFF by default, not yet seen on a real slip. Notices a slipped input queue in its first seconds (a probe every second to pilots flying; two unanswered while his frames keep coming) and sends one bunch of 250 empty datagrams that closes the lap, so the lag left is the small kind the padding handles. `test` = the bunch on a healthy pilot; `hammer` = back-to-back pairs to try to provoke a real slip on a test PC. |
| `slip <pilot> <datagrams behind, 1-250> [minutes]`, `slip <pilot> off`, `slip` | TEST: the server plays a slipped input queue for one pilot so the padding can be watched working (v968f9e). |
| `statuslock [on\|off]` | v968f9m, ON: a STATUS due for a pilot who is flying leaves right behind one of his frames, so the client's own data-loss gauge stops counting a frame that was on its way as lost. The STATLOSS log lines show what each pilot's gauge read. |
| `lobbylist [on\|off\|show]` | v968f9q, ON: the main lobby's player list is the pilots who are not in an arena - a client that opens its lobby gets them all, and pilots are added / taken off as they come back from or enter an arena. `show` prints what each lobby client's list holds. `off` = the old way (list request answered empty; add at login, remove at logout only). |
| `flygrey [on\|off]` | v968f10h, ON: in a tournament arena the HQ Fly button is grey for a pilot whose Fly ask the server would refuse (round finished and not yet reset, joining closed for a latecomer, out of lives without ghosting) instead of lit with nothing behind it. Sent when that changes, when he opens his HQ, and when an ask is refused; a finished round also puts the red X on the arena in the lobby list. `##EventReset` returns the buttons to the arena's own start state. `off` = as before (the room's button only). |
| `ghostwatch [on\|off]` | v968f10h, ON: a pilot out of lives in a tournament with ghosting keeps receiving the planes of his arena while his client flies on as a ghost (a plane only he has). Ends when he opens the HQ, leaves, gets a new plane, the round ends or the event is reset. With no argument: shows the state and who is a ghost viewer now. `off` = as before (his sky and map empty about 29 s after his death). |
| `rotate` / `rotate <room>` / `rotate <room> cw\|ccw\|random\|original` / `rotate on\|off` | v968f10k, team rotation. An arena with "Rotate the teams after a victory" ticked on its web page (General tab, under the win condition) gives every country the start territories of another one when a round ends WITH a winner: clockwise or anti-clockwise round the map as drawn, or a random draw; two countries always swap. A reset without a winner keeps the positions; with the box unticked the next reset puts everybody back where the arena was built. `rotate` lists the rotated arenas, `rotate <room>` shows where each country sits and what the next move would be. `rotate <room> cw` (or `ccw`, `random`, `original`) is an ARENA RESET with that move - announce, countdown, everyone to the lobby, rebuild. `rotate off` is the server switch: every arena is served with its own territory table again. The table in force is kept in `arena_rotation.json` next to the database; the arena's stored GAME_DEF is never changed. |
| `maprot` / `maprot <room>` / `maprot <room> next\|home\|<map>` / `maprot on\|off` | v968f13p, **map rotation**. Set on the website: arena page > General > *Map rotation* (under Team rotation): tick *Change the map after a victory* and write the maps in order, by name or number (`Terra Nova, Classic_II, Classic_III_Snow`). After a reset **with a winner** the arena is rebuilt on the next map of the list (round again from the first); the pilots are told, leave to the lobby with the reset and load the new map on coming back. The plain Reset keeps the map; unticked, the next reset takes the arena back to the map it was built on. A map on which the arena's countries would not all start with ground (Midway for a five-country arena) is refused at the save and skipped. `maprot <room>` shows where an arena is, its list and what comes next; `maprot <room> next` / `home` / `<map>` resets the arena NOW onto that map (the way to rotate an arena that has no win condition); `maprot off` = every arena on its own map, server-wide. The state is in `arena_maps.json` beside the server. An AI host must be started with a definition for the map the arena is on. **Task groups:** the arena's own fleet script belongs to its home map - on the other maps each map's own script is used; but a script that lets nothing sail (`{"enabled": false, "groups": []}`) holds on every map of the rotation (v968f13t; `navy script <room>` names the source; saving the line takes the groups at sea off it). |
| `fieldgate` / `fieldgate on\|off` / `fieldgate <metres> [<airfield metres>]` / `fieldgate arcade on\|off` | v968f13q, **no repair away from a field**, default ON. The server's own ground-stop check (a plane that stands still gets repair, fuel and ammunition) now services a plane only at a field: within 1,500 m of a scene of the pilot's side, 2,500 m of one with a runway, or on his carrier. Reason: a crash-landed plane held on a slope lay still long enough to be 'parked' and was repaired as a wreck, out in the country (Skyyr 12-16; 24 such grants in the logs against 6,794 at fields). A refused stop writes one `RESUPPLY ... NOT serviced` log line. The repair a pilot's own game asks for at his field is not affected. `fieldgate off` = as before; the two numbers set the distances; `fieldgate arcade on` applies the rule in arenas without the economy too (off as delivered). |
| `convoy refile` / `convoy refile on\|off` | v968f13r, default ON. After a car of a road convoy is killed, the other cars of that convoy are made again for the pilots in range (2 s after the kill and once more when the wreck is gone) - a fresh copy by the same number rotation as at every cell crossing, no blink. Reason: Taurus 12-16 - after he had killed the lead AA car his guns did nothing to the lorries (his game reported no hit for over two minutes; a bomb's blast still reached them). Why the game stops registering hits on them is not known, so this cures the symptom; `convoy refile off` = as before. The command alone shows how often it has acted. |
| `baildeath [on\|off]` | v968f10n, server switch (ON) for the arena setting "Bail-out counts as a death" (web, Events tab). In an arena with the box ticked a pilot who bails out loses his pilot at the bail - death +1, streak and aces gone, the pilot-loss points - and in a tournament a life; booked once whatever the canopy and the empty plane do afterwards. `baildeath` alone lists the arenas that have it ticked; `baildeath off` makes every arena behave as if unticked. The pilot reads "A bail-out counts as a death in this arena: pilot lost."; log tag BAILDEATH. |
| `conduct [on\|off]` | v968f12z, the staff-only conduct log (ON). The server writes one row into the table `pilot_conduct` when a pilot leaves a moving plane with Esc (`esc`: the client's msg 83 [1] right before the plane's delete), when his client closes its connection while he is in the air (`quit`), when his connection goes silent while he is in the air (`drop`), and when he shoots a pilot under his parachute (`chute`, the row is the shooter's). Each exit row says whether a pilot had damaged the plane, how many seconds before the exit the last hit landed, who the last hitter was and whether a loss was booked. It changes nothing a pilot is booked and nothing is shown or said to the pilots; a `[CONDUCT]` line per row goes to the server log. Not written: exits from a parked plane, deaths, a pilot under his canopy, AI hosts, arena resets and graceful restarts. The list: web admin page **/admin/conduct** (admins only). `conduct` alone shows the switch and how many rows wait to be written (the stats thread writes them every 5 s). |
| `bannerhost [flash\|host\|sysop\|self]` | v968f10q. How a server-made banner goes out: `flash` (default) = the game's flash message, text `HOST: ...`, red, 7 s, no roster player; `host` = channel-4 chat line signed by the roster player HOST (given to pilots at arena entry from then on; listed in the pilots window); `sysop` = signed by the sysop who last gave a `##` command in the arena, else HOST; `self` = each reader's own name. With no argument: the mode and the state. See "Where the broadcast banner shows". |
| `foxhunt on [pilot ...]` / `foxhunt off` / `foxhunt` / `foxhunt tally` / `foxhunt reset` / `foxhunt fox <pilot ...>` - in game `##foxhunt ...` (sysops) | v968f10l/m, the SERVER-WIDE fox hunt. While it is on, a credited kill of the fox in ANY arena posts one yellow line to that arena: `FOX HUNT: <killer> shot down <fox>! Tally: Skyyr 2, Celt 1, ...` - the tally belongs to the hunt and follows the fox from arena to arena. `on` starts a hunt with an empty tally and announces it in every arena with pilots; `off` ends it and reads the final tally to every arena. The fox is a pilot name, FOX@FA unless `on <pilot>` / `fox <pilot>` names another; several names = several foxes (the fox and his escorts, if they are to count); a name without `@` also matches the tagged pilot. A fox shooting down a fox does not count. The FIRST kill of a hunt gets its own line, read in every arena - `FOX HUNT: FIRST KILL of the hunt! <killer> is the first to shoot down <fox>!` - and the closing line of `off` names him: `... First kill: <killer>. Final tally: ...` (v968f10m). `foxhunt` alone shows the switch, the tally and which arena the fox is in; `tally` reads the tally to every arena; `reset` clears it. `##foxhunt` works from an arena and from the lobby chat. Switch, fox and tally are kept in `foxhunt_state.json` and survive a restart. Off = no effect at all. Separate from the fox-hunt objective of an arena's event script (EVENTS.md s7). |
| `lobby action [on\|off]` | v968f10g, ON: fills the **Combat Action** box of the Arenas page. The rows ride at the end of msg 213, so a pilot sees them after **clicking an arena** in the list (a freshly opened page shows an empty box until then). First cut of the content: pilots in the arena / in action, and for a TC arena the territory held per country and how long the war has run since the last reset; for an event arena whether the event runs. With no argument: shows the state and the rows of every open arena. `off` = counts only, as before. |
| `lobby action text <line>` / `lobby action text clear` | v968f10g: adds a line of your own on top of the rows of every arena (up to 8 rows in all, 76 characters each, plain ASCII) / removes all such lines. Not kept over a restart. |
| `cargo pool [on\|off\|<seconds>]` | v968f9y, ON, 60 s: air-dropped supplies are one delivery per base - metal (and fuel / ammo that find no room) wait in the base's pool and are spent when every contributing pilot's load is down, or this many seconds after the last drop (limit 180 s from the first). `off` = every stick spent on its own. Without an argument: the open pools. |
| `chute hidden [on\|off]` | v968f9w, OFF: the troop / crew chutes of a transport are not created on pilots who have it off their radar (it comes onto their radar during the descent = plane first, then the chutes). `on` = created on every flying pilot as before, with the transport's station in the create where the pilot is not known to hold it. |
| `chute lost [on\|off]` | v968f10a, ON: a troop chute becomes a soldier only if it LANDED (client exit code 2). A trooper who hit the ground (parachute not opened / dropped too low), was shot or whose pilot left makes no soldier. `off` = every removed troop chute becomes a soldier, as before v968f10a. |
| `chute lostnote [on\|off]` | v968f10a, ON: one private AI line to the dropper per drop - "N of your paratroopers did not survive the drop (parachute failed or dropped too low)". |
| `chute hits [<n>\|off]` | v968f13l, OFF as delivered: a trooper under his parachute is shot when the DROPPER'S game says so (100 health there; a hit in the canopy counts a tenth). `chute hits 3` = after 3 hit records the SERVER holds him for shot: the shooter gets the paratrooper score and one line at once, and there is no soldier when the chute comes down (the canopy stays on the screens until it lands - nothing is sent to the clients for it). Aircrew and cargo chutes are never held. Either way a trooper reported shot earns the pilot whose hit came last the paratrooper score, and every hit is a `PARAHIT` line in the log with its damage and the running total. |
| `tc troopsplanes [on\|off]` | v968f10b, ON by default since v968f10d: on = a soldier within his gun range (150 m) of an ENEMY plane that stands still on the ground turns to it and fires. Order: enemy soldiers first; of a parked plane and a live defence both in range, the nearer; soft buildings last. Garrison sticks fire on it too. The server sends the fire flag and the aim; the hits are booked by the pilot's own client ("USA soldier sliced your engine" ... "USA soldier has destroyed You"). `off` = planes are left alone, as before v968f10b. With no argument: shows the state and the planes judged parked right now. |
| `tc paradrop <scene>\|here [n] [camp]` | Test stick of n soldiers (default 8). `<scene>` = ring of 150 m round the scene centre, camp default = the first in-game pilot's. `here` (v968f10b) = ring of 80 m round the first in-game pilot's plane, scene = the nearest one, camp default = the first country that is NOT his (a hostile stick). |
| `tc soldieraim [local\|world]` | v968f10c, LOCAL: the aim field of a soldier update is sent in the soldier's own frame (what the client expects - the gun points at the target). `world` = the form sent before v968f10c (gun on the target only when it lies due north), for comparison. |
| `tc soldierfire [seconds]` | v968f10c, 1: how often a FIRING soldier is sent to the pilots within 2 km. The client fires one round per update, so this is the rate of fire they see. `0` = off (the 8 s keep-alive only, one round per 8 s, as before). |
| `eventair [on\|off]` | v968f9t, OFF: `on` = an event arena that starts in the air is served with engines free while locked (weapons-only lock) without the "Engines free while locked" box being ticked. Not kept over a restart; until it is the default again, tick the box on air-start event arenas. |
| `gamedefdump <room>` | v968f9t: writes the arena's GAME_DEF to the log as hex (`GAMEDEF-HEX` lines): its settings, the stored blob, the stored struct (v968f9v: with the number of copied [EventParam] records found in it), and the struct as served without and with the event plane table. For a client crash on an arena click. |
| `gdprime [on\|off]` | v968f9p, OFF: an arena-list request is answered with the list alone and the client asks for the GAME_DEF of the arena it clicks (the 2009 order). `on` = one GAME_DEF per room is sent before the list (v164..v968f9o) - the list appears 2-3 s later and each of those GAME_DEFs stays in the client's memory until it exits ("N elements remains" in its log). Takes effect at each pilot's next list request. |
| `aihost [on\|off]`, `aihost account <name>\|none`, `aihost room <id>\|own`, `aihost planes`, `aihost watch on\|off`, `aihost guns on\|off`, `aihost names on\|off`, `aihost pilots`, `aihost wrecks on\|off`, `aihost wreckrates <n>`, `aihost wreckhz <n>`, `aihost web on\|off`, `aihost byname on\|off`, `aihost text on\|off` | v968f12h, EXPERIMENTAL, OFF: the AI host is the stock game client started with `/AI:<name>` (a definition in `GameDefsAI\`), the way the 2009 service ran its "(AI)" station; it runs the mission script of its definition and flies the game's own AI units. It asks for its arena with msg 214; the server answers with the arena's GameIndex only when aihost is on AND the account it logged in with was named with `aihost account`. Otherwise the answer is 0 and that client leaves by itself. `aihost room <id>` attaches the host to an open arena on the same map as its definition; `own` (default) makes an arena from the definition (creator AI_Host, used again on later starts). Every 214 body is kept in `logs\aihost\`. Log tag `AIHOST`. Nothing here touches a client that does not send msg 214. v968f12i: the host's aircraft are confirmed (a whole group per message), kept as AI planes and shown to the real pilots of the arena within 12 km (created on the AI station, frames twice a second, deleted beyond 13.5 km or when the host removes them / leaves); `aihost planes` lists them. v968f12l: a host's start-place request is answered with one place per aircraft (it asks for a whole flight in one message); `aihost watch on\|off` (off by default) writes a log line per AI aircraft every 5 s - altitude, speed, the nearest enemy and how far it is off the aircraft's course, how often it was within 850 m / 700 m and 12 or 6 degrees, and every change of the flag bytes of its frames. v968f12m: watch is ON by default and measures against the aircraft's nose; `aihost guns on\|off` (on): the pilots are shown an AI aircraft's gunfire - the game never sends it, so the server sets the 'guns firing' bits in the frames it passes on while the aircraft has an enemy within 800 m and 2.5 degrees of its nose (an estimate of when the host fires; cosmetic - hits are decided on the host). v968f12n: `aihost names on\|off` (on by default, taken when a host is accepted): every aircraft of the host is flown by an AI pilot of the server's making - AI_Pilot_1.., station number = PlayerIndex 0x180 + k, the side of his first aircraft; when his aircraft is lost he takes the next one the host makes for his side. The real pilots see name tags, named kill lines and the AI pilots in the in-game player list; the lobby counts and lists them per side. The host itself is hidden from the player list, the lobby counts and the website feed. `aihost pilots` lists them. With names off the next host is handled as in v968f12m (drones on the AI station, the host counted as a pilot). v968f12o: `aihost wrecks on\|off` (on by default, taken when a host is accepted): an AI aircraft whose pilot bails out or is killed is not removed at once - the host stops sending it, so the server flies the wreck down itself (frames about 3.5 a second: falling, nose down, rolling, engines stopped) and removes it at sea level, 20 s after the host's own wreck came down, or after 100 s. Everybody gets the kill line then; the pilot who shot it gets his cyan line at once (msg 33 + 76). With wrecks off the aircraft is removed at the loss, as in v968f12n. `aihost web on\|off` (on by default): the AI pilots are listed in the website's who's-online feed as pilots (name, arena, side, state) and counted in its totals; the admin console's counts stay the real sessions. v968f12p: the public ticker counts (connected / in arena / flying) leave the AI host out and count the AI pilots (`aihost web`). v968f12q: a wreck's frames carry its turning rates so the client turns it between frames; `aihost wreckrates 1\|-1\|0` (at once): 1 = as computed, -1 = signs reversed (try it if a wreck twitches back between frames), 0 = no rates. v968f12r: `aihost byname on\|off` (on): a host whose definition file carries the NAME of an open arena joins that arena (same terrain needed, else refused with the terrain to set; `aihost room <id>` comes first; a name no arena has = the host's own arena) - host files `GameDefsAI\AI_NAW.cfg`, `AI_FFA.cfg`, `AI_TC.cfg` with the any-map script `GameDefs\AIArena.spp`. `aihost text on\|off` (off): the host script's Message() lines are shown to the pilots; off = written to the log only. `aihost wreckhz <n>` (10): how often a second the wreck thread moves the falling wrecks; 0 = with the host's datagrams. v968f12s: the scene production message (msg 71) is not sent to an AI host (it crashed the host in Territorial Combat). v968f12t: a host is attached to a pilots' arena only when its definition seats the countries as the arena does at that moment (the cfg line `Translation=`); otherwise it is refused and the log gives the line to write - after a team rotation the line must be changed and the host started again. AI pilot names: `ai_pilot_names.txt` beside server.py, one name per line (`#` = comment), read when a host connects and handed out shuffled; a name of a pilot in the database or online is never used; when the list runs out the rest are AI_Pilot_n. Pilots with a listed name get a rank of 1..5. `aihost score on\|off` (v968f12v, on; takes effect at once): a pilot who shoots an AI aircraft down gets the kill exactly as for a pilot's aircraft - kills, Kills > Fighters / Bombers, the plane's value + the Destroy Plane Bonus into his fighter or bomber score, rank, kills in a row and aces, Country Scores, the arena mode's ladder board; his score screen is refreshed at once. Not booked: a kill by an AI aircraft, a kill of an AI aircraft of his own side (free-for-all arenas excepted), anything in an arena without scoring (the AI test arena is one). Ground-damage reports of the host's aircraft are logged, not applied (v968f12u). `aihost drain on\|off` (v968f12w, on; at once): the host script (TC: AITC.spp, script 15; Nations at War / Free For All: AIArena.spp, script 16) fills every country with AI aircraft up to a team size (`nfill`, 6) counting its real pilots, at most 4 AI, never below `nkeep` (0) - both numbers are set at the top of Setup() in the script. When a country has more AI aircraft than that, the script asks and the server takes ONE out (a fighter before the bomber, the one farthest from every flying pilot): it disappears from the pilots' clients without a kill line, its pilot leaves the player list / lobby count / website, the host deletes it. One aircraft per 5 s per host. off = the script still stops replacing lost aircraft, nothing is taken out. The `aihost` status line shows aircraft taken out, whether the host obeys the delete, and the real pilots by country as the script counts them. `aihost spdelay <ms>` (v968f12x, 0 = off) is A TEST AID for a host on the same PC: the start-place answer to an AI host is held back that long, as if the host were that far from the server (a host 120..160 ms away lost four aircraft in five until host scripts 17 / 18). Leave it 0 on the live server. **v968f13a, the fence:** `aihost fence [on\|off\|<km>]` (on, 13 km) - an AI aircraft that stays more than that far outside the box around the map's scenes for 20 s is taken out: an ordinary delete for the pilots who hold it, its pilot waits in the hangar for the next aircraft of his country (the player list does not change), and the host is asked to delete it (msg 3) so that its script makes a new one at the front. The first request to a host is a probe: nothing else is taken out until the log says `the host DELETED aircraft .. when asked` (or, after 20 s, that it STILL FLIES IT - a deaf host keeps its aircraft unless it runs script 19 or later, which gives a lost slot up itself). Every aircraft that crosses gets a `LEAVING the area` line with its position, heading, speed, age, nearest enemy and frame flags. `aihost where` lists every AI aircraft with its position, its distance from the middle of the scenes and whether it is inside. A map without a scene table (mapdata\fa_scene_profiles_trnNN.json) has no fence. Script 19 lines: `9SSSTD` (900000 + slot x 100 + task x 10 + damage / 10) = an aircraft crossed the script's own fence and is sent home; `40000 + slot` = the script gives the slot up. **v968f13e:** `aihost rotate on\|off` (ON) - a new aircraft goes to the AI pilot of its country who has waited longest in the hangar (before: the lowest number, so some names hardly flew again); `aihost revive on\|off` (ON) - a hole of more than 2 s in a host's stream is logged and no aircraft is judged for silence for 5 s, and an aircraft taken out for silence (20 s without a frame) that the host sends again is taken back under its number; the command also reports holes and aircraft taken back per host. `aihost pilots` shows how long a pilot has waited. AI pilots per arena: 40 (was 32). **v968f13f:** `aihost deadhost on\|off` (ON) - an AI host that still answers the transport but has sent no aircraft frame for 45 s (a crash standing on its error box) loses its aircraft and AI pilots as if it had left; they come back if it sends again. |
| `ailist [on\|off]` | v968f9o, OFF: the AI station (the owner of tanks, lorries, trains, ships on every client) is sent with PlayerIndex 0, so the clients leave it out of the private-message list. `on` = the old value, listed as "AI". A client takes a change when the station is next registered on it (arena entry). With `slotmin 0` the old value is always sent. |
| `slotmin [0\|1]` | v968f9n, 1: the lowest PlayerIndex a pilot entering an arena gets. A pilot on index 0 is missing from every other client's private-message target list (the client skips index 0), so 0 is only there to reproduce the v968f7a wire. Pilots already inside keep their index. |
| `mlist [on\|off]` | Bundling of AI frames into message lists (singles for a pilot the lag watch has confirmed late). |
| `lagperf [on\|off]` | The lag/performance CSV in `logs/`. |
| `ship damage [on\|off]` / `ship hit <onum> <power> [box 0-3]` / `ship sink <onum> [now]` / `ship repair <onum\|all>` / `ship strength <pct>` / `ship sinkdelay <s>` / `ship wreck <s>` / `ship relay\|killline\|deck\|ff on\|off` | v968f10r, ships can be sunk. `ship damage` shows the switches, the hull table (4 boxes per ship; a hit counts power - armour; a box at 100 % destroys her; battleship 130000 / carrier 90000 / cruiser 60000 / cargo 30000 / U-boat 20000 per box) and every ship's hull in % with who did the damage; `off` stops all ship damage. `hit` books a test hit (a 1000 kg bomb is about 37000, a torpedo 26000-44000, gun fire under 100 does nothing) and shows it to the pilots in flight near her; `sink` destroys her (she burns for `sinkdelay`, default 90 s, then sinks; `now` skips the wait); `repair` clears the damage of a ship that is not destroyed; `strength 200` = twice as tough. `relay off` = hits are booked but not shown on the clients before the kill; `killline off` = an AI line instead of the game's kill line; `deck off` = a damaged carrier keeps its flight deck open; `ff on` = a pilot can damage ships of his own side. `ship list` shows the hull too. **v968f10t:** boxes are 0 port fore, 1 starboard fore, 2 port aft, 3 starboard aft; the clients are shown smoke per box (blast, then smoke) as the damage builds, and a destroyed ship is moved by the server: she stops, lists to the damaged side for `sinkdelay` seconds, then goes under and is removed `wreck` seconds later. `ship smoke <onum> <box> <state 0-5>` sets one box's smoke for a look at the effect, `ship smokemsg off` stops the smoke messages, `ship z <onum> <m>` sets a ship's height (test). `relay` is off by default now (it had no effect on the clients). **v968f10u:** a ship's points are shared by damage - every pilot with 10 % or more of it gets that share of the value and one ship credit (HQ Scores "Ships", in-flight "Ship Assists"); only Dogfighting, Territorial Combat and Events arenas score. |
| `sea` / `sea list` / `sea on\|off` / `sea speed <mps>` / `sea screen air\|asw` / `sea spacing <percent>` / `sea mapbox on\|off` / `sea ships65 [on\|off\|<seconds>]` / `sea shipcost <kg>` / `sea shipcap <n\|0>` / `sea landmass <room>` / `sea supply <room> <from port> <to port>` / `sea lift <room> <camp> <n tanks> <target scene>` / `sea beach <room> list` / `sea beach <room> add <mark \| x y> [name]` / `sea beach <room> sea <n> <mark \| x y>` / `sea beach <room> del <n>` | v968f10w, sea transport (only on maps whose `mapdata/sealanes_trnNN.json` has `landmass_by_territory`; the English Channel: england / continent). `sea` shows the switch and the numbers (8 tanks or 60 t per transport, 11 m/s); `sea list` every run at sea with its state (out / unloading / home), transports, escorts, lead position and load; `sea off` stops NEW runs (ships at sea finish). `sea landmass` shows the arena's settings (tank lift mode, escorts, supply), each port with its land, owner, ship units and stock, and the marked beaches - look here first when no ship sails. Since v968f10y it also shows where the ships wait off each port (worked out from the port's piers: 600 m beyond the outermost one, or the anchor set by hand with `ship port <room> <scene> anchor <mark>`), and every unit taken or returned is written to the `SEA` log as `camp N ship units a -> b, port P c -> d`. `sea supply` sends a supply ship by hand between two ports of one camp (up to 60 t of what the destination lacks; the source keeps half its capacity); `sea lift` sends a tank lift by hand (attack on the scene, same rules as a trigger: factory across the water, embarkation port, landing by the arena's mode, landing within 60 km of the target). `sea beach add` marks a waterline point for the mode 'land on a beach' (fly over it and type `##mark <label>` first, or give x y); `sea beach .. sea` sets where the ship stops off that beach (default 300 m off, on the side she comes from). Every ship of a run costs one ship unit from her port, returned when she is home. v968f11b: the client's 'send me the ships' request (msg 65) is answered with the arena's ship list - a far carrier becomes a start field and ships show beyond object range; `sea ships65` shows the counters, `sea ships65 20` also sends the list to everyone every 20 s (default: only when asked), `sea ships65 off` stops answering. v968f11a: transports lie 150 m off the pier heads, broadside; convoy distances are the wartime ones (single column, 500 yd between ships; escorts on the anti-aircraft circle 2,000 yd from the nearest ship - `sea screen asw` = the anti-submarine day table, `sea spacing 50` = half distances); the escorts wait at a rendezvous point about 3 km off the port and join / leave the convoy there; every convoy and task group is ONE box on the map (`sea mapbox off` = one icon per ship). v968f10z: a ship unit costs 5,400 kg of the port's metal (`sea shipcost`, 0 = the common 500 kg) and a port builds up to 20 held (`sea shipcap`, 0 = no cap) - about one ship every 4 minutes per port; `sea landmass` shows each port's metal and the level at which the next ship is built; each ship built is one `UNITS` log line. Arena settings on the web: Tank columns across the sea land at / Escorts per sea convoy / Supply ships / Scheduled supply ship every. Log tag `SEA`. |
| `sea plan <room> <camp> <target scene>` | v968f11p; changes nothing, nothing sails. What a tank lift to that scene would do: the land the target stands on and where the lands come from (the water map, or the sea-lanes file on the Channel), the arena's landing mode and friendly-port range, and per tank factory across the water: the port of embarkation, the landing (port or beach, with its grid square), the distance by sea against the straight line, the drive from the landing to the target, where the ship stops and where the column forms - or why there is no lift. Landing modes (website, TC tab): `auto` (default) = a friendly port within the range (30 km) of the target, else a beach found on the water map; `beach`; `friendly`; `port`; `off`. Related switches in server.py: `SEA_LAND_FROM_MAP`, `SEA_BEACH_FROM_MAP`, `SHIP_ORPHAN_HOME` (escorts of a lost flagship sail home), `SHIP_JOIN_SINKING_S`, `SELECT_AFTER_CREATE_FIX`. |
| `sea asw` / `sea asw on\|off` / `sea asw say all\|results\|off` / `sea asw set <figure> <value>` | v968f11q; ON. U-boats are hunted: a cruiser that is on station in a screen or lying idle goes after an enemy boat that gives herself away (fires torpedoes, is seen diving by a warship or a pilot, or is picked up by ASDIC within 1,400 m), drops patterns of 6 depth charges when she passes over, and returns to her station afterwards. At most 2 hunters per boat and never more than half of a group's escorts. A boat with a hull box half gone is forced to the surface for good; a box destroyed sinks her. `sea asw` shows the state, the figures, the running hunts and the totals. Figures for `set`: sonar, sonarpct, datum, hunters, speed, radius, core, reach, power (percent of a hull box per pattern at the core), pattern, charges, gap, blind, lost, max, forceup, evade. `say`: all = hunt start + results as AI lines to the arena, results = forced up / sunk only, off. Log tag `ASW`. Test with `sea battle <room>`. Not kept over a restart. |
| `sea water` / `sea water <room> <x> <y>` / `sea water <room> <mark \| @pilot>` / `sea water <room> path <from> <to>` / `sea water on\|off` / `sea water margin <metres>` | v968f11i, water awareness. The server knows where the sea is from `mapdata\water_trnNN.bin` (made once per terrain by `python fa_watermap.py "<game folder>"` out of the client's own land-type map; no file = that terrain sails straight lines as before) and ships go round the land: sea runs, `ship sail` without a hand-mapped lane, `ship goto`, U-boats, the staged battle. `sea water` alone shows the switch, which maps are loaded and the search counters. With a room and a point it answers WATER or LAND and how far the other is. `path` lists the legs a ship would sail between two ends (each a port scene number, a `##mark` label, `@pilot` or `x,y` without a blank) with the length against the straight line. `off` = straight lines everywhere again. `margin` = how far a leg stays off the land at least (default 250 m, 255 at most; routes ask for 600 m first and take less only in narrow water). Log tag `WATER`. |
| `sea landway` / `sea landway on\|off` / `sea landway bridges on\|off` / `sea landway <room>` / `sea landway <room> <x,y> <x,y>` | v968f11s; ON, bridges used. Water awareness of tanks: a tank whose straight line to its goal crosses water (the terrain's water map, 128 m cells) takes the way over land - water is a wall, the terrain's bridges (objects named ..Bridge.. in the tables) are the crossings. `<room>` lists the bridges of the room's map and the counters; `<room> <x,y> <x,y>` shows the way a tank would take between two points. `bridges off`: no tank takes a bridge, water is a wall everywhere (use it if tanks look wrong on a bridge deck). `off`: straight lines as before v968f11s (beaches may ford 200 m again). No way over land within 2 x the straight line + 8 km: the tank drives straight as before, said once in the log. Log tags `LAND`, `TANK`. Not kept over a restart. **v968f11y:** `sea landway nosend on\|off` (ON: a column that would have to drive and has no way over land is NOT SENT - the next factory is asked; off: it is sent and drives straight, as in v968f11s), `sea landway link <room> <scene> <scene>` (may a column be sent between two scenes, and whether the answer comes from the table), `sea landway table <room>` (makes `mapdata/landways_trnNN.json` for the room's map in the background: the scene pairs within 60 km without a way over land). |
| `navy front` / `navy front on\|off` / `navy front min <km>` / `navy front <room> <camp>` | v968f11u; ON, 15 km. Task groups whose script says `"station": "front"` (all generated ones) are placed when they are raised: on the checked square of open sea (the script's `"stations"`) nearest an enemy scene that is still on their own side of the line, no nearer to an enemy scene than `min`, 12 km from the other task groups in the room - by the scene owners in that room at that moment. `<room> <camp>` shows the station a group of that camp would take now. `off`: the patrol written in the script. Task groups are ON by default since v968f11u (`"enabled": false` in `mapdata/fleets_trnNN.json` switches a group off; the arena setting "Naval task groups" = `{"groups": []}` switches them off for one arena). Log tag `FLEET`. Not kept over a restart. |
| `navy auto` / `navy auto on\|off` | v968f11v; ON. Task groups come by themselves: raised when a pilot enters an arena whose map has a fleet script (`mapdata/fleets_trnNN.json`), in every arena (economy or not), before the pilot's first airfield menu; a lost group is raised again after its `respawn_min`. `off`: only `navy spawn` raises a group. `navy spawn` does not raise a group that is already at sea in that room (`navy del <gid>` first). Log tag `FLEET`. Not kept over a restart. |
| `navy respawn` / `navy respawn hangar\|script\|<minutes>` | v968f12d, default `hangar`: how long a LOST task group (flagship destroyed) stays away. `hangar` = the repair time of an airfield hangar by the repair model (Small Hangar: 36 min with the present repair settings, it follows them); `script` = each group's own `respawn_min` (30 in the generated scripts); a number = that many minutes for every group. The clock runs from the moment the flagship was destroyed; the group is raised while a pilot is in the arena (else at the next entry) and its team gets "AI: <group> has respawned with Y ships and Z carriers at <grid>." An arena reset brings every group back at once. Alone: lists the groups that are waiting. |
| `navy grid <room>` / `navy script <room>` / `ship grid <room> <square>` | v968f13n, **map squares in naval scripts**. A position in a fleet script or on the ship console can be written as the square the game's map shows - `61,BM` (row number, column letters; also `61BM`, `BM61`, `61 BM`) - as well as `x y` in metres or a `##mark` label, as before. A square = its middle; if the middle is land or hard against it, the spot of that square with the most sea room; a square that is all land or not on the arena's map is refused with the reason. `navy script <room>` shows each group's points as squares and what is not raised; `navy grid <room>` rewrites any script in squares, ready to copy; `ship grid <room> 61,BM` shows one square (middle in metres, water or land, where a ship would go). Takes squares: `ship spawn <room> <class> 61,BM [camp] [hdg]`, `ship goto <onum> 61,BM [mps]`, `ship route <onum> <mps> 61,BM 61,BQ ..`, `ship move`, `ship marks <room> set <label> 61,BM`, `sea uboat`, `sea battle`, `sea water`, `ship beach / port / lane`. Maps differ in size (65 km = 32 x 32 squares, 131 km = 64, 262 km = 128, Korea 256) - since this build the server's labels follow the arena's own map. Full guide: `NAVAL_SCRIPTING.md`. |
| `mapicons` / `mapicons <room>` / `mapicons on\|off` | v968f13o, **map icons per arena, each kind by itself**. Set on the website: arena page > Flight & ground > Ground objects on the map > *Each kind of icon by itself*. Kinds: tank columns, paratroops, road convoys and vehicles, supply trains, ships and ship groups, U-boats, carriers, friendly planes on the big map. Each is **Shown to everybody** (default), **Own team only** (a pilot sees his own side's icons; the enemy has to be found - carrier battles) or **Hidden**; *All of the above at once* overrides the rows. Carriers are never hidden from their own team (it spawns on them). The server simply does not send the hidden icons: the in-flight map follows at its next refresh (about 30 s, no re-entry), the ships on the HQ map at the next arena entry. Pilots of an observer camp see both sides under *Own team only*. `mapicons <room>` shows what an arena is set to; `mapicons off` = every icon to everybody on the whole server (as before v968f13o), `mapicons on` = the arena settings count again. The old tick *Show tanks / trains / soldiers on the map* is the game's own all-or-nothing flag and is unchanged. |
| `repair dial <room_id> [0..100]` | v968f12e: prints the arena's buildings table - for every building class placed on the map the damage needed and the armour on the typical TC map, by the map's own table and with the arena's dial (or with the number given), and how many rockets / heavy bombs that takes. The dial itself (0 = like the typical TC map, 100 = the map's own table) is set in the web arena editor: Arena settings > Buildings (damage needed). |
| `tc paratrigger` / `tc paratrigger on\|off` | v968f13u; default on. A kill by a pilot's dropped troops that takes an ARMED enemy scene to the trigger line (60%) triggers it in his name, exactly as his own bomb would: +500, his country's attack column, the trigger lines, the scene disarmed until repaired below 25%. Below 60% nothing is triggered (troops capture from 50%: a capture at 50-59% has no trigger). The pilot must be in the arena and still on the side of his stick, otherwise no trigger (one log line) and the next kill by a plane triggers the scene. `off` = only a plane's kill triggers, as before. Without an argument: the state and how often it acted. |
| `tc defendat` / `tc defendat supplied\|always\|never` | v968f11y; default `supplied` (v968f11s: `stock`, now read as `supplied`). Where a defending tank column forms. `supplied`: at the threatened scene when that scene's OWN stores hold the ammunition and fuel for at least one tank - as many tanks as they equip, the scene pays, the units come from the camp's tank producer; otherwise at the nearest supplied own scene (forward staging) or the tank producer, and it drives to the scene (by ship across water; no way over land = not sent). `always`: at the threatened scene whatever it holds, loaded from the producer (the rule from v585f5 to v968f11r). `never`: never at the scene. Shown in `tc status`. Not kept over a restart. |
| `tc troopsaboard` / `tc troopsaboard reset on\|off` | v968f12a: the troop ledger - how many paratroopers the server has booked aboard each pilot in an arena (a chute from a transport with 0 booked is read as a cargo chute: no soldier). `reset off` stops the ledger from starting at zero with every new plane (default on). |
| `tc stickbox` / `tc stickbox on\|off` | v968f12b, default on: the map record of a paratroop stick carries the stick id, so the client draws the box round that stick's soldiers (off = the old fixed id 1: a box for the first stick of a run only, an icon for the others). Lists the troop records of every arena. |
| `ship wirehold` / `ship wirehold on\|off` | v968f12c, default on: the throttle and rudder words of every ship update are computed for the CLIENT's ship (the game's own AIUNITS .spi numbers x the class speed factor 2.0), so it holds the speed and yaw rate we send until the next update. off = the server's own controls (v968f5): the client's ship surges ahead between updates and is pulled back - rubber-banding. Takes effect with the next update; lists every ship under way with the words sent. |
| `ship hqrelease` / `ship hqrelease on\|off` / `ship splash` / `ship splash <seconds>\|off` | v968f13m. **hqrelease** (default on): a pilot who opens the HQ no longer holds the carriers of his arena - the server deletes them on his game and sends the ship list, so the carrier stays on his map as a start field; she is created for him again after his next start. Reason: a carrier that goes on sailing in the game of a pilot who sits in the HQ leaves her deck behind, and the next start from her drops the plane into the sea beside her (Scraps 12-15: 5 of 5; live logs: 15 of 40). `off` = as before v968f13m. **splash** (default 6 s): a crash that soon after a start on a carrier - nobody named, not hit, no collision, not cleared for take-off - costs nothing (no score, plane, pilot or death; one DEATH log line `in the water ... NO loss`). `ship splash off` = booked like any other crash. Either word alone shows both settings and how often each has acted since the server started. The log tag is `CARRIER`. |
| `ordn` / `ordn on\|off` / `ordn offset <9..84>` / `ordn wait <seconds>` | v968f11l, reworded v968f11n; ON, log only (tag `ORDN`). A line whenever a pilot's plane releases a bomb, rocket or torpedo (a counter of the ordnance word in his own plane updates goes down): pilot, plane, WHAT left the plane (`1 bomb (wing 1)`, `4 bombs (centre)`, `1 rocket (wing 2)`), the word, grid, height above sea level, his speed and sink rate (from his own frames, 'about'), and for a bomb the time the CLIENT needs to arm it - 4.5 s - speed/100 - 3 x sink/100 (sink only while descending), at least 0.2 s; a bomb that touches anything sooner is removed without explosion, damage or crater. `wait` seconds later (45) a second line lists what his client reported in that time, each with its time after the release (`+8.6 s damage on ground objects (msg 31); +9.6 s crater (msg 52)`) - or `NOTHING reported`, the trace of a bomb that did not go off. Two releases close together list the same reports (the server cannot tell whose they are): count them. Counters going up = a re-arm; the loadout arriving after a spawn is no line. A word that changes more than 40 times in one life is not an ordnance word: that life goes quiet, and after three such lives the log switches itself off (`ordn offset <n>` then `ordn on`). Nothing is sent to anyone. |
| `roomnotify` / `roomnotify list\|echo\|off` | v968f11o; default `list`. What the pilots in the lobby are sent when somebody creates an arena. `list`: the arena list (0xd2) - the new arena shows up on an open Arenas page, nothing else happens on their side. `echo`: the creator's 0xdc as before v968f11o - it also starts a once-a-second msg-67 poll on every one of them until they enter an arena (the PROTOWATCH flood of 12-05). `off`: nothing; they see the arena the next time their Arenas page asks. Pilots inside an arena are never told in any mode. Log tag `ROOM-ECHO`. Not kept over a restart. |
| `killscore [on\|off]` / `killscore buildings [on\|off]` | v968f11k. `killscore` (default ON): the killer of a tank, soldier, lorry or train gets his stat block in the same packet as the kill entry, right behind it. The client stores a kill line with the pilot's score as it is when the kill entry arrives and prints it, with `Score:` = the difference, when the next stat block comes - sent ahead of the entry (the old wire, `off`) the block of one kill paid the line of the kill before (Taurus 12-02: eight tanks, `Score:250` seven times and `Score:-920` from the crash that followed). `killscore buildings` (ON since v968f11l): the msg 36 of a booked building kill carries a running total of the score the client files the plane under (the class byte of its `.pli`: fighter score for the 80 fighters, bomber score for the rest), so every line reads `Score:<points of that object>`. `off` = the wire of v968f11k: a fighter's line reads `Score:0`, a bomber gets one number for a whole pass. The points are booked the same either way. |
| `sea battle <room> [x y \| mark \| @pilot]` / `sea battle clear` / `sea battle` | v968f11g, a staged fight for testing ship guns and U-boats without waiting for anything to sail. Per side a cargo ship, a cruiser and a U-boat are put down stopped, all inside each other's gun and torpedo range (no ship units are used). Without a point: 6 km straight off the first port; `@name` = at that pilot's position (part of his name, he must be flying); or x y / a `##mark` label. Within seconds the cruisers shell the enemy cargo ship and the U-boats dive and fire; the first torpedoes arrive after about 80 s. One battle per arena; `sea battle clear` removes all of it, wrecks included. Since v968f11i it is staged on water (a spot that would put ships on land is refused unless the word `force` is added). `sea guns hit 60 30` makes the gunnery quicker to watch, `sea uboat list` shows the boats. |
| `sea guns` / `sea guns on\|off` / `sea guns power <percent>` / `sea guns salvo <seconds>` / `sea guns hit <percent near> [percent far]` | v968f11f, ship guns count. Ships of opposing sides inside gun range shell each other and the server books the hits (the clients only draw the fire). The guns are the game's own per class (`sea guns` prints the table): battleship 20-1,000 m shell 900 and 250, cruiser 200-2,300 m shell 850, carrier 200-2,400 m shell 300, cargo 100-2,000 m shell 250, U-boat none. A hit counts like a pilot's hit of that power, so at 100 % only cruisers and battleships can hurt a hull (a cruiser takes 500 a hit off a cargo ship's 30,000); `power 200` doubles every shell (cargo ships then hurt cargo ships). `salvo` = seconds between salvoes (default 6), `hit` = chance per shell at the minimum and at the maximum range (default 20 and 5). `off` = ships fire for show only, as before. Log tags `SHIPGUN` (opens fire / ceases fire) and `SHIPHIT` (every hit). A U-boat dives 500 m outside the gun range of a ship that can hurt her. |
| `sea uboat <room> <camp> [x y \| mark]` / `sea uboat` / `sea uboat list` / `sea uboat dive\|surface\|auto <onum\|all>` / `sea uboat home <onum\|all>` / `sea uboat del <onum\|all>` / `sea uboat on\|off` / `sea uboat hide on\|off` / `sea uboat warn on\|off` / `sea uboat set <name> <value>` | v968f11e, U-boats (first cut). The first form puts one to sea for the camp: it costs one ship unit of the camp's nearest port (returned when she is home); without a point she appears 2.5 km off the camp's first port and patrols round a station 6 km off it, with a point (x y, or a `##mark` label) she appears there. She dives when an enemy plane in flight comes within 3 km (18 m in 30 s; below 12 m she is taken off the enemy's clients, map and ship list; up again 3 minutes after the last plane), hunts enemy ships within 20 km (loaded transports first), fires 2 torpedoes from inside 1,500 m (50 % each, a hit counts like a pilot's torpedo; 14 aboard, 60 s between salvoes since v968f11h - `sea uboat set reload <seconds>`) and goes home when they are spent or after 60 minutes. `sea uboat` alone shows the switch, the counters and every number; `list` each boat with position, depth, speed, torpedoes and target; `dive` / `surface` hold her down / up by order, `auto` hands her back to herself; `home` sends her home; `del` removes her (unit not returned); `hide off` = she only goes under and stays on the enemy's clients; `warn off` = the submarine is not named (v968f11h, default on: every torpedo hit gives the whole arena one AI line, 'GE submarine has torpedoed the GB cargo ship at <grid>.', or '... has torpedoed and sunk the ...' in place of the ordinary destroyed line; nothing is said when she fires or misses); `set` changes a number: depth, dive, rise, hidedepth, sight, clear, surfspeed, subspeed, detect, range, hit, torpedoes, salvo, reload, patrol, radius. The `UBOAT` log tag carries every dive, contact, salvo, hit and miss. |
| `car decoylane on\|off` | One kill-line decoy at a time per client, so every lorry kill prints its line (v968f9f; off = the old timing). |

---

## 4a. Reserved staff-tag names

Players cannot create a pilot whose name carries a staff tag: **`@FA3`, `@FA`, `@HQ`,
`@FAVG`, `@VR1`** (case-insensitive, tag anywhere in the name). The pilot-create is refused,
no create-echo is sent (so the pilot is never registered), and the player is told:
`The name "X" is reserved for staff and cannot be used.`

- Applies to **in-game pilot creation** only. Ordinary names that merely contain the letters
  (e.g. `Falcon`, `Fafnir`, `HQof`) are **not** blocked — the `@` is what makes a tag.
- The server-console `gen <account>` is **exempt**, so staff accounts such as `sysop@fa` can
  still be created by the admin.
- Not retroactive: existing pilots are not renamed, and a moderator does **not** need the tag
  in their name to have powers (rights come from `admin_rights`, not the name).

---

## 5. Quick reference

```
console:  kick <pilot> [text] | ban|banall <pilot> [hours] [msg] | unban|unbanall <pilot> | bans
          gag|gagall <pilot> [hours] | ungag|ungagall <pilot> | gags
          mod <pilot> [rights] | unmod <pilot> | mods | say <room|all> <text> | broadcast <text>
in-game:  ##Ban/##BanAll <player> <hours>   ##UnBan/##UnBanAll <player>
          ##Gag/##GagAll <player> <hours>   ##UnGag/##UnGagAll <player>   ##GagRoom / ##UnGagRoom
          ##JoinDisable / ##JoinEnable      ##ResetGame      ##GSM <player> <text>
          ##killp / ##ejectp / ##crumblep / ##nofuelp <player>
          ##EventOpen [s] / ##EventClose / ##EventFight (##StartEvent) / ##EventHold / ##EventEnd [winner]
          ##EventReset / ##EventStatus      ##FlyDisable / ##FlyEnable      ##GunsCold / ##GunsHot / ##GunsStatus
          ##Flag [<pilot> | remove <pilot> | clear]      ##EventScores           (event scripts: Kill The Flag, standings)
console:  event open|close|fight|hold|end|reset|fly|status|scores <room> ...   guns <room> cold|hot|status
```

---

## 6. Still open

- **Event lock, client limits (v968f9k):** during a hold with nothing scheduled the weapons-only lock
  shows a placeholder countdown (90..70 min) and "Event will be started in MM:SS" every 15 s - the HUD
  clock cannot both start from 0 at the fight and stay silent before it. A pilot whose grey event
  button ("Fly button enabled from the start" unticked) was lit once keeps it lit until he restarts the
  game; `##FlyDisable` still greys him through the other flag. The 0x74 state is re-sent at every HQ
  open of a room a host has switched (harmless, a little chatty).

- **Lobby "for all games" dialogs**: the client reads GagAll/BanAll minutes from a 25-byte 0xDA
  lobby attach (offsets +0xd / +0x11); we send the 15-byte safe form, so a globally banned pilot
  is kicked at pilot select instead of seeing that dialog.
- ~~Sysop roster section~~ — done in v954f5: moderators are listed under **Sysops** in the chat/arena
  roster. The client derives that group from the player's rights (bit 0x02 set, bit 0x01 = incognito
  clear), which the server now sends in msg 218 (own) and in the msg-62 roster record byte +5 (peers).
  `mod <pilot> hidden` makes a sysop incognito (listed under his nation), `mod <pilot> visible` undoes it;
  peers see a change at their next arena entry.

---

## 7. Configuration

At the top of the moderator section in `fa with web server.py`:

| Flag | Default | Meaning |
| --- | --- | --- |
| `MODERATORS_ENABLED` | `True` | Master kill-switch for the whole moderator layer. |
| `MOD_RIGHTS_DEFAULT` | `1` | Value written by `mod <pilot>` when no rights value is given. |

Ban and gag state (`BANS`, `GAGS`, with their scope) persists in `moderation_state.json`.
