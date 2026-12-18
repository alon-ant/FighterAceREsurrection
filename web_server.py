# =============================================================================
# FA Server - web interface (separate module, launched as a daemon thread from the
# main server file). Login / launcher / ladder / admin panel / arena settings / live console.
#
# CHANGELOG
# 2026-12-15 (c): the ticker on the login page is part of the page now, not a frame: the three numbers are written in by the
#   server ({{connected}} {{in_arena}} {{flying}}) and refreshed every 5 s by a script the launcher's old Internet Explorer
#   control can run (Alon's screenshot: 'Script Error .. Expected identifier .. /ticker' - fetch() / .catch() do not exist
#   there, and a frame fires the launcher's navigation events twice). /ticker (the badge for other sites) got the same
#   script and shows its numbers at once; /ticker.json takes a query string. ticker_counts(), TICKER_JS.
# 2026-12-15 (b): the players-online ticker on the login page (Alon: 'add the simple ticker "/ticker" to the login page so
#   pilots can see the general number of players on the server on the initial username and password page'): the built-in
#   login page and web_pages/login.html carry the /ticker badge in an iframe under the heading. /ticker itself is unchanged.
# 2026-12-15: THE LOGIN PAGES ARE FILES (Alon: 'move the login response html code ... out to an external html file so that
#   it can be manipulated with ease'). web_pages/login.html, login_failed.html, welcome.html (the page after login),
#   register.html, register_ok.html, register_failed.html - read again whenever they change, {{user}} / {{admin_link}} /
#   {{account}} / {{error}} filled in, the built-in text used when a file is missing. See web_page(). The pages look as
#   before; the account name on the welcome page and in the registration answers is now escaped.
# 2026-12-14 (b): ADDRESSES OF ACCOUNTS, STAFF ONLY (Alon: 'a new tool that will allow us to associate an ip address with
#   accounts/players. we have had multiple instances of players creating accounts and posing as new pilots').
#   * /admin/ips (admins only, linked from the administration page): new accounts and which known accounts were seen on
#     their addresses, every address used by more than one account, and a lookup by account, pilot or address. Reads the
#     table account_ips - the game server (v968f13d) writes the game logins into it.
#   * This file adds what only the website sees: the address an account is REGISTERED from (/register) and its website
#     logins (/login, and /auth when the browser itself calls it - not when the game website's server does).
#   * 'Read the old run logs now' starts fa_ip_backfill.py as its own process (never inside the game server).
#   * A renamed account keeps its rows (ACCOUNT_REFS); a deleted account's rows stay, marked '(deleted <day>)'.
# 2026-12-14: HOT GUNS BY RANK - the rookie arena (Taurus via Alon: 'an arena where we can limit hot guns to 1LT and under
#   ... Any account that has a pilot ranked Capt. or higher gets cold guns ... a webserver switch per arena on the
#   settings page'). Edit Arena > General > 'Hot guns by rank': a tick box and the highest rank that keeps hot guns
#   (First Lieutenant unless changed). Stored as rank_guns 1/0 and rank_guns_max (rank index 0..12) in the arena's
#   settings; the game server (v968f13b) reads them - an older server ignores them.
# 2026-12-13 (c): THE CONDUCT LOG, STAFF ONLY (Taurus via Alon: 'a section for tracking for escaping out or crashing out?
#   Same for chute shooters?' - Alon: yes, 'private to admins only').
#   * /admin/conduct (admins only, linked from the administration page): per pilot, how often he left a moving plane with
#     Esc (damaged / got away with it / hit in the last 30 s / undamaged), closed the game or lost the connection in the
#     air, and shot a pilot under his parachute - and the single events below it. Period, arena and pilot can be chosen.
#     Reads the table pilot_conduct, written by server v968f12z. Nothing of it is shown to the pilots.
#   * Delete pilot also removes his own conduct rows; a pilot rename carries them along (PILOT_REFS).
# 2026-12-13 (b): LEADERS FOR EVERYBODY + SHIP KILLS (Taurus via Alon: 'Ship kills leaderboard for pilots/squads. Also, can
#   we show current leaders to the public? right now it's just on the admin panel').
#   * /leaders - the player / squadron of the week / month page without a login (the same code as /admin/leaders, which
#     stays). Its arena box offers the arenas that have something in the chosen period. Linked from the ladder page
#     and the dashboard.
#   * a fourth pair of boards, 'Most ship kills' (pilots and squadrons), from pilot_stats_daily.ships - written by
#     server v968f12y (one for every ship credit a pilot is booked). With an older server, or before the first ship
#     goes down, the board reads 'No data yet'.
# 2026-12-13: RELEASE SCORE RESET + DELETE PILOT (Alon: 'a database reset button that will reset the score across the
#   entire database for the release of the game. it will reset all scores an ranks to 0 as if they just joined up' -
#   'a delete button for pilots').
#   * /admin > User Management > 'Score Reset': POST /admin/reset_scores. The admin types RESET; the database is first
#     copied to db_backups/fa_server_before_score_reset_<stamp>.db (SQLite's own backup, checked) - no copy, no reset.
#     Then, in one transaction: every score / rank / counter column of EVERY pilot to 0 (SCORE_RESET_PILOT_COLS - the
#     HQ Scores screen and the three ladder boards), and when ticked the squadrons' totals and the rows of
#     pilot_stats_daily (player / squadron of the week / month). Accounts, pilots, names, squadrons and their members,
#     staff rights, arenas and their settings are not touched. Pilots who are connected see it at their next spawn or
#     HQ screen (the server fills msg 25 / 88 from the database every time).
#   * /admin > Pilot Stats: Delete per pilot, POST /admin/delete_pilot. Refused while that pilot is connected. Removes
#     his row, his room memberships and his week / month rows; the row is written to the log first ([WEB] line, JSON)
#     so it can be put back by hand. His account and its other pilots stay; arenas he created stay.
# 2026-12-05: QUIET DROPPED CONNECTIONS on the port-80 redirector too.
#   A client that resets its connection while a worker waits for its request line (the FA
#   launcher's embedded browser closing after the game starts, a port scanner) raised
#   ConnectionResetError out of the handler, and socketserver's default handle_error printed a
#   20-line traceback on the console ('Exception occurred during processing of request from
#   ...'). WebInterfaceHandler has swallowed that since the launcher days; the http->https
#   redirector (plain BaseHTTPRequestHandler) never did - and a launcher whose LoginUrl is
#   http://... goes through it on every start. Now: _QuietErrorsMixin.handle_error on BOTH
#   servers - a dropped / timed-out / TLS-torn connection is silent, anything else becomes ONE
#   [WEB] ERROR line in the server log (exception + the last frames) instead of console-only
#   text; and the redirector's connections get a 30 s idle timeout, so a socket that never
#   sends a request no longer parks a thread forever.
# 2026-09-30: /auth - login API for the game website / forum.
#   POST /auth (JSON account_name + password) -> authorization token + the account's pilots;
#   GET /auth (Authorization: Bearer) re-checks a token; OPTIONS /auth answers the CORS
#   preflight. Callers are limited to auth_domains.txt (Origin host for browsers, resolved
#   address for a backend), optional shared key in auth_api_key.txt, HTTPS only, failed-login
#   limiter, [WEBAUTH] log lines. Full contract in the block above WebInterfaceHandler.
# 2026-09-29: SECURITY + WEBPERF flood.
#   * LOG_READ_TOKEN was hardcoded here and the GitHub repo is public -> anyone could read all
#     logs. Token now loaded from log_token.txt (gitignored) / FA_LOG_TOKEN_FILE; no file =
#     token access off. Old token burned. Compared with hmac.compare_digest.
#   * [WEBACCESS] log line for every log-endpoint reader: user, via session|token|BAD-TOKEN,
#     client IP, user agent; rate-limited to 1 line per (ip, via, user) per 10 min.
#   * [WEBPERF] threshold applies to BUILD time; lines show '(build Xms + send Yms)'. The
#     Live Console's 2s logs.json poll (70 KB, ~310 ms of transfer to a far browser) logged
#     itself every poll and kept the ring INFO-heavy -> self-sustaining flood.
# 2026-08-15: v418f5 - admin promote/demote from the Users tab.
#   Each account row gains a Promote (btn-green) / Demote (btn-yellow) toggle POSTing to
#   /admin/set_admin (admin-only, same guard as every other handler). Two rows never show
#   the toggle: your OWN account (an admin demoting themselves mid-session is a lock-out
#   footgun) and the built-in 'admin' account (init_db re-asserts its is_admin=1 on every
#   start, so a demote would silently revert - refusing is honest). Both are also enforced
#   server-side in the handler, not just hidden in the HTML.
# 2026-08-03: v410f5 - pilot editor edits the per-mode ladder boards.
#   /admin/edit_pilot gains a 'Ladder Boards - FFA / TC / Events' fieldset with all twelve
#   per-mode columns (fighter/bomber score + kills + deaths per board), for seeding or
#   correcting boards manually - e.g. copying a career total into the board it was really
#   earned on. Guarded like every other field: only rendered/saved when the column exists,
#   so an un-migrated DB is unaffected. Rank still derives from career scores only.
# 2026-08-03: v408f5 - ladder restructured: FFA | TC | Events are the MAIN tabs.
#   Fighter and Bomber scores are no longer their own tabs - they are COLUMNS inside every
#   board, exactly like the career split (score_<mode> = fighter-flown, new bscore_<mode> =
#   bomber-flown, fed by db_apply_score_delta(mode=, bomber=)). Four tabs now: Career (the
#   client-rendered career: Fighter/Bomber/Total + career kills/deaths) and FFA / TC /
#   Events, each a full 9-column scoreboard (#, Pilot, Rank, Fighter Score, Bomber Score,
#   Total, Kills, Deaths, K/D) sorted by that board's Total; every column header sorts.
# 2026-08-03: v407f5 - every ladder board is a COMPLETE scoreboard.
#   The FFA/TC/Events tabs showed career kills/deaths on every board; now each mode board
#   reads its OWN kills_<mode>/deaths_<mode> columns (fed by db_credit_kill(mode=)) and
#   computes its own K/D, so a pilot's FFA record is fully independent of their TC record.
#   The three career boards (Combined/Fighter/Bomber) share the career kill/death columns -
#   the DB has no per-airframe kill split, and inventing one would lie.
# 2026-08-03: v406f5 - per-mode ladder boards: FFA | TC | Events tabs.
#   The ladder gains three more tabs reading the new pilots.score_ffa/score_tc/score_events
#   tally columns the game server now feeds per arena mode (db_apply_score_delta(mode=)).
#   'Events' became a first-class scoring mode server-side, so the arena editor's Scoring
#   dropdown gains 'Force Events board' and the POST accepts it. Columns are guarded, so a
#   pre-migration DB renders zeros. Rank stays the combined-career rank on every board.
# 2026-08-03: v405f5 - ladder tabs: Combined | Fighter Score | Bomber Score.
#   The ladder only read the `score` column (Fighter Score, msg-25 f9) while FA keeps TWO
#   boards - `bomber_score` (f10) fed by what you were FLYING when you earned the points
#   (v242). Now three tabs, each its own sorted table: Combined (fighter+bomber - the total
#   that RANK is computed from, so it is the canonical board), Fighter, Bomber. Rank column
#   shows the same combined-ladder rank on every tab (it IS the pilot's rank; a per-column
#   'rank' would be an invention). One search box filters all three; chosen tab persists
#   (localStorage); sortTable generalized to sortLadder(tableId, col). Pilot names are now
#   HTML-escaped in ladder rows (they weren't - v317 allows @/#/! names, so they must be).
#   Tab chrome lives in LADDER_TABS_ASSETS, a PLAIN string for the same brace-escaping
#   reason as ADMIN_TABS_ASSETS.
# 2026-08-03: v404f5 - scoring reference page + per-arena scoring control + ladder ranks.
#   * /scoring - renders the game server's live scoring tables (injected via scoring_ref_fn so
#     the page can never drift from the code): the 13-rank 2004 ladder with score bands and
#     loss percentages, the authoritative per-plane FFA/TC values (filterable), the AI-object
#     values, and the flat event bonuses. Linked from the dashboard nav and the ladder.
#   * Arena settings editor gained a Scoring dropdown (settings_json 'scoring_mode'):
#     Default (decided by the Title/category - the effective result is shown inline), or force
#     FFA values / TC values / no global scoring for this one arena. The game server reads the
#     override FIRST, so it wins over the category. Default stores no key.
#   * /ladder shows each pilot's military rank (computed from score against the injected
#     ladder) in its own sortable column; the position column is now '#'.
# 2026-07-24: v322 - the health watchdog is now SILENT while healthy.
#   The web server has been stable, so the observability scaffolding from the 07-23 work is
#   just noise. Removed: the startup ping line, the per-check DEBUG heartbeat, the INFO pulse
#   every 10 checks, and the "recovered" line. The check itself is UNCHANGED - still every 30s
#   with a 10s timeout, still two consecutive bad checks before a restart.
#   Nothing diagnostic was lost. The reason for each bad check is buffered and emitted as part
#   of the restart line, so a restart still says exactly what failed and when:
#     restarting web server - 2 failed checks: [10:14:03 no response within 10s;
#                                               10:14:33 slow 12.4s > 10s]
#   WEB_HEALTH_VERBOSE = True restores the old per-check chatter for debugging.
#   ALSO added a guard that the new silence made necessary: if the health ping can never
#   succeed for an ENVIRONMENTAL reason (proxy env var, 127.0.0.1 blocked, port taken by
#   another process), the watchdog would bounce a perfectly healthy web server every 60s
#   forever - and with healthy checks now silent, restart lines would be the only clue. After
#   3 restarts with no successful check in between it says so once, plainly, and backs off to
#   one check every 300s; any successful check resets it and logs that it has resumed.
# 2026-07-24: v321 - admin Logs tab: browse, tail and download the server's log files.
#   Third top-level tab on /admin. The list is loaded lazily from /admin/logfiles.json (there
#   are already 170+ run_*.log files, so rendering them into every /admin response would bloat
#   the page); each row offers "View tail" (last 128 KB in the browser, so a multi-MB log can
#   be peeked at without downloading) and "Download".
#   SECURITY - this is the only place the panel serves files off disk, so the path handling is
#   deliberately paranoid. The client supplies a BARE FILENAME only; the directory always comes
#   from the server (SRV['log_dir'], injected from the game server's LOG_DIR). Four independent
#   checks in _safe_log_path(), any one of which suffices alone:
#     1. basename(name) == name   -> no separators, no '..'
#     2. reject ':' and NUL       -> no Windows drive-relative paths, no NTFS ADS, no NUL trunc
#     3. extension allowlist      -> .log / .log.<n> / .txt / .err only
#     4. realpath containment     -> resolves symlinks/junctions, proves it's inside logs/
#   Verified against 27 attack strings (../, ..\, URL-encoded, absolute, C:.., ADS, NUL,
#   sub-dir, and a symlink deliberately pointing outside the dir) under BOTH posix and Windows
#   path semantics - all blocked; all 5 legitimate log shapes resolve.
#   The name charset also makes Content-Disposition header injection impossible (no quote, CR,
#   LF, space or ';' can appear in a name that passes).
#   Downloads STREAM in 64 KB chunks and emit exactly the Content-Length advertised, so the
#   live server.log growing (or rotating) mid-read cannot desync the body from the header.
#   The listing is filtered through _safe_log_path() too, so it can never show an entry that
#   would then 404. flightrec/ is not traversed FROM HERE; since v418f5 it is served as its
#   OWN flat root (second card on the Logs tab: _stall_dir/_safe_stall_path/_list_stall_files
#   + /admin/stallfiles.json + src=stall on view/download) with the identical four checks, so
#   the invariant is unchanged: every served root is one flat directory, keeping the
#   traversal surface at exactly zero.
# 2026-07-24: v318 - admin page split into tabs with per-panel filtering.
#   The page had grown into three long stacked cards on one scroll. Now:
#     User Management  ->  Users | Pilot Stats     (sub-tabs)
#     Arenas
#   Each of the three panels has its own filter box that hides non-matching table rows and
#   shows an "N of M" count. Tabbing is client-side only - no new routes, no extra requests,
#   and the server-side HTML for each table is unchanged, so every existing form still posts
#   to the same endpoint.
#   The chosen tab is persisted (localStorage, guarded by try/catch) because every admin
#   action POSTs and then 302s back to /admin; without it, renaming a pilot or saving an
#   arena would bounce you back to the Users tab each time.
#   ADMIN_TABS_ASSETS holds the CSS+JS as a PLAIN string, not an f-string: the admin body IS
#   an f-string, and CSS/JS braces inside one need doubling. Keeping them separate means the
#   braces pass through untouched (an f-string does not re-scan substituted values).
# 2026-07-24: v317 - admin console command box, account/pilot rename, manual pilot create.
#   * Live Console page gained a command input. It POSTs to /admin/console_cmd, which hands the
#     line to the game server's queue_console_command() - the SAME queue the server terminal
#     feeds - so every existing console command works identically from the browser. Command
#     output already goes through log('CONSOLE', ...), which this page streams, so nothing had
#     to be captured or plumbed back; the submitted line is echoed as "[web:<admin>] > <cmd>".
#     Up/Down arrows walk the in-page command history. Admin-only.
#   * /admin/rename_account and /admin/rename_pilot rename across EVERY table holding the name
#     (accounts, pilots, room_players, rooms.account_name, rooms.creator_pilot) in one
#     transaction - the DB has no foreign keys, so a partial rename silently orphans a pilot's
#     stats and their arenas. Duplicate checks are case-insensitive.
#     Account rename warns, in the UI, that the .vr1 ticket must be re-downloaded: the pid is
#     kept (so pilots/stats/arenas follow) but the account NAME lives inside the ticket and the
#     game server identifies a connection by that name first, so a stale ticket would re-create
#     the old account on the next connect.
#   * /admin/create_pilot makes a pilot by hand. _valid_name() accepts any printable ASCII
#     (0x20-0x7e) up to 31 chars, so staff names like @HQ / @FA / @INSTRUCTOR / @HELP and the
#     characters @ * # ! and space are all allowed - the game server never restricted pilot
#     names, that limit is the client's own name-entry box. Rejected: control bytes (they
#     terminate the NUL-terminated wire field and corrupt the client's text parse), non-ASCII,
#     empty/whitespace-only, over-length, and duplicates.
#     NOTE: because names may now contain ' " < > &, every place a name is rendered is escaped
#     and no name is interpolated into a JS confirm() string.
# 2026-07-23: STABILITY - made the web server multithreaded and added a health watchdog.
#   Was plain single-threaded HTTPServer (serial: one request at a time). One stalled request -
#   a half-open FA-launcher browser socket, a SQLite lock, or the /admin/logs.json 2s auto-poll
#   from a console left open - queued ALL others forever, so after a few hours it wedged and
#   "stopped responding". Fixes:
#     * ThreadingHTTPServer (_ThreadedWebServer, daemon_threads) so one stuck request can't block
#       the rest; per-request socket timeout + larger accept backlog.
#     * _connect() opens SQLite with a 5s busy_timeout so concurrent writers wait instead of
#       erroring 'database is locked' (used by new code; the existing per-request connects still
#       work and can be migrated to it later).
#     * Health watchdog thread: every 30s it GETs http://127.0.0.1:80/login (needs no DB/auth);
#       if it doesn't answer within 10s twice in a row, _restart_httpd() tears down and rebuilds
#       just the web server on the same port (shutdown -> server_close -> rebind, 5 retries).
#       This is the requested "wget localhost:80, if >10s restart the web portion" keep-alive.
#   serving now runs on its own thread; start_web_server still blocks (unchanged contract).
# =============================================================================
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
import os
import ssl
import sys
import traceback
import subprocess
import sqlite3
import hashlib
import hmac
import secrets
import json
import re
import threading
import time
import socket
import urllib.request
from http import cookies
from html import escape as hesc

# 2026-08-23: HTTPS variant. TLS files live next to this script so the same file runs on
# Windows and on the GCP VM. If cert+key are present we serve HTTPS on 443; if they are
# absent (e.g. a test box without keys) we fall back to plain HTTP on 80, exactly like
# the original web_server.py.
_WEB_DIR      = os.path.dirname(os.path.abspath(__file__))
WEB_CERT_FILE = os.path.join(_WEB_DIR, 'fa-re-srv_ddns_net.pem')  # fullchain: leaf + 2 intermediates
WEB_KEY_FILE  = os.path.join(_WEB_DIR, 'privateKey.key')          # private key (chmod 600 on the VM)
WEB_TLS       = os.path.exists(WEB_CERT_FILE) and os.path.exists(WEB_KEY_FILE)
WEB_PORT      = 443 if WEB_TLS else 80
DEFAULT_CLIENT_PATH = r"C:\games\FA\FA.exe"
WEB_SESSIONS = {}

# Bridge to hold references injected from the main game server
# example event scripts shown under the Events tab (v958f5c)
# ---- v958f5e: event-script library on the server (<server dir>/event_scripts/<name>.json) ----
def _evs_lib_dir():
    d = os.path.join(os.path.dirname(os.path.abspath(SRV.get('server_py') or __file__)), 'event_scripts')
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d

def _evs_lib_safe(name):
    """File-safe script name: letters, digits, space, _ - . ( ); 1..60 chars; '' if nothing is left."""
    n = re.sub(r'[^A-Za-z0-9 _\-.()]+', '', str(name or '')).strip()
    if n.lower().endswith('.json'):
        n = n[:-5]
    return n.strip().strip('.')[:60]

def _evs_lib_list():
    out = []
    try:
        for fn in sorted(os.listdir(_evs_lib_dir())):
            if not fn.lower().endswith('.json'):
                continue
            p = os.path.join(_evs_lib_dir(), fn)
            try:
                st = os.stat(p)
                title = ''
                try:
                    with open(p, encoding='utf-8') as f:
                        j = json.load(f)
                    title = f'{j.get("name", "")} ({j.get("mode", "team")}, {j.get("victory", "points")})'
                except Exception:
                    title = '(not valid JSON)'
                out.append({'name': fn[:-5], 'size': st.st_size, 'mtime': int(st.st_mtime), 'title': title})
            except OSError:
                continue
    except Exception:
        pass
    return out

def _evs_lib_json(handler, code, obj):
    body = json.dumps(obj).encode('utf-8')
    handler.send_response(code)
    handler.send_header('Content-Type', 'application/json')
    handler.send_header('Cache-Control', 'no-store')
    handler.end_headers()
    handler.wfile.write(body)

EVS_EX_BOB = json.dumps({
    'name': 'Battle of Britain', 'victory': 'points', 'report_min': 30, 'announce': True,
    'points': {'kill_fighter': 1, 'kill_bomber': 2},
    'teams': {
        'GB': {'objective': 'Stop the raids - every bomber shot down counts double',
               'points': {'kill_fighter': 1, 'kill_bomber': 4}},
        'GE': {'objective': 'Bomb the radar chain and the sector airfields',
               'points': {'kill_fighter': 1, 'scene_damage': 0.5, 'damage_specific': {'46': 2, '47': 2}}}},
}, indent=2)
EVS_EX_PPS = json.dumps({
    'name': 'Pin Point Parachuting', 'mode': 'personal', 'victory': 'points', 'report_min': 15, 'announce': True,
    'objectives': [{'type': 'chute_on_target', 'target': 'PPS@HQ', 'radius_m': 60, 'points': 10}],
}, indent=2)
EVS_EX_TC = json.dumps({
    'name': 'Capture the front', 'victory': 'points', 'report_min': 30, 'announce': True,
    'points': {'kill_fighter': 1, 'kill_bomber': 2, 'scene_capture': 5, 'capture_specific': {'46': 50},
               'hold_specific': {'46': 1}, 'tank': 2, 'train': 3, 'bridge': 5, 'troops_drop': 1,
               'supply_delivered': 2, 'supply_airdrop': 1},
}, indent=2)
EVS_EX_FOX = json.dumps({
    'name': 'Fox hunt', 'mode': 'personal', 'victory': 'points', 'report_min': 15, 'announce': True,
    'points': {'kill_fighter': 0.5, 'kill_bomber': 1},
    'objectives': [{'type': 'kill_target', 'target': 'FOX@FA', 'points': 1}],
}, indent=2)

EVS_BUILDER_HTML = '<div id="evsb" style="border:1px solid #c9d6e2; border-radius:6px; padding:10px; margin:8px 0; background:#fafcfe; max-width:760px;">\n<div style="font-weight:bold; margin-bottom:6px;">Script builder <span style="font-weight:normal; color:#888; font-size:0.85em;">- fills the JSON box below as you edit; "Load from JSON" reads the box back into the form</span></div>\n<div style="display:flex; flex-wrap:wrap; gap:12px; align-items:flex-end;">\n <label style="font-size:0.85em;">Event name<br><input type="text" id="eb_name" style="width:200px; padding:5px;"></label>\n <label style="font-size:0.85em;">Scoring<br><select id="eb_mode" style="padding:5px;"><option value="team">team event - teams score</option><option value="personal">personal event - every pilot for themselves</option></select></label>\n <label style="font-size:0.85em;">Winner has<br><select id="eb_victory" style="padding:5px;"><option value="points">most points</option><option value="kills">most air kills</option><option value="none">no winner (scores only)</option></select></label>\n <label style="font-size:0.85em;">Progress update every<br><input type="number" id="eb_report" min="0" max="240" style="width:70px; padding:5px;"> min (0 = none)</label>\n <label style="font-size:0.85em;"><input type="checkbox" id="eb_announce" checked> announce every score</label>\n</div>\n<div style="margin-top:10px; font-size:0.85em;"><b>Points per action</b> - the <i>All teams</i> column is the shared table; a team column overrides it for that team (blank = inherit). In a personal event the points go to the pilot who did it (the <i>All teams</i> column is all you need). Kills: a bomber is any bomber / attacker / transport.</div>\n<div style="overflow:auto;"><table id="eb_tbl" style="border-collapse:collapse; font-size:0.85em; margin-top:4px;">\n<tr><th style="text-align:left; padding:3px 6px;">Action</th><th style="padding:3px 6px;">All teams</th>\n<th style="padding:3px 6px;">US</th><th style="padding:3px 6px;">GB</th><th style="padding:3px 6px;">SU</th><th style="padding:3px 6px;">GE</th><th style="padding:3px 6px;">JP</th></tr>\n</table></div>\n<div style="margin-top:8px; font-size:0.85em;"><b>Team objectives</b> (shown to each team when scoring starts; a team with an objective or any points of its own takes part)</div>\n<div id="eb_objs" style="display:flex; flex-wrap:wrap; gap:8px; margin-top:4px;"></div>\n<div style="margin-top:10px; font-size:0.85em;"><b>Specific scenes</b> - scene number from <code>tc status</code> / the map; points for capturing it, per minute holding it, per 1 % damage on it, per tonne of supplies delivered to it</div>\n<table id="eb_sc" style="border-collapse:collapse; font-size:0.85em; margin-top:4px;">\n<tr><th style="padding:3px 6px;">Scene #</th><th style="padding:3px 6px;">Capture</th><th style="padding:3px 6px;">Hold /min</th><th style="padding:3px 6px;">Damage /%</th><th style="padding:3px 6px;">Supply /t</th><th></th></tr>\n</table>\n<a href="#" onclick="ebAddScene();return false;" style="font-size:0.85em;">+ add a scene</a>\n<div style="margin-top:10px; font-size:0.85em;"><b>Pin Point Parachuting</b> - bail out and land the canopy on the target pilot\'s parked plane</div>\n<div style="display:flex; flex-wrap:wrap; gap:12px; align-items:flex-end; margin-top:4px;">\n <label style="font-size:0.85em;">Target pilot<br><input type="text" id="eb_pps_target" placeholder="PPS@HQ" style="width:140px; padding:5px;"></label>\n <label style="font-size:0.85em;">Within<br><input type="number" id="eb_pps_radius" min="5" max="2000" placeholder="60" style="width:70px; padding:5px;"> m</label>\n <label style="font-size:0.85em;">Points<br><input type="number" id="eb_pps_points" min="0" step="0.5" placeholder="10" style="width:70px; padding:5px;"></label>\n <label style="font-size:0.85em;">Teams (optional, e.g. GB,GE)<br><input type="text" id="eb_pps_teams" style="width:120px; padding:5px;"></label>\n</div>\n<div style="margin-top:10px; font-size:0.85em;"><b>Fox hunt</b> - whoever shoots down the named pilot scores for their team (any camp), with an arena-wide announcement</div>\n<div style="display:flex; flex-wrap:wrap; gap:12px; align-items:flex-end; margin-top:4px;">\n <label style="font-size:0.85em;">Fox pilot<br><input type="text" id="eb_fox_target" placeholder="FOX@FA" style="width:140px; padding:5px;"></label>\n <label style="font-size:0.85em;">Points per fox kill<br><input type="number" id="eb_fox_points" min="0" step="0.5" placeholder="1" style="width:70px; padding:5px;"></label>\n <label style="font-size:0.85em;">Teams (optional)<br><input type="text" id="eb_fox_teams" style="width:120px; padding:5px;"></label>\n</div>\n<details style="margin-top:10px; font-size:0.85em;"><summary style="cursor:pointer; color:#2c5f8a;"><b>Message templates</b> - the arena broadcasts, editable (blank = default text, a single <code>-</code> silences that message)</summary>\n<div style="color:#666; margin:4px 0;">Placeholders in braces are filled in at run time; <code>{delta}</code> already carries its sign (+1). Lines longer than 74 characters are word-wrapped onto further yellow lines.</div>\n<table id="eb_msgs" style="border-collapse:collapse; width:100%;"></table>\n</details>\n<div style="margin-top:10px;">\n <a href="#" onclick="ebBuild();return false;" class="btn-green" style="padding:6px 14px; font-size:0.85em; text-decoration:none; color:#fff;">Build JSON from the form</a>\n &nbsp; <a href="#" onclick="ebLoad();return false;" style="font-size:0.85em;">&uarr; Form from JSON box</a>\n &nbsp; <a href="#" onclick="ebClear();return false;" style="font-size:0.85em; color:#a00;">Clear</a>\n <span id="eb_msg" style="font-size:0.85em; color:#888; margin-left:10px;"></span>\n</div>\n<div style="margin-top:12px; padding-top:8px; border-top:1px dashed #c9d6e2; font-size:0.85em;">\n<b>Files</b> &nbsp;\n<a href="#" onclick="ebExport();return false;">Export to PC (.json)</a>\n&nbsp;|&nbsp; Load from PC: <input type="file" id="eb_file" accept=".json,application/json" style="font-size:0.85em;" onchange="ebImport(this)">\n</div>\n<div style="margin-top:8px; font-size:0.85em;">\n<b>Server library</b> <span style="color:#888;">(event_scripts/ next to server.py - shared by every arena)</span><br>\n<select id="eb_lib" style="padding:4px; min-width:260px; margin-top:4px;"><option value="">(loading...)</option></select>\n<a href="#" onclick="ebLibLoad();return false;" style="margin-left:6px;">Load</a>\n&nbsp;<a href="#" onclick="ebLibDownload();return false;">Download</a>\n&nbsp;<a href="#" onclick="ebLibDelete();return false;" style="color:#a00;">Delete</a>\n&nbsp;&nbsp; <input type="text" id="eb_lib_name" placeholder="name to save as" style="padding:4px; width:180px;">\n<a href="#" onclick="ebLibSave();return false;" class="btn-green" style="padding:4px 10px; text-decoration:none; color:#fff;">Save to server</a>\n<span id="eb_lib_msg" style="color:#888; margin-left:8px;"></span>\n</div>\n</div>\n<script>\nvar EB_MSGS=[[\'start\',\'EVENT "{name}" is ON - scoring started.\',\'name\'],[\'personal\',\'PERSONAL EVENT - every pilot scores for themselves.\',\'name\'],\n [\'objective\',\'{team} objective: {objective}\',\'team objective\'],[\'fox_start\',\'FOX HUNT: shoot down {fox} for {points} pts!\',\'fox points\'],\n [\'score_team\',\'{team} {delta}: {pilot} {what}\',\'team delta pilot what total\'],[\'score_personal\',\'{pilot} {delta} (total {total}): {what}\',\'pilot delta total what team\'],\n [\'fox_team\',\'FOX HUNT: {pilot} bagged {fox}! {team} {delta} (fox down x{count})\',\'pilot fox team delta total count\'],\n [\'fox_personal\',\'FOX HUNT: {pilot} bagged {fox}! {delta} (total {total}, fox down x{count})\',\'pilot fox team delta total count\'],\n [\'pps_hit\',\'landed {dist} m from {target}\',\'dist target radius pilot\'],[\'pps_miss\',\'Missed: {dist} m from {target} (target {radius} m).\',\'dist target radius pilot\'],\n [\'update\',\'EVENT UPDATE ({mins} min) - {name}: {scores}\',\'mins name scores\'],[\'final\',\'FINAL - {name}: {scores}\',\'mins name scores\'],\n [\'top\',\'Top: {list}\',\'list\'],[\'then\',\'Then: {list}\',\'list\'],[\'win\',\'{winner} WINS "{name}"!\',\'winner name\'],[\'win_banner\',\'{winner} WINS\',\'winner name\'],\n [\'draw\',\'"{name}" ends in a draw.\',\'name\'],[\'draw_banner\',\'DRAW\',\'name\'],\n [\'flags\',\'KILL THE FLAG - flags: {flags}\',\'flags name\'],[\'flag_you\',\'You are the {team} FLAG. Stay alive - the other side scores on you.\',\'team pilot\'],\n [\'flag_ff\',\'FLAG KILLS FLAG! {pilot} shot down {victim}: {team} {delta}\',\'pilot victim team vteam delta total\'],\n [\'flag_fp\',\'{team} {delta}: flag {pilot} shot down {victim}\',\'pilot victim team vteam delta total\'],\n [\'flag_pf\',\'{team} {delta}: {pilot} shot down the {vteam} flag {victim}\',\'pilot victim team vteam delta total\'],\n [\'round_start\',\'ROUND {round} of {rounds} is ON.\',\'round rounds\'],[\'round_end\',\'ROUND {round} OVER - {name}: {scores}\',\'round rounds scores name\'],\n [\'round_switch\',\'Switch sides for round {next}: {switch}.\',\'next switch round rounds\']];\nfunction ebInitMsgs(){\n  var t=document.getElementById(\'eb_msgs\'); if(!t) return;\n  EB_MSGS.forEach(function(m){ var tr=document.createElement(\'tr\');\n    tr.innerHTML=\'<td style="padding:2px 6px; white-space:nowrap; vertical-align:top;"><code>\'+m[0]+\'</code><br><span style="color:#999; font-size:0.9em;">{\'+m[2].split(\' \').join(\'} {\')+\'}</span></td>\'\n      +\'<td style="padding:2px 4px; width:100%;"><input type="text" class="eb_msg" data-key="\'+m[0]+\'" placeholder="\'+m[1].replace(/"/g,\'&quot;\')+\'" style="width:100%; padding:3px; font-family:monospace; font-size:0.95em;"></td>\';\n    t.appendChild(tr); });\n}\nfunction ebMsgsBuild(sc){ var out={}; document.querySelectorAll(\'input.eb_msg\').forEach(function(e){ var v=e.value; if(v.trim()!==\'\') out[e.getAttribute(\'data-key\')]=v; });\n  if(Object.keys(out).length) sc.messages=out; }\nfunction ebMsgsLoad(sc){ var m=sc.messages||{}; document.querySelectorAll(\'input.eb_msg\').forEach(function(e){ var v=m[e.getAttribute(\'data-key\')]; e.value=(v==null)?\'\':v; }); }\nfunction ebExport(){ var txt=ebBox().value.trim(); if(!txt){ ebBuild(true); txt=ebBox().value.trim(); } if(!txt){ document.getElementById(\'eb_msg\').textContent=\'nothing to export\'; return; }\n  var nm=\'event\'; try{ nm=(JSON.parse(txt).name||\'event\'); }catch(e){} nm=nm.replace(/[^A-Za-z0-9 _\\-.()]+/g,\'\').trim()||\'event\';\n  var a=document.createElement(\'a\'); a.href=URL.createObjectURL(new Blob([txt],{type:\'application/json\'})); a.download=nm+\'.json\'; document.body.appendChild(a); a.click();\n  setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); },500); }\nfunction ebImport(inp){ var f=inp.files&&inp.files[0]; if(!f) return; var r=new FileReader();\n  r.onload=function(){ try{ var j=JSON.parse(r.result); if(typeof j!==\'object\'||Array.isArray(j)) throw new Error(\'not a script object\'); ebBox().value=JSON.stringify(j,null,2); ebLoad(true);\n      document.getElementById(\'eb_msg\').textContent=\'loaded "\'+f.name+\'" from your PC - press Save to store it on this arena.\'; }\n    catch(e){ document.getElementById(\'eb_msg\').textContent=\'could not load \'+f.name+\': \'+e.message; } inp.value=\'\'; };\n  r.readAsText(f); }\nfunction ebLibFill(list){ var sel=document.getElementById(\'eb_lib\'); if(!sel) return; var cur=sel.value; sel.innerHTML=\'\';\n  var o0=document.createElement(\'option\'); o0.value=\'\'; o0.textContent=list.length?\'- pick a saved script -\':\'(library is empty)\'; sel.appendChild(o0);\n  list.forEach(function(s){ var o=document.createElement(\'option\'); o.value=s.name; o.textContent=s.name+\'  -  \'+s.title; sel.appendChild(o); }); sel.value=cur; }\nfunction ebLibRefresh(){ fetch(\'/admin/evs_library.json\',{credentials:\'same-origin\'}).then(function(r){return r.json();}).then(function(j){ ebLibFill(j.scripts||[]); })\n  .catch(function(e){ var m=document.getElementById(\'eb_lib_msg\'); if(m) m.textContent=\'library unavailable: \'+e; }); }\nfunction ebLibPost(data){ var body=Object.keys(data).map(function(k){return encodeURIComponent(k)+\'=\'+encodeURIComponent(data[k]);}).join(\'&\');\n  return fetch(\'/admin/evs_library\',{method:\'POST\',credentials:\'same-origin\',headers:{\'Content-Type\':\'application/x-www-form-urlencoded\'},body:body}).then(function(r){return r.json();}); }\nfunction ebLibLoad(){ var n=document.getElementById(\'eb_lib\').value; var m=document.getElementById(\'eb_lib_msg\'); if(!n){ m.textContent=\'pick a script first\'; return; }\n  fetch(\'/admin/evs_library_get?name=\'+encodeURIComponent(n),{credentials:\'same-origin\'}).then(function(r){return r.json();}).then(function(j){\n    if(!j.ok){ m.textContent=j.error||\'failed\'; return; } ebBox().value=j.script; ebLoad(true); document.getElementById(\'eb_lib_name\').value=n;\n    m.textContent=\'loaded "\'+n+\'" - press Save to store it on this arena.\'; }).catch(function(e){ m.textContent=\'failed: \'+e; }); }\nfunction ebLibDownload(){ var n=document.getElementById(\'eb_lib\').value; if(!n){ document.getElementById(\'eb_lib_msg\').textContent=\'pick a script first\'; return; }\n  window.location=\'/admin/evs_library_get?download=1&name=\'+encodeURIComponent(n); }\nfunction ebLibSave(){ var m=document.getElementById(\'eb_lib_msg\'); var n=document.getElementById(\'eb_lib_name\').value.trim(); var txt=ebBox().value.trim();\n  if(!txt){ ebBuild(true); txt=ebBox().value.trim(); } if(!n){ try{ n=JSON.parse(txt).name||\'\'; }catch(e){} } if(!n){ m.textContent=\'give it a name\'; return; } if(!txt){ m.textContent=\'nothing to save\'; return; }\n  ebLibPost({action:\'save\',name:n,script:txt}).then(function(j){ if(j.ok){ ebLibFill(j.scripts||[]); document.getElementById(\'eb_lib\').value=j.name; m.textContent=\'saved "\'+j.name+\'" on the server.\'; } else m.textContent=j.error||\'failed\'; })\n  .catch(function(e){ m.textContent=\'failed: \'+e; }); }\nfunction ebLibDelete(){ var n=document.getElementById(\'eb_lib\').value; var m=document.getElementById(\'eb_lib_msg\'); if(!n){ m.textContent=\'pick a script first\'; return; }\n  if(!window.confirm(\'Delete "\'+n+\'" from the server library?\')) return;\n  ebLibPost({action:\'delete\',name:n}).then(function(j){ if(j.ok){ ebLibFill(j.scripts||[]); m.textContent=\'deleted "\'+n+\'".\'; } else m.textContent=j.error||\'failed\'; }); }\n\nvar EB_KEYS=[[\'kill_fighter\',\'Shoot down a fighter\'],[\'kill_bomber\',\'Shoot down a bomber\'],[\'kill_any\',\'Any air kill (if the two above are blank)\'],\n [\'scene_trigger\',\'Trigger a scene\'],[\'scene_capture\',\'Capture a scene\'],[\'scene_damage\',\'Damage a scene (per 1 %)\'],\n [\'bridge\',\'Destroy a bridge\'],[\'tank\',\'Destroy a tank\'],[\'train\',\'Destroy a train\'],[\'ship\',\'Sink a ship (any: carrier, battleship, cruiser, cargo, U-boat)\'],[\'troops_drop\',\'Land a troop chute\'],\n [\'supply_delivered\',\'Deliver supplies by landing (per tonne)\'],[\'supply_airdrop\',\'Air-drop supplies (per tonne)\'],[\'building_repaired\',\'Building rebuilt by a delivery\']];\nvar EB_TEAMS=[\'US\',\'GB\',\'SU\',\'GE\',\'JP\'];\nfunction ebBox(){return document.querySelector(\'textarea[name=s_ev_script]\');}\nfunction ebInit(){\n  var t=document.getElementById(\'eb_tbl\');\n  EB_KEYS.forEach(function(k){\n    var tr=document.createElement(\'tr\'); var h=\'<td style="padding:2px 6px; white-space:nowrap;">\'+k[1]+\'</td>\';\n    h+=\'<td style="padding:2px 4px;"><input type="number" step="0.5" class="eb_pt" data-key="\'+k[0]+\'" data-team="" style="width:64px; padding:3px;"></td>\';\n    EB_TEAMS.forEach(function(tm){h+=\'<td style="padding:2px 4px;"><input type="number" step="0.5" class="eb_pt" data-key="\'+k[0]+\'" data-team="\'+tm+\'" style="width:64px; padding:3px;"></td>\';});\n    tr.innerHTML=h; t.appendChild(tr);\n  });\n  var o=document.getElementById(\'eb_objs\');\n  EB_TEAMS.forEach(function(tm){\n    var d=document.createElement(\'label\'); d.style.fontSize=\'0.85em\';\n    d.innerHTML=tm+\'<br><input type="text" class="eb_obj" data-team="\'+tm+\'" placeholder="objective for \'+tm+\'" style="width:220px; padding:4px;">\';\n    o.appendChild(d);\n  });\n  ebInitMsgs();\n  document.getElementById(\'evsb\').addEventListener(\'input\', function(ev){ if(ev.target && (ev.target.id===\'eb_lib_name\'||ev.target.id===\'eb_file\')) return; ebBuild(true);});\n  ebLoad(true); ebLibRefresh();\n  var bx=ebBox(); if(bx){ var tmr=null; bx.addEventListener(\'input\', function(){ ebBox()._typing=true; clearTimeout(tmr); tmr=setTimeout(function(){ ebLoad(false, true); ebBox()._typing=false; }, 400); }); }\n}\nfunction ebAddScene(v){\n  v=v||{}; var t=document.getElementById(\'eb_sc\'); var tr=document.createElement(\'tr\');\n  function inp(n,val){return \'<td style="padding:2px 4px;"><input type="number" step="0.5" class="eb_sc_\'+n+\'" value="\'+(val==null?\'\':val)+\'" style="width:70px; padding:3px;"></td>\';}\n  tr.innerHTML=\'<td style="padding:2px 4px;"><input type="number" class="eb_sc_id" value="\'+(v.id==null?\'\':v.id)+\'" style="width:64px; padding:3px;"></td>\'\n    +inp(\'cap\',v.cap)+inp(\'hold\',v.hold)+inp(\'dmg\',v.dmg)+inp(\'sup\',v.sup)\n    +\'<td><a href="#" onclick="this.parentNode.parentNode.remove();ebBuild(true);return false;" style="color:#a00;">x</a></td>\';\n  t.appendChild(tr);\n}\nfunction ebNum(el){ if(!el) return null; var s=(el.value||\'\').trim(); if(s===\'\') return null; var n=parseFloat(s); return isNaN(n)?null:n; }\nvar EB_MANAGED={name:1,mode:1,victory:1,report_min:1,announce:1,points:1,teams:1,objectives:1,messages:1};\nfunction ebBuild(quiet){\n  if(ebBox() && ebBox()._typing) return;\n  var sc={};\n  try{ var prev=JSON.parse(ebBox().value); if(prev && typeof prev===\'object\') for(var pk in prev){ if(!EB_MANAGED[pk]) sc[pk]=prev[pk]; } }catch(e){} var name=document.getElementById(\'eb_name\').value.trim(); if(name) sc.name=name;\n  sc.mode=document.getElementById(\'eb_mode\').value; sc.victory=document.getElementById(\'eb_victory\').value;\n  var rep=ebNum(document.getElementById(\'eb_report\')); sc.report_min=(rep==null?30:rep);\n  sc.announce=document.getElementById(\'eb_announce\').checked;\n  var shared={}; var teams={};\n  document.querySelectorAll(\'input.eb_pt\').forEach(function(e){\n    var v=ebNum(e); if(v==null) return; var tm=e.getAttribute(\'data-team\'); var k=e.getAttribute(\'data-key\');\n    if(!tm){shared[k]=v;} else {teams[tm]=teams[tm]||{points:{}}; teams[tm].points[k]=v;}\n  });\n  document.querySelectorAll(\'input.eb_obj\').forEach(function(e){\n    var v=e.value.trim(); if(!v) return; var tm=e.getAttribute(\'data-team\'); teams[tm]=teams[tm]||{points:{}}; teams[tm].objective=v;\n  });\n  var rows=document.querySelectorAll(\'#eb_sc tr\'); var caps={},holds={},dmgs={},sups={};\n  rows.forEach(function(tr){\n    var id=tr.querySelector(\'.eb_sc_id\'); if(!id) return; var sid=(id.value||\'\').trim(); if(!sid) return;\n    var c=ebNum(tr.querySelector(\'.eb_sc_cap\')), h=ebNum(tr.querySelector(\'.eb_sc_hold\')), d=ebNum(tr.querySelector(\'.eb_sc_dmg\')), s2=ebNum(tr.querySelector(\'.eb_sc_sup\'));\n    if(c!=null) caps[sid]=c; if(h!=null) holds[sid]=h; if(d!=null) dmgs[sid]=d; if(s2!=null) sups[sid]=s2;\n  });\n  if(Object.keys(caps).length) shared.capture_specific=caps; if(Object.keys(holds).length) shared.hold_specific=holds;\n  if(Object.keys(dmgs).length) shared.damage_specific=dmgs; if(Object.keys(sups).length) shared.supply_specific=sups;\n  if(Object.keys(shared).length) sc.points=shared;\n  for(var tm in teams){ if(!Object.keys(teams[tm].points).length) delete teams[tm].points; }\n  if(Object.keys(teams).length) sc.teams=teams;\n  var tg=document.getElementById(\'eb_pps_target\').value.trim();\n  if(tg){ var o={type:\'chute_on_target\', target:tg, radius_m:(ebNum(document.getElementById(\'eb_pps_radius\'))||60), points:(ebNum(document.getElementById(\'eb_pps_points\'))||10)};\n    var tms=document.getElementById(\'eb_pps_teams\').value.split(\',\').map(function(x){return x.trim().toUpperCase();}).filter(function(x){return x;});\n    if(tms.length) o.teams=tms; sc.objectives=[o]; }\n  var fx=document.getElementById(\'eb_fox_target\').value.trim();\n  if(fx){ var f={type:\'kill_target\', target:fx, points:(ebNum(document.getElementById(\'eb_fox_points\'))||1)};\n    var ft=document.getElementById(\'eb_fox_teams\').value.split(\',\').map(function(x){return x.trim().toUpperCase();}).filter(function(x){return x;});\n    if(ft.length) f.teams=ft; sc.objectives=(sc.objectives||[]).concat([f]); }\n  ebMsgsBuild(sc);\n  var empty=!sc.name && !sc.points && !sc.teams && !sc.objectives && !sc.messages && Object.keys(sc).every(function(k){return EB_MANAGED[k];});\n  if(!ebBox()) return; ebBox().value=empty?\'\':JSON.stringify(sc,null,2);\n  if(!quiet) document.getElementById(\'eb_msg\').textContent=\'JSON built - press Save to store it.\';\n}\nfunction ebClear(keepBox){ document.querySelectorAll(\'#evsb input[type=text], #evsb input[type=number]\').forEach(function(e){ if(e.id!==\'eb_lib_name\') e.value=\'\'; });\n  document.getElementById(\'eb_victory\').value=\'points\'; document.getElementById(\'eb_mode\').value=\'team\'; document.getElementById(\'eb_announce\').checked=true;\n  document.querySelectorAll(\'#eb_sc tr\').forEach(function(tr,i){ if(i>0) tr.remove(); }); if(!keepBox){ ebBox().value=\'\'; document.getElementById(\'eb_msg\').textContent=\'cleared - press Save to remove the script.\'; } }\nfunction ebLoad(quiet, fromBox){\n  var bx=ebBox(); if(!bx) return; var txt=bx.value.trim(); if(!txt){ if(fromBox){ ebClear(true); document.getElementById(\'eb_msg\').textContent=\'JSON box is empty - form cleared.\'; } return; }\n  var sc; try{ sc=JSON.parse(txt); }catch(e){ document.getElementById(\'eb_msg\').textContent=(fromBox?\'form not updated - JSON box is not valid JSON yet: \':\'JSON box is not valid JSON: \')+e.message; return; }\n  if(typeof sc!==\'object\'||Array.isArray(sc)){ document.getElementById(\'eb_msg\').textContent=\'the script must be a JSON object {...}\'; return; }\n  document.getElementById(\'eb_name\').value=sc.name||\'\'; document.getElementById(\'eb_mode\').value=sc.mode||\'team\'; document.getElementById(\'eb_victory\').value=sc.victory||\'points\';\n  document.getElementById(\'eb_report\').value=(sc.report_min==null?\'\':sc.report_min); document.getElementById(\'eb_announce\').checked=(sc.announce!==false);\n  document.querySelectorAll(\'input.eb_pt\').forEach(function(e){ var tm=e.getAttribute(\'data-team\'), k=e.getAttribute(\'data-key\'); var tbl=tm?((sc.teams||{})[tm]||{}).points:(sc.points);\n    var v=tbl?tbl[k]:null; e.value=(v==null||typeof v===\'object\')?\'\':v; });\n  document.querySelectorAll(\'input.eb_obj\').forEach(function(e){ var tm=e.getAttribute(\'data-team\'); e.value=((sc.teams||{})[tm]||{}).objective||\'\'; });\n  document.querySelectorAll(\'#eb_sc tr\').forEach(function(tr,i){ if(i>0) tr.remove(); });\n  var p=sc.points||{}; var ids={}; [\'capture_specific\',\'hold_specific\',\'damage_specific\',\'supply_specific\'].forEach(function(k){ for(var sid in (p[k]||{})) ids[sid]=1; });\n  Object.keys(ids).forEach(function(sid){ ebAddScene({id:sid, cap:(p.capture_specific||{})[sid], hold:(p.hold_specific||{})[sid], dmg:(p.damage_specific||{})[sid], sup:(p.supply_specific||{})[sid]}); });\n  var o=(sc.objectives||[]).filter(function(x){return x.type===\'chute_on_target\';})[0];\n  document.getElementById(\'eb_pps_target\').value=o?o.target||\'\':\'\'; document.getElementById(\'eb_pps_radius\').value=o?(o.radius_m||\'\'):\'\';\n  document.getElementById(\'eb_pps_points\').value=o?(o.points||\'\'):\'\'; document.getElementById(\'eb_pps_teams\').value=o&&o.teams?o.teams.join(\',\'):\'\';\n  ebMsgsLoad(sc);\n  var f=(sc.objectives||[]).filter(function(x){return x.type===\'kill_target\';})[0];\n  document.getElementById(\'eb_fox_target\').value=f?f.target||\'\':\'\'; document.getElementById(\'eb_fox_points\').value=f?(f.points||\'\'):\'\';\n  document.getElementById(\'eb_fox_teams\').value=f&&f.teams?f.teams.join(\',\'):\'\';\n  if(!quiet) document.getElementById(\'eb_msg\').textContent=fromBox?\'form updated from the JSON box.\':\'form loaded from the JSON box.\';\n}\ndocument.addEventListener(\'DOMContentLoaded\', ebInit);\n</script>\n'

SRV = {
    'db_path': None,
    'get_existing_ticket': None,
    'generate_ticket': None,
    'exec_console': None,
    'log_dir': None,
    'date_read': None,
    'scoring_ref': None,
    'password_read': None,
    'reality_read': None,     # v948f5: extract_reality_from_gamedef(blob) -> {rw_*}
    'radar_read': None,       # v949f5: extract_radar_from_gamedef(blob) -> {rd_*}
    'tournament_read': None,  # v952f5: extract_tournament_from_gamedef(blob) -> {tn_*}
    'physics_read': None,     # v968f10i: extract_physics_from_gamedef(blob) -> {ph_*}
    'rotation_read': None,    # v968f10k: rotation_read(room_id) -> {'lines': [...], 'teams': n, 'rotated': bool}
    'buildings_read': None,   # v968f12e: buildings_read(room_id) -> {'ok', 'rows': [...], 'tough', 'armor_match', ...}
    'log': print
}

# v968f12e [BUILDINGS DIAL]: the block of the arena editor. __T__ = the dial, __JSON__ = the game server's table
# (bridge buildings_read), __EDITED__ = the 'edited' mark. The page redraws the table with the server's own arithmetic:
#   damage needed = max(100, floor((ref + (own - ref) * dial / 100) * life_mult))
#   armour %      = floor(match + (100 - match) * dial / 100 + 0.5)      (dial 100: the arena's stored percentage)
#   armour        = floor(class armour * % / 100);  hits = ceil(needed / (power - armour)), none when that is <= 0
#                   or, on a hard target, below hard_min
_BLD_DIAL_HTML = r'''
<div style="max-width:980px;">
<label style="display:block; margin:14px 0 6px; font-size:0.9em; color:#333;">Buildings toughness__EDITED__<br>
<input type="range" min="0" max="100" step="1" name="s_bld_tough" id="bldT" value="__T__" oninput="bldSync(this.value)" style="width:420px; vertical-align:middle;">
<input type="number" min="0" max="100" step="1" id="bldN" value="__T__" oninput="bldSync(this.value)" style="width:4.5em; padding:4px; vertical-align:middle;">
<span style="color:#999; font-size:0.85em;"> 0 = like the typical TC map &nbsp;&hellip;&nbsp; 100 = this map's own table</span></label>
<button type="button" onclick="bldSync(0)" style="padding:5px 12px; margin:2px 6px 8px 0;">Match the typical TC map (0)</button>
<button type="button" onclick="bldSync(100)" style="padding:5px 12px; margin:2px 0 8px;">This map's own table (100)</button>
<p id="bldSum" style="font-size:0.9em; color:#333; max-width:860px; margin:6px 0 10px;"></p>
<div style="overflow-x:auto;"><table id="bldTab" style="border-collapse:collapse; font-size:0.85em;"></table></div>
<p id="bldNote" style="color:#888; font-size:0.8em; max-width:860px;"></p>
</div>
<script>
(function(){
var B=__JSON__;
var TD='border:1px solid #ddd; padding:4px 9px; vertical-align:top; white-space:nowrap;';
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');}
function fmt(n){return Math.round(n).toLocaleString('en-US');}
function need(life){return Math.max(100,Math.floor(life*B.life_mult));}
function pct(t){if(t>=100)return B.gdef_armor;var m=B.armor_match;return Math.max(0,Math.min(255,Math.floor(m+(100-m)*t/100+0.5)));}
function hits(p,a,n,hard){var d=p-a;if(d<=0||(hard&&d<B.hard_min))return null;return Math.ceil(n/d);}
function wtxt(a,n,hard){return B.weapons.map(function(w){var h=hits(w[1],a,n,hard);return h===null?'&ndash;':fmt(h);}).join(' / ');}
function badge(r){var c=(r>=0.8&&r<=1.25)?'#2a7':(r<0.8?'#07a':'#c60');return '<span style="color:'+c+'; font-weight:bold;">&times;'+(r>=10?r.toFixed(0):r.toFixed(1))+'</span>';}
function cell(n,a,ref,hard,strong){return '<td style="'+TD+(strong?' background:#f3faf5;':'')+'">'+(strong?'<b>'+fmt(n)+'</b>':fmt(n))+(ref?' '+badge(n/ref):'')+'<br><span style="color:#888;">armour '+fmt(a)+' &middot; '+wtxt(a,n,hard)+'</span></td>';}
function draw(t){
  var p=pct(t), po=B.gdef_armor, wn=B.weapons.map(function(w){return w[0]+'s';}).join(' / ');
  var sub='<br><span style="font-weight:normal; color:#888;">damage needed<br>armour &middot; '+esc(wn)+'</span>';
  var h='<tr>'+['Building <span style="font-weight:normal; color:#888;">&times; placed</span>','Typical TC map'+sub,'This map\'s own table'+sub,'With the dial at '+t+sub].map(function(x){return '<th style="'+TD+' text-align:left; background:#f4f4f4;">'+x+'</th>';}).join('')+'</tr>';
  B.rows.forEach(function(r){
    var nRef=need(r.ref_life), nOwn=need(r.life), nNow=need(r.ref_life+(r.life-r.ref_life)*t/100);
    var aRef=(r.ref_armor===null)?Math.floor(r.armor*B.armor_match/100):r.ref_armor, aOwn=Math.floor(r.armor*po/100), aNow=Math.floor(r.armor*p/100);
    h+='<tr><td style="'+TD+'">'+esc(r.name)+(r.how!=='name'?' *':'')+' <span style="color:#888;">&times;'+r.n+'</span></td>'+cell(nRef,aRef,0,r.hard,false)+cell(nOwn,aOwn,nRef,r.hard,false)+cell(nNow,aNow,nRef,r.hard,true)+'</tr>';
  });
  document.getElementById('bldTab').innerHTML=h;
  document.getElementById('bldSum').innerHTML=(t>=100)
    ?'Dial at <b>100</b>: the map\'s own table. Nothing is changed for this arena (the pilots\' clients get BuildingsArmor '+po+' %, as the arena was created).'
    :'Dial at <b>'+t+'</b>: the damage needed is taken <b>'+(100-t)+' %</b> of the way from this map\'s own table to the typical TC map. Armour: the pilots\' clients get <b>BuildingsArmor '+p+' %</b> of the class table (on this map '+B.armor_match+' % is what matches the typical map).';
}
window.bldSync=function(v){v=parseInt(v,10);if(isNaN(v))return;v=Math.max(0,Math.min(100,v));document.getElementById('bldT').value=v;document.getElementById('bldN').value=v;draw(v);};
document.getElementById('bldNote').innerHTML='Damage needed = class life &times; '+B.life_mult+' (the server\'s building multiplier). <b>Typical TC map</b>: for each building the median over those of the other '+B.maps+' maps that place one of that name; two classes of one name are matched big to big. * no namesake on the other maps: a factory takes the median factory, anything else is divided by this map\'s typical ratio (&divide;'+(Math.round(B.ratio*10)/10)+'). &times;N = against the typical map (green = within 0.8 to 1.25). '+esc(B.weapons.map(function(w){return w[0]+'s';}).join(' / '))+': direct hits to destroy it, at about '+B.weapons.map(function(w){return fmt(w[1]);}).join(' / ')+' before armour (from live records); &ndash; = that weapon does nothing to it. The pilot\'s client subtracts the armour from every hit and reports nothing when none is left; on hangars, factories and other hard targets the server also ignores a hit under '+fmt(B.hard_min)+'. After a save the damage needed changes within 10 seconds for everybody in the arena; the armour reaches a pilot the next time he enters the arena.';
draw(parseInt(document.getElementById('bldT').value,10));
})();
</script>
'''

# Tag -> level inference for the web console. Mirrors fa_logging._level_for so the
# page can colour lines without fa_logging changing its (plain-string) return type.
_WEB_TAG_LEVELS = {
    'ERROR': 'ERROR', 'RELDROP': 'WARNING', 'STALL-WATCH': 'WARNING',
    'RX/DROP': 'WARNING', 'REAP': 'WARNING', 'DISPATCH': 'ERROR',
    'TX': 'DEBUG', 'RX': 'DEBUG', 'RELAY': 'DEBUG', 'SIM13': 'DEBUG',
    'GAMEDEF212': 'DEBUG', 'GDFDUMP': 'DEBUG', 'POST-AUTH': 'DEBUG',
    'COMPOUND': 'DEBUG', 'RELRX': 'DEBUG',
}
def _infer_level_from_line(line):
    # line looks like: [HH:MM:SS.mmm][TAG            ] message
    try:
        tag = line.split('][', 1)[1].split(']', 1)[0].strip()
    except Exception:
        return 'INFO'
    if tag in _WEB_TAG_LEVELS:
        return _WEB_TAG_LEVELS[tag]
    return _WEB_TAG_LEVELS.get(tag.split('/', 1)[0], 'INFO')

LOG_CONSOLE_PAGE = """
                <div class="nav"><a href="/admin">&larr; Back to Admin</a> |
                    <a href="/logout" style="color:#dc3545;">Logout</a></div>
                <h1 style="display:flex; align-items:center; gap:14px; flex-wrap:wrap;">Live Server Console
                  <span id="pcount" style="font-size:0.55em; font-weight:normal; background:#1e1e1e; color:#7ec97e;
                        border-radius:14px; padding:5px 14px; font-family:monospace;">players: &hellip;</span>
                  <span id="sver" style="font-size:0.55em; font-weight:normal; background:#1e1e1e; color:#e0c060;
                        border-radius:14px; padding:5px 14px; font-family:monospace;">server: &hellip;</span>
                </h1>
                <div class="card" style="padding:12px;">
                  <label>Min level:
                    <select id="lvl" onchange="reload()" autocomplete="off">
                      <option value="INFO" selected>INFO+</option>
                      <option value="DEBUG">DEBUG (all)</option>
                      <option value="WARNING">WARNING+</option>
                      <option value="ERROR">ERROR only</option>
                    </select>
                  </label>
                  &nbsp; <label><input type="checkbox" id="auto" checked onchange="toggle()"> Auto-refresh (2s)</label>
                  &nbsp; <button style="width:auto;padding:6px 12px;margin:0;" onclick="reload()">Refresh now</button>
                  &nbsp; <label>Filter: <input type="text" id="flt" oninput="render()" style="width:200px;padding:5px;margin:0;"></label>
                </div>
                <div class="card" style="padding:12px;">
                  <form method="POST" action="/admin/console_cmd" onsubmit="return sendCmd(event);"
                        style="display:flex; gap:8px; align-items:center; margin:0;">
                    <span style="font-family:monospace; font-weight:bold; color:#2a7;">&gt;</span>
                    <input type="text" id="cmd" name="cmd" autocomplete="off" spellcheck="false"
                           placeholder="server command (try: help)"
                           style="flex:1; padding:8px; margin:0; font-family:monospace;">
                    <button type="submit" class="btn-green" style="width:auto; padding:8px 18px; margin:0;">Run</button>
                  </form>
                  <small style="color:#888;">Runs on the server exactly as if typed at its terminal.
                    Output appears in the stream above (tagged CONSOLE). Up/Down = history.</small>
                </div>
                <div class="card" style="padding:12px; border-left:4px solid #ffc107;">
                  <div style="display:flex; gap:12px; align-items:center; flex-wrap:wrap;">
                    <button class="btn-yellow" style="width:auto; padding:9px 20px; margin:0;"
                            onclick="doUpdate();">&#8635; Update &amp; Restart</button>
                    <button style="width:auto; padding:9px 20px; margin:0; background:#6c757d;"
                            onclick="doRestart();">&#8635; Restart (no update)</button>
                    <label style="margin:0; white-space:nowrap;" title="10 s countdown in the arena and lobby, then every pilot is disconnected cleanly before the pull/restart. Untick for the hard way: no warning, everyone dropped by the restart.">
                      <input type="checkbox" id="grace" checked style="width:auto; margin:0 4px 0 0;"> Graceful (10 s countdown, drain pilots first)</label>
                    <small style="color:#666; flex:1; min-width:280px;">
                      <strong>Update &amp; Restart</strong> runs <code>git pull --ff-only</code> then
                      restarts (tagged <code>UPDATE</code>). <strong>Restart</strong> reboots the
                      <em>current</em> build with no pull (tagged <code>RESTART</code>) - use it to
                      clear state or recover a wedged server. Either way the server goes down for a
                      few seconds and players are disconnected, so do it between sessions; Restart
                      warns any players first.
                    </small>
                  </div>
                </div>
                <pre id="con" style="background:#1e1e1e;color:#ddd;padding:12px;border-radius:6px;height:62vh;overflow:auto;font-size:12px;line-height:1.4;white-space:pre-wrap;word-break:break-word;margin:0;"></pre>
                <script>
                var COLORS={DEBUG:"#888",INFO:"#ddd",WARNING:"#e6c07b",ERROR:"#e06c75"};
                var DATA=[];
                function esc(s){return s.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");}
                function render(){
                  var flt=document.getElementById('flt').value.toLowerCase();
                  var con=document.getElementById('con');
                  var atBottom=con.scrollTop+con.clientHeight>=con.scrollHeight-30;
                  con.innerHTML=DATA.filter(function(d){return !flt||d.line.toLowerCase().indexOf(flt)>=0;})
                    .map(function(d){return '<span style="color:'+(COLORS[d.level]||"#ddd")+'">'+esc(d.line)+'</span>';})
                    .join("\\n");
                  if(atBottom) con.scrollTop=con.scrollHeight;
                }
                function reload(){
                  var lvl=document.getElementById('lvl').value;
                  fetch('/admin/logs.json?level='+lvl).then(function(r){return r.json();})
                    .then(function(j){DATA=j.lines;render();showCounts(j.players);showVer(j.version);}).catch(function(){});
                }
                function showVer(v){
                  var el=document.getElementById('sver');
                  if(el) el.textContent='server: '+(v||'n/a');
                }
                function showCounts(p){
                  var el=document.getElementById('pcount');
                  if(!el) return;
                  if(!p){ el.textContent='players: n/a'; el.style.color='#888'; return; }
                  el.style.color = p.connected>0 ? '#7ec97e' : '#888';
                  el.textContent = p.connected+' connected \\u00b7 '+p.in_arena+' in arena \\u00b7 '+p.flying+' flying';
                }
                var timer=null;
                function toggle(){var on=document.getElementById('auto').checked;
                  if(on){timer=setInterval(reload,2000);}else{if(timer)clearInterval(timer);timer=null;}}
                var HIST=[],HI=-1;
                function sendCmd(ev){
                  ev.preventDefault();
                  var box=document.getElementById('cmd');
                  var v=box.value.trim();
                  if(!v) return false;
                  HIST.push(v); HI=HIST.length;
                  box.value='';
                  fetch('/admin/console_cmd',{method:'POST',
                    headers:{'Content-Type':'application/x-www-form-urlencoded'},
                    body:'cmd='+encodeURIComponent(v)})
                    .then(function(){setTimeout(reload,250);})
                    .catch(function(){});
                  return false;
                }
                document.getElementById('cmd').addEventListener('keydown',function(e){
                  if(e.key==='ArrowUp'){ if(HI>0){HI--; this.value=HIST[HI];} e.preventDefault(); }
                  else if(e.key==='ArrowDown'){ if(HI<HIST.length-1){HI++; this.value=HIST[HI];}
                    else {HI=HIST.length; this.value='';} e.preventDefault(); }
                });
                function graceArg(){ var g=document.getElementById('grace'); return (g && g.checked) ? ' graceful' : ''; }
                function doUpdate(){
                  var g = graceArg();
                  if(!confirm('Update and restart the server?\\n\\n'
                    + '\\u2022 git pull --ff-only in the server directory\\n'
                    + '\\u2022 the server process restarts\\n'
                    + (g ? '\\u2022 GRACEFUL: 10 s countdown to every pilot, then a clean disconnect for all, then the pull\\n\\n'
                         : '\\u2022 HARD: ALL CONNECTED PLAYERS ARE DISCONNECTED without warning\\n\\n')
                    + 'The pull is aborted (and nothing restarts) if the working tree has\\n'
                    + 'local edits or the branches have diverged.')) return;
                  document.getElementById('auto').checked = true; toggle();
                  fetch('/admin/console_cmd',{method:'POST',
                    headers:{'Content-Type':'application/x-www-form-urlencoded'},
                    body:'cmd=update' + encodeURIComponent(g)})
                    .then(function(){setTimeout(reload,300);})
                    .catch(function(){});
                }
                function doRestart(){
                  var g = graceArg();
                  if(!confirm('Restart the CURRENT server build now?\\n\\n'
                    + '\\u2022 NO git pull - the running code is unchanged\\n'
                    + '\\u2022 the server process restarts\\n'
                    + (g ? '\\u2022 GRACEFUL: 10 s countdown to every pilot, then a clean disconnect for all\\n\\n'
                         : '\\u2022 HARD: ALL CONNECTED PLAYERS ARE DISCONNECTED (one warning line, 1.5 s)\\n\\n')
                    + 'Use this to clear state or recover a wedged server.')) return;
                  document.getElementById('auto').checked = true; toggle();
                  fetch('/admin/console_cmd',{method:'POST',
                    headers:{'Content-Type':'application/x-www-form-urlencoded'},
                    body:'cmd=restart' + encodeURIComponent(g)})
                    .then(function(){setTimeout(reload,300);})
                    .catch(function(){});
                }
                reload(); toggle();
                </script>
"""

# v318: tab chrome for the admin page. Kept as a PLAIN string (not an f-string) so the CSS and
# JS braces need no doubling - the admin page body is an f-string and mixing the two is how
# brace-escaping bugs get in.
# Structure: two top-level tabs (User Management | Arenas); User Management has two sub-tabs
# (Users | Pilot Stats). Every panel carries its own filter box that hides non-matching table
# rows client-side. The chosen tab is remembered so the POST-then-redirect-to-/admin cycle
# (rename, reset, create, save) returns you to the panel you were working in instead of
# bouncing back to Users every time.
ADMIN_TABS_ASSETS = """
<style>
  .tabbar { display:flex; gap:4px; border-bottom:2px solid #dee2e6; margin-bottom:0; }
  .tabbar button { width:auto; margin:0; border-radius:6px 6px 0 0; background:#e9ecef; color:#495057;
                   padding:11px 22px; font-size:1em; border:1px solid #dee2e6; border-bottom:none;
                   position:relative; top:2px; }
  .tabbar button:hover { background:#dde2e6; }
  .tabbar button.on { background:#fff; color:#0b5ed7; border-bottom:2px solid #fff; }
  .subbar { display:flex; gap:4px; margin:14px 0 0 0; }
  .subbar button { width:auto; margin:0; padding:7px 16px; font-size:0.9em; border-radius:14px;
                   background:#f1f3f5; color:#495057; border:1px solid #dee2e6; }
  .subbar button:hover { background:#e6e9ec; }
  .subbar button.on { background:#0d6efd; color:#fff; border-color:#0d6efd; }
  .panel { display:none; }
  .panel.on { display:block; }
  .filterbar { display:flex; align-items:center; gap:10px; margin:14px 0 6px; }
  .filterbar input { flex:1; padding:9px 12px; margin:0; border:1px solid #ccc; border-radius:4px; }
  .filtercount { color:#888; font-size:0.85em; white-space:nowrap; }
</style>
<script>
function faShow(group, id){
  var scope = document.querySelectorAll('[data-group="'+group+'"]');
  for (var i=0;i<scope.length;i++){
    var on = scope[i].getAttribute('data-panel')===id;
    scope[i].classList.toggle('on', on);
  }
  var btns = document.querySelectorAll('[data-btngroup="'+group+'"]');
  for (var j=0;j<btns.length;j++){
    btns[j].classList.toggle('on', btns[j].getAttribute('data-target')===id);
  }
  try { localStorage.setItem('fa_admin_'+group, id); } catch(e){}
}
function faFilter(inputEl){
  var tbl = document.getElementById(inputEl.getAttribute('data-table'));
  if(!tbl) return;
  var q = inputEl.value.toLowerCase();
  var rows = tbl.getElementsByTagName('tr');
  var shown = 0, total = 0;
  for (var i=0;i<rows.length;i++){
    var txt = (rows[i].textContent||'').toLowerCase();
    total++;
    var hit = !q || txt.indexOf(q) >= 0;
    rows[i].style.display = hit ? '' : 'none';
    if(hit) shown++;
  }
  var out = document.getElementById(inputEl.getAttribute('data-count'));
  if(out) out.textContent = q ? (shown + ' of ' + total) : (total + ' total');
}
document.addEventListener('DOMContentLoaded', function(){
  var groups = ['main','user'];
  for (var g=0; g<groups.length; g++){
    var saved = null;
    try { saved = localStorage.getItem('fa_admin_'+groups[g]); } catch(e){}
    var exists = saved && document.querySelector('[data-group="'+groups[g]+'"][data-panel="'+saved+'"]');
    if (exists) faShow(groups[g], saved);
  }
  var f = document.querySelectorAll('.filterbar input');
  for (var i=0;i<f.length;i++){ faFilter(f[i]); }
  faLoadLogs();
  faLoadStalls();
});
function faBytes(n){
  if(n < 1024) return n + ' B';
  if(n < 1048576) return (n/1024).toFixed(1) + ' KB';
  return (n/1048576).toFixed(1) + ' MB';
}
function faFileList(url, src, tblId, dirId, sumId, fltId){
  // v418f5: one loader for both file tabs (run logs + stall dumps). `src` is appended to the
  // view/download links so the server resolves the name against the matching root.
  var tb = document.getElementById(tblId);
  if(!tb) return;
  tb.innerHTML = '<tr><td>Loading&hellip;</td></tr>';
  var extra = src ? '&src=' + src : '';
  fetch(url).then(function(r){return r.json();}).then(function(j){
    var d = document.getElementById(dirId);
    if(d) d.textContent = j.dir || '(directory not available)';
    if(!j.files || !j.files.length){
      tb.innerHTML = '<tr><td>' + (src==='stall'
        ? 'No stall dumps - STALL-WATCH has not fired this run.'
        : 'No log files found.') + '</td></tr>';
      var s0 = document.getElementById(sumId);
      if(s0) s0.textContent = '0 files';
      return;
    }
    var total = 0, html = '';
    for(var i=0;i<j.files.length;i++){
      var f = j.files[i];
      total += f.size;
      var when = new Date(f.mtime*1000).toLocaleString();
      var q = encodeURIComponent(f.name);
      html += '<tr><td><strong>' + f.name + '</strong><br>'
            + '<small style="color:#666;">' + faBytes(f.size) + ' &middot; ' + when + '</small></td>'
            + '<td style="text-align:right; white-space:nowrap;">'
            + '<a class="btn-green" style="display:inline-block;width:auto;padding:7px 13px;'
            + 'margin:0 6px 0 0;text-decoration:none;" href="/admin/log_view?name=' + q + extra + '">View tail</a>'
            + '<a class="btn-yellow" style="display:inline-block;width:auto;padding:7px 13px;'
            + 'margin:0;text-decoration:none;color:#333;" href="/admin/log_download?name=' + q + extra + '">Download</a>'
            + '</td></tr>';
    }
    tb.innerHTML = html;
    var s = document.getElementById(sumId);
    if(s) s.textContent = j.files.length + ' files, ' + faBytes(total) + ' total';
    var fb = document.getElementById(fltId);
    if(fb) faFilter(fb);
  }).catch(function(e){
    tb.innerHTML = '<tr><td style="color:#c00;">Could not load the file list.</td></tr>';
  });
}
function faLoadLogs(){
  faFileList('/admin/logfiles.json', '', 'logsTable', 'logsDir', 'logsSummary', 'logsFilter');
}
function faLoadStalls(){
  faFileList('/admin/stallfiles.json', 'stall', 'stallsTable', 'stallsDir', 'stallsSummary', 'stallsFilter');
}
</script>
"""

# v405f5: ladder tab chrome + behaviour. PLAIN string (not an f-string) - the ladder page body
# is an f-string and CSS/JS braces inside one need doubling; keeping this separate means the
# braces pass through untouched (same reasoning as ADMIN_TABS_ASSETS above).
LADDER_TABS_ASSETS = """
                <style>
                  .lbar { display:flex; gap:6px; padding:15px 15px 0; }
                  .ltab { width:auto; margin:0; padding:8px 18px; font-size:0.95em; border-radius:14px;
                          background:#f1f3f5; color:#495057; border:1px solid #dee2e6; }
                  .ltab:hover { background:#e6e9ec; }
                  .ltab.lon { background:#0d6efd; color:#fff; border-color:#0d6efd; }
                  /* v713f5: the Squadrons board grew to 13 columns - keep it inside the card:
                     the panel scrolls sideways, cells stay on one line at a slightly smaller size */
                  .lpanel { overflow-x:auto; }
                  .lpanel table { width:100%; min-width:100%; }
                  #lsqn, #lcareer, #ltc { font-size:0.9em; }
                  #lsqn th, #lsqn td, #lcareer th, #lcareer td, #ltc th, #ltc td { white-space:nowrap; padding:6px 8px; }
                </style>
                <script>
                function lshow(tid){
                  /* v545f5: panels discovered from the DOM (was a hardcoded id list, which left any
                     newer tab - e.g. Squadrons - permanently hidden: lshow hid all listed panels
                     and never showed the unlisted one -> blank page). */
                  var ps=document.querySelectorAll('.lpanel');
                  for(var i=0;i<ps.length;i++){
                    var id=ps[i].id.substring(4);   /* strip 'pan-' */
                    ps[i].style.display=(id===tid)?'block':'none';
                    var b=document.getElementById('btn-'+id);
                    if(b) b.classList.toggle('lon', id===tid);
                  }
                  try{localStorage.setItem('fa_ladder_tab',tid);}catch(e){}
                  var s=document.getElementById('searchInput');
                  if(s) lfilter(s.value);
                }
                function lfilter(q){
                  q=(q||'').toLowerCase();
                  var rows=document.querySelectorAll('.lpanel tbody tr');
                  for(var i=0;i<rows.length;i++){
                    var name=rows[i].cells[1].textContent.toLowerCase();
                    rows[i].style.display=(!q||name.indexOf(q)>=0)?'':'none';
                  }
                }
                document.getElementById('searchInput').addEventListener('keyup',function(){lfilter(this.value);});
                function sortLadder(tid,n){
                  var table, rows, switching, i, x, y, shouldSwitch, dir, switchcount = 0;
                  table = document.getElementById(tid);
                  if(!table) return;
                  switching = true;
                  dir = "asc";
                  while (switching) {
                    switching = false;
                    rows = table.rows;
                    for (i = 1; i < (rows.length - 1); i++) {
                      shouldSwitch = false;
                      x = rows[i].getElementsByTagName("TD")[n];
                      y = rows[i + 1].getElementsByTagName("TD")[n];
                      var valX = isNaN(parseFloat(x.innerHTML)) ? x.innerHTML.toLowerCase() : parseFloat(x.innerHTML);
                      var valY = isNaN(parseFloat(y.innerHTML)) ? y.innerHTML.toLowerCase() : parseFloat(y.innerHTML);
                      if (dir == "asc") {
                        if (valX > valY) { shouldSwitch = true; break; }
                      } else if (dir == "desc") {
                        if (valX < valY) { shouldSwitch = true; break; }
                      }
                    }
                    if (shouldSwitch) {
                      rows[i].parentNode.insertBefore(rows[i + 1], rows[i]);
                      switching = true;
                      switchcount++;
                    } else {
                      if (switchcount == 0 && dir == "asc") {
                        dir = "desc";
                        switching = true;
                      }
                    }
                  }
                }
                (function(){
                  var saved=null;
                  try{saved=localStorage.getItem('fa_ladder_tab');}catch(e){}
                  if(saved&&document.getElementById('pan-'+saved)) lshow(saved);
                })();
                </script>
"""

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def _connect():
    """Open a SQLite connection with a busy timeout. Now that the web server is threaded, several
    requests can hit the DB at once; a 5s busy_timeout makes a writer wait for a concurrent write
    to finish instead of immediately raising 'database is locked'. check_same_thread=False is safe
    here because each connection is created, used, and closed within a single request handler (we
    never share one connection across threads)."""
    conn = sqlite3.connect(SRV['db_path'], timeout=5.0, check_same_thread=False)
    try:
        conn.execute('PRAGMA busy_timeout=5000')
    except Exception:
        pass
    return conn

def migrate_web_db():
    conn = sqlite3.connect(SRV['db_path'])
    c = conn.cursor()
    c.execute("PRAGMA table_info(accounts)")
    columns = [row[1] for row in c.fetchall()]
    
    if 'web_password' not in columns:
        c.execute("ALTER TABLE accounts ADD COLUMN web_password TEXT")
    if 'client_path' not in columns:
        c.execute("ALTER TABLE accounts ADD COLUMN client_path TEXT")
    if 'is_admin' not in columns:
        c.execute("ALTER TABLE accounts ADD COLUMN is_admin INTEGER DEFAULT 0")
        
    c.execute("UPDATE accounts SET is_admin=1 WHERE account_name='admin'")

    # Arena (room) section-header / category column, editable from the admin Arena
    # Management panel. Default 'Custom Arenas' matches the game server's prior hardcoded
    # value. The game server's init_rooms_db adds this too; harmless if already present.
    try:
        rcols = [row[1] for row in c.execute("PRAGMA table_info(rooms)").fetchall()]
        if rcols and 'category' not in rcols:
            c.execute("ALTER TABLE rooms ADD COLUMN category TEXT NOT NULL DEFAULT 'Custom Arenas'")
        if rcols and 'persistent' not in rcols:
            # v475: cleanup-exemption flag, set from the arena-management checkbox. The game
            # server's init_rooms_db adds this too; harmless if already present.
            c.execute("ALTER TABLE rooms ADD COLUMN persistent INTEGER NOT NULL DEFAULT 0")
        if rcols and 'password_protected' not in rcols:
            # Denormalised lock-icon flag for the arena list. The game server's init_rooms_db
            # adds AND backfills this from the stored blobs; here we only ensure the column
            # exists (default 0) in case the web server reaches the DB first. Harmless if present.
            c.execute("ALTER TABLE rooms ADD COLUMN password_protected INTEGER NOT NULL DEFAULT 0")
    except Exception:
        pass

    conn.commit()
    conn.close()
    SRV['log']('WEB', 'Database schema verified for web login and admin roles.')

def is_user_admin(username):
    if not username: return False
    try:
        conn = sqlite3.connect(SRV['db_path'])
        res = conn.execute("SELECT is_admin FROM accounts WHERE account_name=?", (username,)).fetchone()
        conn.close()
        return res and res[0] == 1
    except:
        return False

# v464 read-only log access for diagnostics tooling: the four LOG endpoints (logs.json,
# logfiles.json, log_view, log_download) accept EITHER an admin session OR ?key=<LOG_READ_TOKEN>.
# Read-only and log-scoped - account/settings/moderation endpoints remain strictly
# admin-session.
# 2026-09-29 SECURITY: the token used to be a constant HERE, and the repo is public - anyone
# reading the source could pull every live/archived log (player IPs, account names, typed
# squadron passwords). The old token is burned (it stays in git history forever). The token
# now lives in log_token.txt next to this file (gitignored) or the file named by the env var
# FA_LOG_TOKEN_FILE; >=32 chars. No file = token access DISABLED, admin sessions still work.
# Rotate: write a new token into the file and restart the web portion.
#   python3 -c "import secrets;print(secrets.token_hex(24))" > log_token.txt
def _load_log_token():
    p = (os.environ.get('FA_LOG_TOKEN_FILE')
         or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'log_token.txt'))
    try:
        with open(p, encoding='ascii') as f:
            t = f.read().strip()
        return t if len(t) >= 32 else None
    except (OSError, UnicodeDecodeError):
        return None

LOG_READ_TOKEN = _load_log_token()

# 2026-09-29 SECURITY [WEBACCESS]: who read the logs, and how. The HTTP layer's log_message is
# silenced and WEBPERF never had a client address, so 'was that poll us or an outsider?' was
# unanswerable. One line per (ip, method, user) per WEBACCESS_QUIET_S - an open Live Console
# polling every 2s costs one line per 10 min, not a flood. BAD-TOKEN = a wrong ?key= (probing).
WEBACCESS_QUIET_S = 600
_ACCESS_SEEN = {}
_ACCESS_LOCK = threading.Lock()

def _log_access(handler, user, via):
    try:
        ip = handler.client_address[0]
        k, now = (ip, via, user), time.time()
        with _ACCESS_LOCK:
            if now - _ACCESS_SEEN.get(k, 0) < WEBACCESS_QUIET_S:
                return
            _ACCESS_SEEN[k] = now
            if len(_ACCESS_SEEN) > 4096:            # scanner churn: drop stale keys
                for kk in [kk for kk, t in _ACCESS_SEEN.items() if now - t > WEBACCESS_QUIET_S]:
                    _ACCESS_SEEN.pop(kk, None)
        ua = (handler.headers.get('User-Agent') or '')[:80]
        SRV['log']('WEBACCESS', f'{handler.path.split("?")[0]} by {user or "-"} '
                                f'via {via} from {ip} ua={ua!r}')
    except Exception:
        pass

def _log_read_ok(handler, user):
    if is_user_admin(user):
        _log_access(handler, user, 'session')
        return True
    try:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(handler.path).query)
        key = qs.get('key', [''])[0]
    except Exception:
        key = ''
    if not key:
        return False
    if LOG_READ_TOKEN and hmac.compare_digest(key.encode('utf-8', 'replace'),
                                              LOG_READ_TOKEN.encode('ascii')):
        _log_access(handler, user, 'token')
        return True
    _log_access(handler, user, 'BAD-TOKEN')
    return False

def arena_owner_account(room_id):
    """Return the account_name that created a room, or '' if unknown."""
    try:
        conn = sqlite3.connect(SRV['db_path'])
        rcols = [r[1] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()]
        if 'account_name' not in rcols:
            conn.close(); return ''
        row = conn.execute("SELECT COALESCE(account_name,'') FROM rooms WHERE room_id=?", (room_id,)).fetchone()
        conn.close()
        return (row[0] if row else '') or ''
    except Exception:
        return ''

def user_can_edit_arena(username, room_id):
    """A user may edit an arena if they are an admin OR they created it (account match)."""
    if not username:
        return False
    if is_user_admin(username):
        return True
    return arena_owner_account(room_id) == username

# --- v317: NAME VALIDATION ----------------------------------------------------
# There is NO character restriction on pilot names anywhere in the game server - the limits
# people hit are enforced by the CLIENT's own name-entry box. Names travel the wire as
# NUL-terminated ASCII inside fixed 32-byte fields, so the only things that genuinely break are:
#   * a NUL or any control byte (terminates the string early / trips the client's text parser,
#     which is what the "Wrong char 13, pos 1" errors look like)
#   * non-ASCII (the fields are ASCII; the client renders bytes >0x7e as garbage)
#   * more than 31 characters (32 minus the terminator)
# Everything else printable is fine, which is exactly what lets an admin create the reserved
# looking staff names - @HQ, @FA, @INSTRUCTOR, @HELP - and use @ * # ! and spaces.
NAME_MAX = 31

def _valid_name(name):
    """Return (ok, cleaned_or_error). Accepts printable ASCII 0x20..0x7e, 1..31 chars."""
    if name is None:
        return False, 'Name is empty.'
    # Only trim the outer edges - interior spaces are legal and intentional ("@FA Instructor").
    n = name.strip()
    if not n:
        return False, 'Name is empty.'
    if len(n) > NAME_MAX:
        return False, f'Name is {len(n)} characters; the wire field holds {NAME_MAX}.'
    bad = sorted({c for c in n if not (0x20 <= ord(c) <= 0x7e)})
    if bad:
        shown = ', '.join(f'0x{ord(c):02x}' for c in bad)
        return False, ('Name contains bytes that are not printable ASCII (' + shown +
                       '). Control bytes terminate the name field and corrupt the client parse.')
    return True, n

def _name_taken(conn, table, column, name):
    row = conn.execute(f"SELECT 1 FROM {table} WHERE {column}=? COLLATE NOCASE", (name,)).fetchone()
    return row is not None

# Every place a name is stored. The DB has NO foreign keys, so a rename must touch all of these
# in one transaction or the pilot's stats / arenas silently orphan.
ACCOUNT_REFS = [('accounts', 'account_name'), ('pilots', 'account_name'),
                ('room_players', 'account_name'), ('rooms', 'account_name'),
                ('account_ips', 'account')]                                  # 2026-12-14 (b): the address history follows the name
PILOT_REFS   = [('pilots', 'pilot_name'), ('room_players', 'pilot_name'),
                ('rooms', 'creator_pilot'),
                ('pilot_conduct', 'pilot'), ('pilot_conduct', 'other'),      # 2026-12-13 (c): the staff conduct log follows the name
                ('pilots_pre_split', 'pilot_name')]                          # 2026-12-15 (f): ... and his record from before the score split

# 2026-12-13 [RELEASE SCORE RESET]. What 'as if they just joined up' sets to 0 on a pilot: every column that feeds the HQ
# Scores screen (msg 25), the rank / aces (msg 88) and the three ladder boards. NOT these: who he is and what he may do.
SCORE_RESET_PILOT_COLS = (
    'rank', 'score', 'bomber_score', 'kills', 'deaths', 'aces', 'kills_fighters', 'kills_bombers', 'kills_in_a_row',
    'planes_lost', 'planes_lost_ai', 'assists', 'captures',
    'ai_fighters', 'ai_bombers', 'ai_ships', 'ai_tanks', 'ai_ground', 'ai_buildings', 'ai_trains',
    'score_ffa', 'bscore_ffa', 'kills_ffa', 'deaths_ffa',
    'score_tc', 'bscore_tc', 'kills_tc', 'deaths_tc',
    'score_events', 'bscore_events', 'kills_events', 'deaths_events')
SCORE_KEEP_PILOT_COLS = ('pilot_name', 'account_name', 'squadron', 'rights', 'admin_rights', 'slot_index')
SCORE_RESET_SQUADRON_COLS = ('score', 'kills', 'deaths', 'ai_buildings', 'ai_tanks', 'ai_ground', 'ai_trains', 'captures')

# 2026-12-15 (f) [SCORES PER GAME TYPE] (server v968f13i; Alon: 'Scoring needs to be kept separate per game type: Dogfighting (NAW
# and FFA), Territorial combat, Events, Total or career. Aces, rank and points will all tally separately per game type').
# Each type has the whole set in `pilots`: score_<t> / bscore_<t> / kills_<t> / deaths_<t> (they were there) and <name>_<t> for
# SCORE_TYPE_BASES. The columns without a suffix are the TOTAL: rank and the two scores = the best of the three (the game server
# keeps them), the counters add up. Table pilots_pre_split holds what a pilot had as his career when the scores were split; it
# counts as a fourth candidate for the Total until the release reset empties it.
SCORE_TYPES = ('ffa', 'tc', 'events')
SCORE_TYPE_NAMES = {'ffa': 'Dogfighting', 'tc': 'Territorial Combat', 'events': 'Events'}
SCORE_TYPE_BASES = ('rank', 'aces', 'kills_in_a_row', 'kills_fighters', 'kills_bombers', 'planes_lost', 'planes_lost_ai', 'assists',
                    'ai_fighters', 'ai_bombers', 'ai_ships', 'ai_tanks', 'ai_ground', 'ai_buildings', 'ai_trains', 'captures')
SCORE_RESET_PILOT_COLS = SCORE_RESET_PILOT_COLS + tuple(f'{_b}_{_t}' for _t in SCORE_TYPES for _b in SCORE_TYPE_BASES)
PRE_SPLIT_DDL = ("CREATE TABLE IF NOT EXISTS pilots_pre_split (pilot_name TEXT PRIMARY KEY, rank INTEGER, score INTEGER, "
                 "bomber_score INTEGER, aces INTEGER, kills_in_a_row INTEGER, saved_at TEXT)")

def score_pre_set(conn, pilot, rank, score, bomber_score):
    """The staff typed a Total by hand: keep it as the pilot's record 'from before the split' (it counts for the Total until a
    game type of his passes it, or the release reset)."""
    conn.execute(PRE_SPLIT_DDL)
    conn.execute("INSERT INTO pilots_pre_split (pilot_name, rank, score, bomber_score, aces, kills_in_a_row, saved_at) VALUES (?,?,?,?,0,0,?) "
                 "ON CONFLICT(pilot_name) DO UPDATE SET rank=excluded.rank, score=excluded.score, bomber_score=excluded.bomber_score, saved_at=excluded.saved_at",
                 (pilot, int(rank), int(score), int(bomber_score), time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime())))

# 2026-12-18 (k) [THE TOTAL ADDS UP] (server v968f13s; Taurus, relayed by Alon: 'Total tab is not totaling all scores'; Alon's
# ruling: 'Add up, rank from the sum'). The Total's fighter and bomber score = the three game types added, its rank = what those
# points together give on the rank ladder. The rule in force is the GAME SERVER's: it names it in the scoring reference this
# file reads already ('total_rule': 'sum'); a server from before v968f13s names none and gets the rule it has - the best of the
# three. So the web editor always writes a Total the way the game server would.
def score_total_rule_name():
    """'sum' (the three game types added up, v968f13s) or 'best' (the best of the three, v968f13i..r) - the game server's."""
    try:
        return 'sum' if (_scoring_ref() or {}).get('total_rule') == 'sum' else 'best'
    except Exception:
        return 'best'

def score_rank_idx_for(points):
    """The rank index 0..12 that these points give on the game server's ladder; None when the ladder is not to be had."""
    try:
        idx = 0
        for r in (_scoring_ref() or {})['ranks']:
            if int(points) >= int(r['lo']):
                idx = max(idx, int(r['idx']))
        return min(max(idx, 0), 12)
    except Exception:
        return None

def score_total_rule(types, pre=None):
    """A pilot's Total by the game server's rule (its score_total_by_rule). types = [(fighter, bomber, rank)] of his game
    types, pre = the same of his record from before the split, or None. Returns (fighter score, bomber score, rank)."""
    types = [(int(a or 0), int(b or 0), int(c or 0)) for a, b, c in types] or [(0, 0, 0)]
    pf, pb, pr = (int(v or 0) for v in (pre or (0, 0, 0)))
    summed = score_total_rule_name() == 'sum'
    if summed:
        tf = sum(x[0] for x in types); tb = sum(x[1] for x in types)
    else:
        best = types[0]
        for c in types[1:]:
            if c[0] + c[1] > best[0] + best[1]:
                best = c
        tf, tb = best[0], best[1]
    if pf + pb > tf + tb:
        tf, tb = pf, pb
    rk = max([x[2] for x in types] + [pr])
    if summed:
        _ri = score_rank_idx_for(tf + tb)
        if _ri is not None:
            rk = max(rk, _ri)
    return (tf, tb, min(max(rk, 0), 12))

def score_total_refresh_sql(conn, pilot):
    """Set one pilot's Total from his three game types (and his pre-split record): rank = the highest, score / bomber_score =
    those of the candidate with the most points. The same rule as the game server's score_total_refresh. Returns the Total or None."""
    pcols = _table_cols(conn, 'pilots')
    if not all(c in pcols for _t in SCORE_TYPES for c in (f'score_{_t}', f'bscore_{_t}', f'rank_{_t}')) or 'bomber_score' not in pcols:
        return None
    row = conn.execute("SELECT " + ", ".join(f"COALESCE(score_{_t},0), COALESCE(bscore_{_t},0), COALESCE(rank_{_t},0)" for _t in SCORE_TYPES)
                       + " FROM pilots WHERE pilot_name=?", (pilot,)).fetchone()
    if not row:
        return None
    cands = [(int(row[3 * i] or 0), int(row[3 * i + 1] or 0), int(row[3 * i + 2] or 0)) for i in range(len(SCORE_TYPES))]
    pre = None
    if _table_cols(conn, 'pilots_pre_split'):
        pre = conn.execute("SELECT COALESCE(score,0), COALESCE(bomber_score,0), COALESCE(rank,0) FROM pilots_pre_split WHERE pilot_name=?", (pilot,)).fetchone()
    tot = score_total_rule(cands, pre)                               # 2026-12-18 (k): by the game server's rule (v968f13s: added up)
    conn.execute("UPDATE pilots SET score=?, bomber_score=?, rank=? WHERE pilot_name=?", tot + (pilot,))
    return tot

def _table_cols(conn, table):
    try:
        return [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    except Exception:
        return []

def db_backup_copy(tag):
    """A consistent copy of the database beside it: db_backups/fa_server_<tag>_<stamp>.db, made with SQLite's backup (safe
    while the game server writes). Checked: the copy opens and holds as many pilots as the original. Returns its path;
    raises when anything about it is not right - the caller then changes nothing."""
    db = SRV['db_path']
    d = os.path.join(os.path.dirname(os.path.abspath(db)), 'db_backups')
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, 'fa_server_%s_%s.db' % (tag, time.strftime('%Y%m%d_%H%M%S')))
    if os.path.exists(path):
        raise RuntimeError('a backup of this second exists already - try again')
    s = sqlite3.connect(db, timeout=10.0)
    try:
        b = sqlite3.connect(path)
        try:
            s.backup(b)
            b.commit()
        finally:
            b.close()
        n0 = s.execute("SELECT COUNT(*) FROM pilots").fetchone()[0]
    finally:
        s.close()
    c = sqlite3.connect(path)
    try:
        n1 = c.execute("SELECT COUNT(*) FROM pilots").fetchone()[0]
        ok = c.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        c.close()
    if n1 != n0 or str(ok).lower() != 'ok':
        raise RuntimeError(f'the backup does not check out ({n1} of {n0} pilots, integrity {ok})')
    return path

def scores_reset_all(conn, squadrons=True, daily=True):
    """Every pilot's scores, ranks and counters to 0; optionally the squadron totals and the week / month rows. The caller
    commits. Returns a report: {'pilots', 'pilot_cols', 'had_values', 'left_alone', 'squadrons', 'squadron_cols', 'daily_rows'}."""
    rep = {'pilots': 0, 'pilot_cols': [], 'had_values': 0, 'left_alone': [], 'squadrons': None, 'squadron_cols': [], 'daily_rows': None}
    pcols = _table_cols(conn, 'pilots')
    cols = [c for c in SCORE_RESET_PILOT_COLS if c in pcols]
    rep['pilot_cols'] = cols
    rep['left_alone'] = [c for c in pcols if c not in cols and c not in SCORE_KEEP_PILOT_COLS]
    rep['pilots'] = conn.execute("SELECT COUNT(*) FROM pilots").fetchone()[0]
    if cols:
        rep['had_values'] = conn.execute("SELECT COUNT(*) FROM pilots WHERE " + ' OR '.join(f'COALESCE({c},0)<>0' for c in cols)).fetchone()[0]
        conn.execute("UPDATE pilots SET " + ', '.join(f'{c}=0' for c in cols))
    if _table_cols(conn, 'pilots_pre_split'):                         # 2026-12-15 (f): the records from before the split go too -
        rep['pre_split_rows'] = conn.execute("SELECT COUNT(*) FROM pilots_pre_split").fetchone()[0]     # they would hold every Total up
        conn.execute("DELETE FROM pilots_pre_split")
    if squadrons:
        scols = _table_cols(conn, 'squadrons')
        sc = [c for c in SCORE_RESET_SQUADRON_COLS if c in scols]
        rep['squadron_cols'] = sc
        if scols:
            rep['squadrons'] = conn.execute("SELECT COUNT(*) FROM squadrons").fetchone()[0]
            if sc:
                conn.execute("UPDATE squadrons SET " + ', '.join(f'{c}=0' for c in sc))
    if daily and _table_cols(conn, 'pilot_stats_daily'):
        rep['daily_rows'] = conn.execute("SELECT COUNT(*) FROM pilot_stats_daily").fetchone()[0]
        conn.execute("DELETE FROM pilot_stats_daily")
    return rep

def pilots_online_now():
    """Lower-case names of the pilots connected to the game server right now (the who's-online feed). set() when unknown."""
    try:
        fn = SRV.get('online_players')
        d = fn() if fn else None
        return {str(p.get('pilot') or '').lower() for p in (d or {}).get('players', []) if p.get('pilot')}
    except Exception:
        return set()

def pilot_delete(conn, pilot):
    """Remove one pilot: his row, his room memberships, his week / month rows. The caller commits. Returns (his row as a
    dict, report list). Raises ValueError when there is no such pilot."""
    pcols = _table_cols(conn, 'pilots')
    row = conn.execute("SELECT * FROM pilots WHERE pilot_name=?", (pilot,)).fetchone()
    if row is None:
        raise ValueError(f'No such pilot "{pilot}".')
    rec = dict(zip(pcols, row)); done = []
    n = conn.execute("DELETE FROM pilots WHERE pilot_name=?", (pilot,)).rowcount
    done.append(f'pilots {n}')
    if 'pilot_name' in _table_cols(conn, 'pilots_pre_split'):         # 2026-12-15 (f): a later pilot of this name must not inherit it
        n = conn.execute("DELETE FROM pilots_pre_split WHERE pilot_name=?", (pilot,)).rowcount
        if n:
            done.append(f'pilots_pre_split {n}')
    if 'pilot_name' in _table_cols(conn, 'room_players'):
        n = conn.execute("DELETE FROM room_players WHERE pilot_name=?", (pilot,)).rowcount
        done.append(f'room_players {n}')
    if 'pilot' in _table_cols(conn, 'pilot_stats_daily'):
        n = conn.execute("DELETE FROM pilot_stats_daily WHERE pilot=?", (pilot,)).rowcount
        done.append(f'pilot_stats_daily {n}')
    if 'pilot' in _table_cols(conn, 'pilot_conduct'):                # 2026-12-13 (c): his own rows of the staff conduct log
        n = conn.execute("DELETE FROM pilot_conduct WHERE pilot=?", (pilot,)).rowcount
        done.append(f'pilot_conduct {n}')
    return rec, done

# --- 2026-12-13 (c): THE CONDUCT LOG (staff only) ------------------------------------------------------------------------
# The game server (v968f12z) writes one row per event into pilot_conduct:
#   esc    the pilot left a MOVING plane with Esc         quit   his client closed its connection while he was in the air
#   drop   his connection went silent while in the air    chute  he shot a pilot under his parachute (other = the victim)
# with: damaged (a pilot had hit the plane), hit_age_s (seconds from the last hit to the exit), other (the last hitter),
# booked (a loss was booked). This page only reads it. Admins only; nothing of it goes to the pilots.
CONDUCT_KIND_LABEL = {'esc': 'Left with Esc, plane moving', 'quit': 'Game closed in the air',
                      'drop': 'Connection lost in the air', 'chute': 'Shot a pilot in his parachute'}
CONDUCT_PERIODS = (('1', 'Today'), ('7', 'Last 7 days'), ('30', 'Last 30 days'), ('90', 'Last 90 days'), ('all', 'Everything'))
CONDUCT_FIRE_S = 30          # 'under fire': the last hit by a pilot landed this many seconds or less before he left
CONDUCT_LIST_MAX = 300

def conduct_page(q):
    """The page /admin/conduct as HTML. q = the parsed query string (days, room, pilot, all)."""
    import datetime as _dt
    days = (q.get('days', ['7'])[0] or '7')
    if days not in [k for k, _ in CONDUCT_PERIODS]:
        days = '7'
    room = (q.get('room', ['all'])[0] or 'all')
    if not room.isdigit():
        room = 'all'
    pilot = (q.get('pilot', [''])[0] or '').strip()[:40]
    show_all = q.get('all', ['0'])[0] == '1'
    where = []; args = []
    if days != 'all':
        where.append("day >= ?")
        args.append((_dt.datetime.now(_dt.timezone.utc).date() - _dt.timedelta(days=int(days) - 1)).isoformat())
    if room != 'all':
        where.append("room_id = ?"); args.append(int(room))
    if pilot:
        where.append("pilot = ? COLLATE NOCASE"); args.append(pilot)
    summ = []; evs = []; rooms_seen = []; rname = {}; n_all = 0
    conn = sqlite3.connect(SRV['db_path'])
    try:
        has = bool(_table_cols(conn, 'pilot_conduct'))
        try:
            rname = {int(r[0]): (r[1] or f'Arena {r[0]}') for r in conn.execute("SELECT room_id, room_name FROM rooms").fetchall()}
        except Exception:
            rname = {}
        if has:
            wsql = (' WHERE ' + ' AND '.join(where)) if where else ''
            summ = conn.execute(
                "SELECT pilot, SUM(kind='esc' AND damaged=1), SUM(kind='esc' AND damaged=1 AND booked=0), "
                f"SUM(kind='esc' AND damaged=1 AND hit_age_s IS NOT NULL AND hit_age_s <= {int(CONDUCT_FIRE_S)}), "
                "SUM(kind='esc' AND damaged=0), SUM(kind='quit' AND damaged=1), SUM(kind='quit'), "
                "SUM(kind='drop' AND damaged=1), SUM(kind='drop'), SUM(kind='chute'), COUNT(*) "
                "FROM pilot_conduct" + wsql + " GROUP BY pilot", args).fetchall()
            ew = list(where) + ([] if show_all else ["NOT (kind='esc' AND damaged=0)"])
            evs = conn.execute(
                "SELECT ts, room_id, pilot, kind, other, damaged, hit_age_s, booked, detail FROM pilot_conduct"
                + ((' WHERE ' + ' AND '.join(ew)) if ew else '') + " ORDER BY ts DESC, id DESC LIMIT ?",
                args + [CONDUCT_LIST_MAX + 1]).fetchall()
            rooms_seen = sorted({int(r[0] or 0) for r in conn.execute("SELECT DISTINCT room_id FROM pilot_conduct").fetchall()})
            n_all = conn.execute("SELECT COUNT(*) FROM pilot_conduct").fetchone()[0]
    finally:
        conn.close()
    def arena(rid):
        return hesc(str(rname.get(int(rid or 0), f'Arena {rid}' if rid else '-')))
    def num(v, warn=False):
        v = int(v or 0)
        if not v:
            return "<td style='text-align:right; color:#bbb;'>&middot;</td>"
        return f"<td style='text-align:right;{' font-weight:bold; color:#b02a37;' if warn else ''}'>{v}</td>"
    def pair(a, b):
        a = int(a or 0); b = int(b or 0)
        if not b:
            return "<td style='text-align:right; color:#bbb;'>&middot;</td>"
        return f"<td style='text-align:right;'><strong>{a}</strong> of {b}</td>"
    base = f"days={days}&room={room}"
    summ = sorted(summ, key=lambda r: (-(int(r[1] or 0) + int(r[5] or 0) + int(r[7] or 0) + int(r[9] or 0)), -int(r[10] or 0), str(r[0]).lower()))
    srows = ''
    for r in summ:
        link = f"/admin/conduct?{base}&pilot={urllib.parse.quote(str(r[0]))}&all=1"
        srows += (f"<tr><td><a href='{hesc(link, quote=True)}'>{hesc(str(r[0]))}</a></td>"
                  + num(r[1]) + num(r[2], warn=True) + num(r[3]) + num(r[4]) + pair(r[5], r[6]) + pair(r[7], r[8]) + num(r[9]) + "</tr>")
    if not has:
        stable = ("<p style='color:#888;'>Nothing recorded yet. The game server writes this table from v968f12z on - "
                  "the first row creates it.</p>")
    elif not summ:
        stable = "<p style='color:#888;'>Nothing in this period.</p>"
    else:
        stable = ("<table><tr><th>Pilot</th><th style='text-align:right;'>Esc in flight,<br>plane damaged</th>"
                  "<th style='text-align:right;'>... of those,<br>got away</th>"
                  f"<th style='text-align:right;'>... hit {CONDUCT_FIRE_S} s or less<br>before</th>"
                  "<th style='text-align:right;'>Esc in flight,<br>not damaged</th>"
                  "<th style='text-align:right;'>Game closed in the air<br>(damaged of all)</th>"
                  "<th style='text-align:right;'>Connection lost in the air<br>(damaged of all)</th>"
                  "<th style='text-align:right;'>Chute kills</th></tr>" + srows + "</table>")
    more = len(evs) > CONDUCT_LIST_MAX
    erows = ''
    for ts, rid, pl, kind, other, dmg, age, booked, detail in evs[:CONDUCT_LIST_MAX]:
        when = time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(float(ts or 0)))
        if kind == 'chute':
            dcell = ''; acell = ''; out = 'penalty booked' if booked else 'not booked'
        else:
            dcell = 'yes' if dmg else 'no'
            acell = '' if age is None else (f'<strong>{int(age)} s before</strong>' if int(age) <= CONDUCT_FIRE_S else f'{int(age)} s before')
            if kind == 'esc':
                out = 'loss booked' if booked else ('<strong>got away</strong>' if dmg else 'nothing to book')
            else:
                out = 'loss booked' if booked else 'not booked'
        style = " style='background:#fdecea;'" if (kind == 'esc' and dmg and not booked) else ''
        erows += (f"<tr{style}><td style='white-space:nowrap;'>{when}</td><td>{arena(rid)}</td><td>{hesc(str(pl))}</td>"
                  f"<td>{hesc(CONDUCT_KIND_LABEL.get(kind, str(kind)))}</td><td>{hesc(str(other or ''))}</td><td>{dcell}</td>"
                  f"<td style='white-space:nowrap;'>{acell}</td><td style='white-space:nowrap;'>{out}</td>"
                  f"<td style='color:#666; font-size:0.9em;'>{hesc(str(detail or ''))}</td></tr>")
    if not has:
        etable = ''
    elif not evs:
        etable = "<p style='color:#888;'>No events in this period.</p>"
    else:
        etable = ("<table><tr><th>When (UTC)</th><th>Arena</th><th>Pilot</th><th>What</th><th>Last hitter / victim</th>"
                  "<th>Plane damaged</th><th>Last hit</th><th>Outcome</th><th>Server note</th></tr>" + erows + "</table>"
                  + (f"<p style='color:#888;'>The newest {CONDUCT_LIST_MAX} are shown - narrow the period, the arena or the pilot for the rest.</p>" if more else ''))
    popts = ''.join(f"<option value='{k}'{' selected' if k == days else ''}>{v}</option>" for k, v in CONDUCT_PERIODS)
    ropts = "<option value='all'>All arenas</option>" + ''.join(
        f"<option value='{rid}'{' selected' if str(rid) == room else ''}>{arena(rid)}</option>" for rid in rooms_seen if rid)
    only = (f"<p>Only <strong>{hesc(pilot)}</strong> is shown - <a href='/admin/conduct?{base}'>show everybody</a>.</p>" if pilot else '')
    css = ("<style>.container { max-width: 1320px; } .cdw { overflow-x:auto; } .cdw th, .cdw td { padding:6px 9px; font-size:0.92em; } "
           ".cdw th { cursor:default; vertical-align:bottom; }</style>")
    return f"""
        {css}
        <div class="nav"><a href="/admin">&larr; Back to Administration</a></div>
        <h1>Conduct log <span style="font-size:0.5em; color:#b02a37; vertical-align:middle;">staff only</span></h1>
        <form method="GET" action="/admin/conduct" style="margin-bottom:12px;">
          <select name="days" style="padding:6px;">{popts}</select>
          <select name="room" style="padding:6px;">{ropts}</select>
          <input type="text" name="pilot" value="{hesc(pilot, quote=True)}" placeholder="pilot (exact name)" style="width:180px; padding:6px; display:inline-block;">
          <label style="display:inline-block; margin:0 10px;"><input type="checkbox" name="all" value="1"{' checked' if show_all else ''} style="width:auto;">
            list Esc exits from undamaged planes too</label>
          <button type="submit" style="width:auto; padding:6px 14px;">Show</button>
        </form>
        {only}
        <div class="card">
          <p style="margin-top:0;">What the game server writes down. <strong>Pilots never see this page, and nothing on it
          changes a score</strong> - it records what the scoring already saw. {n_all} event(s) on record in all.</p>
          <ul style="color:#555; max-width:1000px;">
            <li><strong>Esc in flight</strong> - the pilot pressed Esc and left a plane that was moving (in the air, or
              rolling fast). <em>Damaged</em> = another pilot had hit that plane. With damage over the game's own limit the
              client reports the plane as destroyed and the last hitter gets the kill (<em>loss booked</em>); under the
              limit it is a clean exit and the hitter gets nothing (<em>got away</em>, the red rows).</li>
            <li><strong>Game closed in the air</strong> - his client shut its connection down while he was flying.
              <strong>Connection lost in the air</strong> - his client went silent (a crash to desktop, the network, a
              killed process). The server books both as a lost plane and pilot already. It cannot tell a crash from a
              pulled cable: judge a pattern (damaged, hit seconds before, again and again), not one row.</li>
            <li><strong>Chute kill</strong> - he shot a pilot under his parachute. The row is the shooter's.</li>
          </ul>
        </div>
        <h2>Per pilot</h2>
        <div class="cdw">{stable}</div>
        <h2>Events</h2>
        <div class="cdw">{etable}</div>"""

# 2026-12-14 (b): ADDRESSES OF ACCOUNTS - staff only (Alon: 'a new tool that will allow us to associate an ip address with
# accounts/players. we have had multiple instances of players creating accounts and posing as new pilots').
# Table account_ips, one row per (account, address): first_seen, last_seen, game_n (game logins, written by the game server
# v968f13d), log_n (game logins found in the old run logs by fa_ip_backfill.py), web_n (logins to this website) and reg_at
# (the account was registered on this website from there). This file writes web_n / reg_at and draws /admin/ips.
# An address is not a person - the page says who was seen where, the staff judge.
IPS_DDL = ("CREATE TABLE IF NOT EXISTS account_ips (account TEXT NOT NULL, ip TEXT NOT NULL, first_seen REAL NOT NULL, "
           "last_seen REAL NOT NULL, game_n INTEGER DEFAULT 0, web_n INTEGER DEFAULT 0, reg_at REAL, log_n INTEGER DEFAULT 0, "
           "PRIMARY KEY (account, ip))",
           "CREATE INDEX IF NOT EXISTS idx_account_ips_ip ON account_ips(ip)",
           "CREATE TABLE IF NOT EXISTS account_ips_meta (k TEXT PRIMARY KEY, v TEXT)")     # the same three in server.py and the tool
IPS_PERIODS = (('7', 'the last 7 days'), ('14', 'the last 14 days'), ('30', 'the last 30 days'), ('90', 'the last 90 days'))
IPS_BUSY = 5                 # an address with this many accounts is most likely a shared exit (carrier, VPN, cafe)
IPS_LIST_MAX = 200
_IPS_JOB = {'p': None, 'at': 0.0, 'msg': ''}
_IPS_INFO = {}

def ip_web_note(handler, account, kind):
    """Write down the address of a website registration (kind 'reg') or login (kind 'web'). Never raises."""
    try:
        ip = _auth_client_ip(handler)
        if not account or not ip:
            return False
        now = time.time()
        conn = sqlite3.connect(SRV['db_path'], timeout=3)
        try:
            for d in IPS_DDL:
                conn.execute(d)
            conn.execute(
                "INSERT INTO account_ips (account, ip, first_seen, last_seen, web_n, reg_at) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(account, ip) DO UPDATE SET web_n = COALESCE(web_n, 0) + excluded.web_n, "
                "last_seen = MAX(last_seen, excluded.last_seen), reg_at = COALESCE(reg_at, excluded.reg_at)",
                (str(account), ip, now, now, 0 if kind == 'reg' else 1, now if kind == 'reg' else None))
            conn.commit()
        finally:
            conn.close()
        return True
    except Exception as e:
        try:
            SRV['log']('WEB', f'the address of {account!r} was not recorded: {e}')
        except Exception:
            pass
        return False

def _ip_info(ip):
    """(local, network): local = loopback / private / link-local; network = the address without its last number
    ('84.110.20.*'; for IPv6 the /64) or None."""
    hit = _IPS_INFO.get(ip)
    if hit is not None:
        return hit
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
        if a.is_loopback or a.is_private or a.is_link_local:
            out = (True, None)
        elif a.version == 4:
            out = (False, ip.rsplit('.', 1)[0] + '.*')
        else:
            out = (False, str(ipaddress.ip_network(f'{ip}/64', strict=False).network_address) + '/64')
    except Exception:
        out = (False, None)
    if len(_IPS_INFO) > 20000:
        _IPS_INFO.clear()
    _IPS_INFO[ip] = out
    return out

def ips_backfill_start():
    """Start fa_ip_backfill.py as its own process (never inside the game server). Returns (started, text)."""
    here = os.path.dirname(os.path.abspath(__file__))
    tool = os.path.join(here, 'fa_ip_backfill.py')
    p = _IPS_JOB.get('p')
    if p is not None and p.poll() is None:
        _IPS_JOB['msg'] = 'It is already running.'
        return False, _IPS_JOB['msg']
    if not os.path.isfile(tool):
        _IPS_JOB['msg'] = 'fa_ip_backfill.py is not in the server folder - copy it beside server.py.'
        return False, _IPS_JOB['msg']
    kw = {}
    if os.name == 'nt':
        kw['creationflags'] = 0x00004000 | 0x08000000       # below normal priority, no console window
    try:
        _IPS_JOB['p'] = subprocess.Popen(
            [sys.executable, tool, '--db', SRV['db_path'], '--logs', SRV.get('log_dir') or os.path.join(here, 'logs')],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=here, **kw)
    except Exception as e:
        _IPS_JOB['msg'] = f'It could not be started: {e}'
        return False, _IPS_JOB['msg']
    _IPS_JOB['at'] = time.time(); _IPS_JOB['msg'] = ''
    return True, 'started'

def ips_page(q):
    """The page /admin/ips as HTML. q = the parsed query string: q (free text), acct, ip, days, local."""
    text = (q.get('q', [''])[0] or '').strip()[:80]
    acct = (q.get('acct', [''])[0] or '').strip()[:80]
    ipq = (q.get('ip', [''])[0] or '').strip()[:60]
    days = (q.get('days', ['14'])[0] or '14')
    if days not in [k for k, _ in IPS_PERIODS]:
        days = '14'
    local = q.get('local', ['0'])[0] == '1'
    now = time.time()
    rows = []; pilots = {}; exists = set(); meta = {}; has = False
    conn = sqlite3.connect(SRV['db_path'])
    try:
        has = bool(_table_cols(conn, 'account_ips'))
        if has:
            rows = conn.execute("SELECT account, ip, first_seen, last_seen, COALESCE(game_n, 0) + COALESCE(log_n, 0), "
                                "COALESCE(web_n, 0), reg_at FROM account_ips").fetchall()
            try:
                meta = {str(k): str(v) for k, v in conn.execute("SELECT k, v FROM account_ips_meta").fetchall()}
            except Exception:
                meta = {}
        try:
            for pn, an in conn.execute("SELECT pilot_name, account_name FROM pilots ORDER BY score DESC, pilot_name").fetchall():
                pilots.setdefault(str(an), []).append(str(pn))
        except Exception:
            pilots = {}
        try:
            exists = {str(r[0]) for r in conn.execute("SELECT account_name FROM accounts").fetchall()}
        except Exception:
            exists = set()
    finally:
        conn.close()
    by_acct = {}; by_ip = {}; by_net = {}
    for r in rows:
        a = str(r[0]); ip = str(r[1])
        by_acct.setdefault(a, []).append(r)
        by_ip.setdefault(ip, []).append(r)
        loc, net = _ip_info(ip)
        if net:
            by_net.setdefault(net, {}).setdefault(a, set()).add(ip)
    n_local = sum(1 for ip in by_ip if _ip_info(ip)[0])
    lq = '&local=1' if local else ''
    def usable(ip):
        return local or not _ip_info(ip)[0]
    def when(ts, short=False):
        if not ts:
            return '-'
        return time.strftime('%Y-%m-%d' if short else '%Y-%m-%d %H:%M', time.gmtime(float(ts)))
    def aurl(a):
        return hesc(f"/admin/ips?acct={urllib.parse.quote(a, safe='')}{lq}", quote=True)
    def iurl(ip):
        return hesc(f"/admin/ips?ip={urllib.parse.quote(ip, safe='')}{lq}", quote=True)
    def pil(a):
        ps = pilots.get(a) or []
        if not ps:
            return ("<small style='color:#999;'> (no pilot)</small>" if a in exists
                    else "<small style='color:#999;'> (not in the database now)</small>")
        more = f' +{len(ps) - 4}' if len(ps) > 4 else ''
        return "<small style='color:#666;'> (" + hesc(', '.join(ps[:4])) + more + ")</small>"
    def alink(a, with_pilots=True):
        return f"<a href='{aurl(a)}'>{hesc(a)}</a>" + (pil(a) if with_pilots else '')
    def itag(ip):
        loc, _ = _ip_info(ip)
        n = len(by_ip.get(ip, ()))
        t = ''
        if loc:
            t += " <small style='color:#999;'>local network</small>"
        if n >= IPS_BUSY:
            t += f" <small style='color:#b8860b;'>{n} accounts - likely a shared exit</small>"
        return t
    def ilink(ip):
        return f"<a href='{iurl(ip)}' style='font-family:monospace;'>{hesc(ip)}</a>" + itag(ip)
    def linked(a):
        """(same address {other: [ips]}, same network only {other: [nets]}) for account a."""
        strong = {}; weak = {}
        mine = {str(r[1]) for r in by_acct.get(a, ())}
        for ip in mine:
            if not usable(ip):
                continue
            for r in by_ip.get(ip, ()):
                o = str(r[0])
                if o != a:
                    strong.setdefault(o, []).append(ip)
        for ip in mine:
            net = _ip_info(ip)[1]
            if not net:
                continue
            for o in by_net.get(net, {}):
                if o != a and o not in strong:
                    weak.setdefault(o, set()).add(net)
        return strong, {o: sorted(v) for o, v in weak.items()}
    def num(v):
        v = int(v or 0)
        return f"<td style='text-align:right;'>{v}</td>" if v else "<td style='text-align:right; color:#bbb;'>&middot;</td>"

    # --- what is asked for ---
    note = ''
    mode = 'home'
    if text and not acct and not ipq:
        import ipaddress
        try:
            ipaddress.ip_address(text[7:] if text.lower().startswith('::ffff:') else text)
            ipq = text[7:] if text.lower().startswith('::ffff:') else text
        except ValueError:
            low = text.lower()
            a_hit = [a for a in set(by_acct) | exists if a.lower() == low]
            p_hit = [(pn, an) for an, ps in pilots.items() for pn in ps if pn.lower() == low]
            if a_hit:
                acct = a_hit[0]
            elif len(p_hit) == 1:
                acct = p_hit[0][1]
                note = f"<p>Pilot <strong>{hesc(p_hit[0][0])}</strong> belongs to the account <strong>{hesc(acct)}</strong>.</p>"
            else:
                mode = 'find'
    if acct:
        mode = 'acct'
    elif ipq:
        mode = 'ip'

    body = ''
    if not has:
        body = ("<div class='card'><p style='margin:0; color:#888;'>Nothing recorded yet. The table is made by the first game login "
                "on a game server v968f13d or newer, by the first website login, or by reading the old logs (below).</p></div>")
    elif mode == 'find':
        low = text.lower()
        if re.fullmatch(r'[0-9a-fA-F.:*]+', text) and any(ch in text for ch in '.:'):
            pre = text.rstrip('*')
            hits = sorted((ip for ip in by_ip if ip.startswith(pre)), key=lambda ip: -max(float(r[3] or 0) for r in by_ip[ip]))
            trs = ''.join(f"<tr><td>{ilink(ip)}</td><td>{', '.join(alink(str(r[0])) for r in sorted(by_ip[ip], key=lambda r: -float(r[3] or 0)))}</td>"
                          f"<td style='white-space:nowrap;'>{when(max(float(r[3] or 0) for r in by_ip[ip]))}</td></tr>" for ip in hits[:IPS_LIST_MAX])
            body = (f"<h2>Addresses that begin with {hesc(pre)}</h2>"
                    + ("<table><tr><th>Address</th><th>Accounts</th><th>Last seen (UTC)</th></tr>" + trs + "</table>" if hits
                       else "<p style='color:#888;'>None on record.</p>"))
        else:
            accs = sorted({a for a in set(by_acct) | exists if low in a.lower()}
                          | {an for an, ps in pilots.items() for pn in ps if low in pn.lower()}, key=str.lower)
            trs = ''.join(f"<tr><td>{alink(a)}</td><td style='text-align:right;'>{len(by_acct.get(a, ()))}</td></tr>" for a in accs[:IPS_LIST_MAX])
            body = (f"<h2>Accounts and pilots with &quot;{hesc(text)}&quot; in the name</h2>"
                    + ("<table style='max-width:760px;'><tr><th>Account (pilots)</th><th style='text-align:right;'>Addresses on record</th></tr>" + trs + "</table>" if accs
                       else "<p style='color:#888;'>No account and no pilot of that name.</p>"))
    elif mode == 'acct':
        mine = sorted(by_acct.get(acct, ()), key=lambda r: -float(r[3] or 0))
        strong, weak = linked(acct)
        reg = [r for r in mine if r[6]]
        head = (f"<h2>Account {hesc(acct)}{pil(acct)}</h2>" + note)
        if not mine:
            body = head + ("<p style='color:#888;'>No address on record for this account"
                           + ('' if acct in exists else ', and no account of that name in the database') + ".</p>")
        else:
            if strong:
                s_html = ("<p style='margin:0 0 6px 0;'><strong style='color:#b02a37;'>Seen on the same address as:</strong> "
                          + ', '.join(f"{alink(o)} <small>({len(set(ips))} address{'es' if len(set(ips)) != 1 else ''} in common)</small>"
                                      for o, ips in sorted(strong.items(), key=lambda kv: (-len(set(kv[1])), kv[0].lower()))) + "</p>")
            else:
                s_html = "<p style='margin:0 0 6px 0;'>No other account has been seen on any of its addresses.</p>"
            w_html = ''
            if weak:
                w_html = ("<p style='margin:0; color:#666;'>Same network only (the address differs in its last number - a weak hint, "
                          "the same provider in the same town gives this): "
                          + ', '.join(alink(o) for o in sorted(weak, key=str.lower)[:40]) + "</p>")
            first = min(float(r[2] or 0) for r in mine)
            r_html = (f" Registered on the website {when(reg[0][6])} UTC from {ilink(str(reg[0][1]))}." if reg else '')
            trs = ''
            for r in mine:
                ip = str(r[1])
                others = [o for o in sorted(by_ip.get(ip, ()), key=lambda x: -float(x[3] or 0)) if str(o[0]) != acct]
                if not usable(ip) and others:
                    ocell = f"<small style='color:#999;'>{len(others)} other(s) - local addresses are left out, tick the box above</small>"
                else:
                    ocell = ', '.join(f"{alink(str(o[0]))} <small style='color:#666;'>last {when(o[3], True)}</small>" for o in others[:30]) \
                            or "<span style='color:#bbb;'>&middot;</span>"
                style = " style='background:#fdecea;'" if (others and usable(ip)) else ''
                trs += (f"<tr{style}><td style='white-space:nowrap;'>{ilink(ip)}</td><td style='white-space:nowrap;'>{when(r[2])}</td>"
                        f"<td style='white-space:nowrap;'>{when(r[3])}</td>" + num(r[4]) + num(r[5])
                        + f"<td>{'yes' if r[6] else ''}</td><td>{ocell}</td></tr>")
            body = (head + f"<div class='card'>{s_html}{w_html}</div>"
                    f"<p style='color:#555;'>First seen {when(first)} UTC, {len(mine)} address(es) on record.{r_html}</p>"
                    "<div class='cdw'><table><tr><th>Address</th><th>First seen (UTC)</th><th>Last seen (UTC)</th>"
                    "<th style='text-align:right;'>Game logins</th><th style='text-align:right;'>Website logins</th>"
                    "<th>Registered from here</th><th>Other accounts on this address</th></tr>" + trs + "</table></div>")
    elif mode == 'ip':
        there = sorted(by_ip.get(ipq, ()), key=lambda r: -float(r[3] or 0))
        loc, net = _ip_info(ipq)
        head = f"<h2>Address <span style='font-family:monospace;'>{hesc(ipq)}</span>{itag(ipq)}</h2>"
        if not there:
            body = head + "<p style='color:#888;'>No account has been seen on this address.</p>"
        else:
            trs = ''.join(f"<tr><td>{alink(str(r[0]))}</td><td style='white-space:nowrap;'>{when(r[2])}</td>"
                          f"<td style='white-space:nowrap;'>{when(r[3])}</td>" + num(r[4]) + num(r[5]) + f"<td>{'yes' if r[6] else ''}</td></tr>"
                          for r in there)
            body = (head + f"<p style='color:#555;'>{len(there)} account(s) seen here.</p>"
                    "<div class='cdw'><table><tr><th>Account (pilots)</th><th>First seen (UTC)</th><th>Last seen (UTC)</th>"
                    "<th style='text-align:right;'>Game logins</th><th style='text-align:right;'>Website logins</th>"
                    "<th>Registered from here</th></tr>" + trs + "</table></div>")
        if net:
            near = {}
            for a, ips in by_net.get(net, {}).items():
                for ip in ips:
                    if ip != ipq:
                        near.setdefault(ip, []).append(a)
            if near:
                trs = ''.join(f"<tr><td>{ilink(ip)}</td><td>{', '.join(alink(a) for a in sorted(near[ip], key=str.lower))}</td></tr>"
                              for ip in sorted(near)[:IPS_LIST_MAX])
                body += (f"<h3>Same network ({hesc(net)}) - a weak hint</h3>"
                         "<table style='max-width:900px;'><tr><th>Address</th><th>Accounts</th></tr>" + trs + "</table>")
    else:
        # the front view: new accounts and what they share, then every shared address
        since = now - int(days) * 86400
        firsts = {a: min(float(r[2] or 0) for r in rs) for a, rs in by_acct.items()}
        begin = min(firsts.values()) if firsts else 0
        new = sorted((a for a, t in firsts.items() if t >= since), key=lambda a: -firsts[a])
        trs = ''
        n_match = 0
        for a in new[:IPS_LIST_MAX]:
            strong, weak = linked(a)
            reg = [r for r in by_acct[a] if r[6]]
            n_match += 1 if strong else 0
            scell = ', '.join(alink(o) for o in sorted(strong, key=lambda o: (-len(set(strong[o])), o.lower()))[:12]) \
                    or "<span style='color:#bbb;'>&middot;</span>"
            wcell = ', '.join(alink(o, False) for o in sorted(weak, key=str.lower)[:12]) or "<span style='color:#bbb;'>&middot;</span>"
            rstyle = " style='background:#fdecea;'" if strong else ''
            trs += (f"<tr{rstyle}><td>{alink(a)}</td>"
                    f"<td style='white-space:nowrap;'>{when(firsts[a])}</td>"
                    f"<td style='white-space:nowrap;'>{(when(reg[0][6], True) + ' from ' + ilink(str(reg[0][1]))) if reg else ''}</td>"
                    f"<td style='text-align:right;'>{len(by_acct[a])}</td><td>{scell}</td><td style='color:#666;'>{wcell}</td></tr>")
        popts = ''.join(f"<option value='{k}'{' selected' if k == days else ''}>{v}</option>" for k, v in IPS_PERIODS)
        new_html = (f"<h2 id='new'>New accounts <span style='font-size:0.6em; font-weight:normal; color:#666;'>first seen in "
                    f"<form method='GET' action='/admin/ips' style='display:inline;'><select name='days' style='padding:3px;' "
                    f"onchange='this.form.submit()'>{popts}</select>{'<input type=hidden name=local value=1>' if local else ''}</form></span></h2>")
        if not new:
            new_html += "<p style='color:#888;'>No account was first seen in this period.</p>"
        else:
            new_html += (f"<p style='color:#555;'>{len(new)} account(s), {n_match} of them on an address another account has used "
                         f"(the red rows). The records begin {when(begin)} UTC - an account first seen right then may be older than it looks.</p>"
                         "<div class='cdw'><table><tr><th>Account (pilots)</th><th>First seen (UTC)</th><th>Registered on the website</th>"
                         "<th style='text-align:right;'>Addresses</th><th>Same address as</th><th>Same network only (weak)</th></tr>"
                         + trs + "</table></div>")
        shared = sorted((ip for ip, rs in by_ip.items() if len(rs) >= 2 and usable(ip)),
                        key=lambda ip: -max(float(r[3] or 0) for r in by_ip[ip]))
        trs = ''
        for ip in shared[:IPS_LIST_MAX]:
            rs = sorted(by_ip[ip], key=lambda r: -float(r[3] or 0))
            trs += (f"<tr><td style='white-space:nowrap;'>{ilink(ip)}</td><td style='text-align:right;'>{len(rs)}</td><td>"
                    + ', '.join(f"{alink(str(r[0]))} <small style='color:#666;'>last {when(r[3], True)}</small>" for r in rs[:30])
                    + f"</td><td style='white-space:nowrap;'>{when(rs[0][3])}</td></tr>")
        sh_html = "<h2 id='shared'>Addresses used by more than one account</h2>"
        sh_html += ("<div class='cdw'><table><tr><th>Address</th><th style='text-align:right;'>Accounts</th><th>Who</th>"
                    "<th>Last seen (UTC)</th></tr>" + trs + "</table></div>"
                    + (f"<p style='color:#888;'>The {IPS_LIST_MAX} most recent are shown.</p>" if len(shared) > IPS_LIST_MAX else '')
                    if shared else "<p style='color:#888;'>None - every address on record has one account.</p>")
        body = new_html + sh_html

    # --- the old logs ---
    job = _IPS_JOB.get('p')
    running = (job is not None and job.poll() is None) or ('backfill_running' in meta and now - float(meta.get('backfill_running') or 0) < 1800)
    rep_html = ''
    try:
        rep = json.loads(meta.get('backfill_report') or 'null')
    except Exception:
        rep = None
    if rep:
        rep_html = (f"<p style='margin:6px 0;'>Last read {when(rep.get('at'))} UTC: {int(rep.get('files') or 0)} run log(s) in {rep.get('secs')} s, "
                    f"{int(rep.get('kept') or 0)} game login(s) of {int(rep.get('accounts') or 0)} account(s) from {int(rep.get('ips') or 0)} "
                    f"address(es), {when(rep.get('from'))} to {when(rep.get('to'))}."
                    + (f" {int(rep.get('no_addr') or 0)} older login line(s) carry no address (before v968f6l)." if rep.get('no_addr') else '')
                    + (f" <strong style='color:#b02a37;'>Error: {hesc(str(rep.get('error')))}</strong>" if rep.get('error') else '') + "</p>")
    if running:
        btn = "<p style='margin:6px 0;'><strong>Reading the logs now</strong> - load this page again in a minute.</p>"
    else:
        btn = ("<form method='POST' action='/admin/ips_backfill' style='margin:6px 0;'>"
               "<button type='submit' style='width:auto; padding:6px 14px;'>Read the old run logs now</button></form>"
               + (f"<p style='margin:6px 0; color:#b02a37;'>{hesc(_IPS_JOB.get('msg') or '')}</p>" if (_IPS_JOB.get('msg') and q.get('bf', [''])[0] == '0') else ''))
    hist = (f"<div class='card' id='history' style='margin-top:22px;'><h3 style='margin-top:0;'>History from the old logs</h3>"
            "<p style='margin:6px 0; color:#555;'>The game server has written the address of every game login into its run logs since "
            "v968f6l (the end of October). This reads those lines into the table, as its own process beside the server "
            "(<code>fa_ip_backfill.py</code>) - it can be run again at any time, nothing is counted twice.</p>"
            + rep_html + btn + "</div>")
    lbox = (f"<label style='display:inline-block; margin:0 10px;'><input type='checkbox' name='local' value='1'{' checked' if local else ''} "
            "style='width:auto;'> match on local-network addresses too (127.x, 10.x, 192.168.x)</label>")
    lnote = (f"<p style='color:#b8860b;'>{n_local} of the {len(by_ip)} addresses on record are local-network ones and are left out of "
             "the matching - tick the box to use them.</p>" if (n_local and not local) else '')
    back = ("<p><a href='/admin/ips" + ('?local=1' if local else '') + "'>&larr; all new accounts and shared addresses</a></p>" if mode != 'home' else '')
    css = ("<style>.container { max-width: 1320px; } .cdw { overflow-x:auto; } .cdw th, .cdw td { padding:6px 9px; font-size:0.92em; } "
           ".cdw th { cursor:default; vertical-align:bottom; }</style>")
    return f"""
        {css}
        <div class="nav"><a href="/admin">&larr; Back to Administration</a></div>
        <h1>Addresses of accounts <span style="font-size:0.5em; color:#b02a37; vertical-align:middle;">staff only</span></h1>
        <form method="GET" action="/admin/ips" style="margin-bottom:12px;">
          <input type="text" name="q" value="{hesc(text, quote=True)}" placeholder="account, pilot or address (or its beginning: 84.110.)" style="width:340px; padding:6px; display:inline-block;">
          {lbox}
          <button type="submit" style="width:auto; padding:6px 14px;">Look up</button>
        </form>
        <div class="card">
          <p style="margin:0;">Every address an account has logged in from - to the game and to this website - and the address
          it was registered from. <strong>Pilots never see this page.</strong> {len(by_acct)} account(s) and {len(by_ip)} address(es) on record.
          An address is a hint, not proof: one household, one mobile carrier or one VPN puts several people behind the same
          address, and one player's home address changes over the weeks. Look for the pattern - a new account on the address
          a known account used days before - not for one row.</p>
        </div>
        {lnote}{back}
        {body}
        {hist}"""

# 2026-12-14: the ranks by index, as the game server numbers them (RANK_NAMES_2004) - for the 'Hot guns by rank' box
RANK_GUNS_NAMES = ('Cadet', 'Sergeant', 'Second Lieutenant', 'First Lieutenant', 'Captain', 'Major', 'Lieutenant Colonel', 'Colonel',
                   'Brigadier General', 'Major General', 'Lieutenant General', 'General', 'Field Marshal')

def _rename_everywhere(conn, refs, old, new):
    """Apply a rename across every (table, column) that exists in this DB. Returns a report."""
    done = []
    for table, col in refs:
        try:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
            if not cols or col not in cols:
                continue
            cur = conn.execute(f"UPDATE {table} SET {col}=? WHERE {col}=?", (new, old))
            if cur.rowcount:
                done.append(f'{table}.{col}x{cur.rowcount}')
        except Exception as e:
            done.append(f'{table}.{col}:ERR({e})')
    return done

# --- v321: LOG FILE ACCESS -----------------------------------------------------
# Serving files off disk over HTTP is the one genuinely dangerous thing this admin panel
# does, so the path handling is deliberately paranoid. A request only ever supplies a BARE
# FILENAME; the directory comes from the server, never from the client.
#
# Four independent checks, any one of which is sufficient on its own:
#   1. basename(name) == name  -> kills 'a/b', 'a\b', and anything with a separator
#   2. reject ':' and NUL      -> kills Windows drive-relative paths ('C:..\x') and NTFS
#                                 alternate data streams ('server.log:hidden')
#   3. extension allowlist     -> only .log / .log.<n> / .txt / .err are downloadable
#   4. realpath containment    -> resolves symlinks/junctions and proves the final path is
#                                 genuinely inside the logs directory
# Plus: it must exist and be a regular file (never a directory or device node).
LOG_NAME_OK = re.compile(r'^[A-Za-z0-9._-]+$')
LOG_EXT_OK  = re.compile(r'\.(log(\.\d+)?|txt|err|csv)$', re.IGNORECASE)   # v968f8t: lagperf_YYYYMMDD.csv

def _log_dir():
    d = SRV.get('log_dir')
    return d if d and os.path.isdir(d) else None

def _safe_log_path(name):
    """Map a client-supplied filename to an absolute path inside the logs dir, or None."""
    d = _log_dir()
    if not d or not name:
        return None
    if '\x00' in name or ':' in name:
        return None
    if os.path.basename(name) != name:          # any separator, '.' or '..'
        return None
    if name in ('.', '..') or not LOG_NAME_OK.match(name):
        return None
    if not LOG_EXT_OK.search(name):
        return None
    full = os.path.realpath(os.path.join(d, name))
    root = os.path.realpath(d)
    try:
        if os.path.commonpath([root, full]) != root:
            return None
    except ValueError:                          # different drives on Windows
        return None
    if not os.path.isfile(full):
        return None
    return full

def _stall_dir():
    # v418f5: logs/flightrec - the STALL-WATCH flight-recorder dumps. Kept as its own root
    # (never reachable through _safe_log_path) so the v321 guarantee still holds exactly:
    # each download root is one flat directory, bare filenames only, zero traversal surface.
    d = _log_dir()
    if not d:
        return None
    fr = os.path.join(d, 'flightrec')
    return fr if os.path.isdir(fr) else None

def _safe_stall_path(name):
    """v418f5: _safe_log_path with the root swapped to logs/flightrec/. Same four
    independent checks; dump names are pre-sanitized by the recorder to [A-Za-z0-9_.-]
    (<pilot>_<ts>.log) so every legitimate dump passes and nothing else does."""
    d = _stall_dir()
    if not d or not name:
        return None
    if '\x00' in name or ':' in name:
        return None
    if os.path.basename(name) != name:
        return None
    if name in ('.', '..') or not LOG_NAME_OK.match(name):
        return None
    if not LOG_EXT_OK.search(name):
        return None
    full = os.path.realpath(os.path.join(d, name))
    root = os.path.realpath(d)
    try:
        if os.path.commonpath([root, full]) != root:
            return None
    except ValueError:
        return None
    if not os.path.isfile(full):
        return None
    return full

def _list_stall_files():
    """v418f5: [{name,size,mtime}] for logs/flightrec/, newest first - filtered through
    _safe_stall_path exactly as the run-log list is through _safe_log_path."""
    d = _stall_dir()
    if not d:
        return []
    out = []
    try:
        for nm in os.listdir(d):
            p = _safe_stall_path(nm)
            if not p:
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.append({'name': nm, 'size': st.st_size, 'mtime': st.st_mtime})
    except OSError as e:
        SRV['log']('WEB', f'stall listing failed: {e!r}')
        return []
    out.sort(key=lambda r: r['mtime'], reverse=True)
    return out

def _list_log_files():
    """[{name,size,mtime}] for every downloadable file in the logs dir, newest first.
    Sub-directories (e.g. flightrec/) are intentionally NOT traversed - one flat directory
    keeps the traversal surface at exactly zero."""
    d = _log_dir()
    if not d:
        return []
    out = []
    try:
        for nm in os.listdir(d):
            # Filter with the SAME function that guards the download, so the list can never
            # show an entry that would then 404 - e.g. a symlink/junction pointing outside
            # the logs dir passes the name checks but fails realpath containment.
            p = _safe_log_path(nm)
            if not p:
                continue
            try:
                st = os.stat(p)
            except OSError:
                continue
            out.append({'name': nm, 'size': st.st_size, 'mtime': st.st_mtime})
    except OSError as e:
        SRV['log']('WEB', f'log listing failed: {e!r}')
        return []
    out.sort(key=lambda r: r['mtime'], reverse=True)
    return out

def _scoring_ref():
    """v404f5: the game server's live scoring tables (ranks/planes/AI/events), or None if the
    server build predates the injection. A callable so the page always reflects the constants
    actually in force, never a stale copy."""
    fn = SRV.get('scoring_ref')
    if not fn:
        return None
    try:
        return fn() or None
    except Exception:
        return None

def _rank_name_for_score(ref, score):
    """Map a career score to its rank name using the injected ladder; '' if unavailable."""
    try:
        name = ''
        for r in ref['ranks']:
            if score >= r['lo']:
                name = r['name']
        return name
    except Exception:
        return ''

# =============================================================================
# 2026-09-30: /auth - login API for the game WEBSITE / forum (a separate site).
#   The website checks a player's login against THIS server's accounts table and gets back an
#   authorization token plus the pilots on that account. Nothing here touches the admin panel:
#   the token is NOT a 'session' cookie and opens no /admin or dashboard page.
#
#   POST /auth      Content-Type: application/json
#                   {"account_name": "...", "password": "..."}
#     200 {"ok": true, "account": "...", "is_admin": false,
#          "authorization": {"type": "Bearer", "token": "...", "expires_in": 43200,
#                            "expires_at": 1790000000},
#          "pilots": [{"pilot_name", "rank", "squadron", "score", "bomber_score",
#                      "total_score", "kills", "deaths", "slot"}, ...]}
#     401 {"ok": false, "error": "invalid_credentials"}   (same answer for 'no such account',
#                                                          'no web password' and 'wrong password')
#   GET /auth       Authorization: Bearer <token>
#     200 the same body without a new token (pilots re-read from the DB) / 401 invalid_token
#   OPTIONS /auth   CORS preflight for a browser calling from an approved site.
#
#   WHO MAY CALL (fail-closed: no auth_domains.txt, or an empty one = the endpoint answers 403):
#     auth_domains.txt next to this file, one entry per line, '#' comments. An entry is a host
#     name (forum.example.com), a wildcard (*.example.com = any sub-domain, not the bare
#     domain) or a literal IP. The file is re-read when it changes - no restart needed.
#       * a request WITH an Origin header (a browser): the Origin's host must be listed and
#         the scheme must be https (http is accepted for localhost / 127.0.0.1 only). The
#         reply then carries Access-Control-Allow-Origin for exactly that origin.
#       * a request WITHOUT Origin (the website's own backend): the caller's IP must be a
#         listed IP or one of the addresses a listed host name resolves to (cached 5 min).
#     Origin is a BROWSER rule: it stops other websites' pages from using the endpoint, but a
#     script can type any Origin it likes. What actually stops password guessing is the limiter
#     below, and - for a backend-only integration - the optional shared key:
#     auth_api_key.txt (>=32 chars, keep it out of git). When that file exists every POST/GET
#     must also send 'X-Auth-Key: <key>'. Do not use the key from browser JavaScript.
#
#   CREDENTIALS IN TRANSIT: JSON body only (never the URL - URLs end up in logs), refused over
#   plain HTTP unless the caller is loopback, body capped at 4 KB, never logged.
#   LIMITER: 8 failed logins per account and (browser path) 30 per IP in 10 minutes -> 429
#   with Retry-After. The per-IP bucket is skipped on the backend path, where every player's
#   login arrives from the website's one address.
#   TOKENS live in memory (12 h): a process restart logs website users out, nothing else.
# =============================================================================
AUTH_DOMAINS_FILE  = os.path.join(_WEB_DIR, 'auth_domains.txt')
AUTH_KEY_FILE      = os.path.join(_WEB_DIR, 'auth_api_key.txt')
AUTH_TOKEN_TTL_S   = 12 * 3600
AUTH_MAX_BODY      = 4096
AUTH_FAIL_WINDOW_S = 600
AUTH_FAIL_MAX_ACCT = 8
AUTH_FAIL_MAX_IP   = 30
AUTH_DNS_TTL_S     = 300
AUTH_REQUIRE_TLS   = True

_AUTH_LOCK   = threading.Lock()
_AUTH_CFG    = {'loaded': False, 'mtime': None, 'hosts': frozenset(), 'wild': (),
                'key_mtime': None, 'key': None}
_AUTH_DNS    = {}     # host -> (expires, {ip, ...})
_AUTH_TOKENS = {}     # token -> (account_name, expires)
_AUTH_FAILS  = {}     # ('acct'|'ip', value) -> [failure timestamps]
_AUTH_QUIET  = {}     # (ip, why) -> last time a denial was logged

def _auth_config():
    """-> (hosts frozenset, wildcard suffixes tuple, api key or None). Both files are re-read
    whenever their mtime changes, so the allowlist can be edited on a live server."""
    def _mt(p):
        try:
            return os.path.getmtime(p)
        except OSError:
            return None
    dm, km = _mt(AUTH_DOMAINS_FILE), _mt(AUTH_KEY_FILE)
    with _AUTH_LOCK:
        c = _AUTH_CFG
        if not c['loaded'] or dm != c['mtime']:
            hosts, wild = set(), []
            if dm is not None:
                try:
                    with open(AUTH_DOMAINS_FILE, encoding='utf-8') as f:
                        for line in f:
                            e = line.split('#', 1)[0].strip().lower()
                            if not e:
                                continue
                            if '://' in e:                  # tolerate a pasted URL
                                e = e.split('://', 1)[1]
                            e = e.split('/', 1)[0].rstrip('.')
                            if e.count(':') == 1:           # host:port (leave IPv6 literals alone)
                                e = e.split(':', 1)[0]
                            if e.startswith('*.') and len(e) > 2:
                                wild.append(e[1:])          # '.example.com'
                            elif e and '*' not in e:
                                hosts.add(e)
                except (OSError, UnicodeDecodeError):
                    hosts, wild = set(), []
            c['hosts'], c['wild'], c['mtime'] = frozenset(hosts), tuple(wild), dm
            _AUTH_DNS.clear()
        if not c['loaded'] or km != c['key_mtime']:
            key = None
            if km is not None:
                try:
                    with open(AUTH_KEY_FILE, encoding='ascii') as f:
                        key = f.read().strip()
                except (OSError, UnicodeDecodeError):
                    key = None
                if key is not None and len(key) < 32:
                    key = ''            # file present but unusable: '' can never match = locked
            c['key'], c['key_mtime'] = key, km
        c['loaded'] = True
        return c['hosts'], c['wild'], c['key']

def _auth_client_ip(handler):
    ip = handler.client_address[0]
    return ip[7:] if ip.startswith('::ffff:') else ip

def _auth_domain_ips(hosts):
    """Addresses the listed host names resolve to right now (5-minute cache per name). A failed
    lookup keeps the previous answer, so a DNS blip does not lock the website out."""
    now, out = time.time(), set()
    for h in hosts:
        ent = _AUTH_DNS.get(h)
        if ent is None or ent[0] < now:
            try:
                ips = {ai[4][0] for ai in socket.getaddrinfo(h, None)}
            except (OSError, UnicodeError):
                ips = ent[1] if ent else set()
            ent = (now + AUTH_DNS_TTL_S, ips)
            _AUTH_DNS[h] = ent
        out |= ent[1]
    return out

def _auth_gate(handler, need_key=True):
    """The approved-domains check. -> (ok, cors_origin or None, via, why)."""
    hosts, wild, key = _auth_config()
    ip = _auth_client_ip(handler)
    if AUTH_REQUIRE_TLS and not isinstance(handler.connection, ssl.SSLSocket) \
            and ip not in ('127.0.0.1', '::1'):
        return False, None, '', 'https_required'
    if not hosts and not wild:
        return False, None, '', 'no_allowlist'
    origin = (handler.headers.get('Origin') or '').strip()
    if origin:
        via, cors = 'origin', None
        try:
            u = urllib.parse.urlsplit(origin)
            host = (u.hostname or '').lower().rstrip('.')
            scheme = u.scheme.lower()
        except ValueError:
            host, scheme = '', ''
        local = host in ('localhost', '127.0.0.1')
        if host and (scheme == 'https' or (scheme == 'http' and local)) \
                and (host in hosts or any(host.endswith(s) for s in wild)):
            cors = origin
        if cors is None:
            return False, None, via, 'origin_not_approved'
    else:
        via, cors = 'ip', None
        if ip not in hosts and ip not in _auth_domain_ips(hosts):
            return False, None, via, 'address_not_approved'
    if need_key and key is not None:
        got = handler.headers.get('X-Auth-Key') or ''
        if not key or not hmac.compare_digest(got.encode('utf-8', 'replace'),
                                              key.encode('ascii')):
            return False, cors, via, 'bad_api_key'
    return True, cors, via, ''

def _auth_send(handler, code, obj, origin=None, headers=()):
    body = json.dumps(obj).encode('utf-8') if obj is not None else b''
    handler._perf_ready = time.time()
    handler.send_response(code)
    if body:
        handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.send_header('Content-Length', str(len(body)))
    handler.send_header('Cache-Control', 'no-store')
    handler.send_header('Vary', 'Origin')
    if origin:
        handler.send_header('Access-Control-Allow-Origin', origin)
    for k, v in headers:
        handler.send_header(k, v)
    handler.end_headers()
    if body:
        handler.wfile.write(body)

def _auth_deny(handler, via, why, origin=None):
    """403 for a caller that fails the gate. One log line per (ip, reason) per 10 minutes."""
    try:
        ip, now = _auth_client_ip(handler), time.time()
        with _AUTH_LOCK:
            quiet = now - _AUTH_QUIET.get((ip, why), 0) < WEBACCESS_QUIET_S
            if not quiet:
                _AUTH_QUIET[(ip, why)] = now
                if len(_AUTH_QUIET) > 4096:
                    for k in [k for k, t in _AUTH_QUIET.items() if now - t > WEBACCESS_QUIET_S]:
                        _AUTH_QUIET.pop(k, None)
        if not quiet:
            SRV['log']('WEBAUTH', f'DENIED {why} from {ip} via {via or "-"} '
                                  f'origin={(handler.headers.get("Origin") or "")[:80]!r} '
                                  f'ua={(handler.headers.get("User-Agent") or "")[:80]!r}')
    except Exception:
        pass
    _auth_send(handler, 403, {'ok': False, 'error': why}, origin)

def _auth_limited(key, limit):
    """Seconds until this bucket may try again, 0 if it is not limited."""
    now = time.time()
    with _AUTH_LOCK:
        ts = [t for t in _AUTH_FAILS.get(key, ()) if now - t < AUTH_FAIL_WINDOW_S]
        if ts:
            _AUTH_FAILS[key] = ts
        else:
            _AUTH_FAILS.pop(key, None)
        if len(ts) >= limit:
            return max(1, int(AUTH_FAIL_WINDOW_S - (now - ts[0])) + 1)
    return 0

def _auth_note_fail(key):
    now = time.time()
    with _AUTH_LOCK:
        _AUTH_FAILS.setdefault(key, []).append(now)
        if len(_AUTH_FAILS) > 4096:             # guessing churn: drop buckets that have expired
            for k in [k for k, ts in _AUTH_FAILS.items()
                      if not ts or now - ts[-1] > AUTH_FAIL_WINDOW_S]:
                _AUTH_FAILS.pop(k, None)

def _auth_account_view(acct):
    """(canonical account name, is_admin, pilots list) for the reply, or None if the account
    is gone. Columns are guarded like the ladder's, so an un-migrated DB still answers."""
    conn = _connect()
    try:
        row = conn.execute("SELECT account_name, COALESCE(is_admin,0) FROM accounts "
                           "WHERE account_name=?", (acct,)).fetchone()
        if not row:
            return None
        pcols = [r[1] for r in conn.execute("PRAGMA table_info(pilots)").fetchall()]
        def _gc(col, dflt='0'):
            return ("COALESCE(" + col + "," + dflt + ")") if col in pcols else dflt
        rows = conn.execute(
            "SELECT pilot_name, " + _gc('score') + ", " + _gc('bomber_score') + ", "
            + _gc('kills') + ", " + _gc('deaths') + ", " + _gc('squadron', "''") + ", "
            + _gc('slot_index') + " FROM pilots WHERE account_name=? "
            "ORDER BY 7, pilot_name", (row[0],)).fetchall()
    finally:
        conn.close()
    ref = _scoring_ref()
    pilots = []
    for name, f_score, b_score, kills, deaths, sq, slot in rows:
        total = (f_score or 0) + (b_score or 0)
        pilots.append({'pilot_name': name,
                       'rank': _rank_name_for_score(ref, total) if ref else '',
                       'squadron': sq or '',
                       'score': f_score or 0, 'bomber_score': b_score or 0,
                       'total_score': total, 'kills': kills or 0, 'deaths': deaths or 0,
                       'slot': slot or 0})
    return row[0], bool(row[1]), pilots

def _auth_handle_options(handler):
    if handler.path.split('?')[0] != '/auth':
        return handler.send_error(404)
    ok, origin, via, why = _auth_gate(handler, need_key=False)   # a preflight carries no key
    if not ok or not origin:
        return _auth_deny(handler, via, why or 'origin_required')
    _auth_send(handler, 204, None, origin, (
        ('Access-Control-Allow-Methods', 'POST, GET, OPTIONS'),
        ('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Auth-Key'),
        ('Access-Control-Max-Age', '600')))

def _auth_handle_get(handler):
    """Token check: Authorization: Bearer <token> -> the account and its current pilots."""
    ok, origin, via, why = _auth_gate(handler)
    if not ok:
        return _auth_deny(handler, via, why, origin)
    hdr = (handler.headers.get('Authorization') or '').strip()
    token = hdr[7:].strip() if hdr[:7].lower() == 'bearer ' else ''
    now = time.time()
    with _AUTH_LOCK:
        ent = _AUTH_TOKENS.get(token) if token else None
        if ent and ent[1] <= now:
            _AUTH_TOKENS.pop(token, None)
            ent = None
    view = _auth_account_view(ent[0]) if ent else None
    if not view:
        return _auth_send(handler, 401, {'ok': False, 'error': 'invalid_token'}, origin)
    _auth_send(handler, 200, {'ok': True, 'account': view[0], 'is_admin': view[1],
                              'expires_in': int(ent[1] - now), 'expires_at': int(ent[1]),
                              'pilots': view[2]}, origin)

def _auth_handle_post(handler):
    """Login: JSON {account_name, password} -> authorization token + pilots."""
    ok, origin, via, why = _auth_gate(handler)
    if not ok:
        return _auth_deny(handler, via, why, origin)
    def _bad(code, err, headers=()):
        _auth_send(handler, code, {'ok': False, 'error': err}, origin, headers)
    # JSON only: a cross-site HTML form cannot send this content type, and it forces a browser
    # to preflight, so a page on an unapproved site never gets its POST through.
    if (handler.headers.get('Content-Type') or '').split(';')[0].strip().lower() != 'application/json':
        return _bad(415, 'json_required')
    try:
        n = int(handler.headers.get('Content-Length') or 0)
    except ValueError:
        n = 0
    if n <= 0:
        return _bad(400, 'bad_request')
    if n > AUTH_MAX_BODY:
        return _bad(413, 'too_large')
    try:
        d = json.loads(handler.rfile.read(n).decode('utf-8'))
    except (ValueError, OSError):
        return _bad(400, 'bad_json')
    if not isinstance(d, dict):
        return _bad(400, 'bad_json')
    acct = d.get('account_name', d.get('username'))
    pwd = d.get('password')
    if not isinstance(acct, str) or not isinstance(pwd, str):
        return _bad(400, 'bad_request')
    # .strip() on both: /register and /login strip them, so the stored hash is of the stripped
    # password - hashing the raw value here would fail logins the dashboard accepts.
    acct, pwd = acct.strip(), pwd.strip()
    if not acct or not pwd or len(acct) > 64 or len(pwd) > 256:
        return _bad(400, 'bad_request')

    ip = _auth_client_ip(handler)
    k_acct, k_ip = ('acct', acct.lower()), ('ip', ip)
    wait = _auth_limited(k_acct, AUTH_FAIL_MAX_ACCT)
    if not wait and via == 'origin':
        wait = _auth_limited(k_ip, AUTH_FAIL_MAX_IP)
    if wait:
        SRV['log']('WEBAUTH', f'LIMITED {acct[:32]!r} from {ip} via {via} (retry in {wait}s)')
        return _bad(429, 'too_many_attempts', (('Retry-After', str(wait)),))

    conn = _connect()
    try:
        rec = conn.execute("SELECT account_name, web_password FROM accounts "
                           "WHERE account_name=?", (acct,)).fetchone()
    finally:
        conn.close()
    # Hash and compare even when the account is missing or has no web password, so the three
    # failure cases cost the same and give the same answer (no account-name probing).
    stored = (rec[1] if rec and rec[1] else '')
    good = hmac.compare_digest(hash_password(pwd).encode('ascii'),
                               stored.encode('utf-8', 'replace')) and bool(stored)
    view = _auth_account_view(rec[0]) if good else None
    if not view:
        _auth_note_fail(k_acct)
        if via == 'origin':
            _auth_note_fail(k_ip)
        SRV['log']('WEBAUTH', f'FAIL {acct[:32]!r} from {ip} via {via}')
        return _bad(401, 'invalid_credentials')

    now = time.time()
    token = secrets.token_urlsafe(32)
    with _AUTH_LOCK:
        _AUTH_FAILS.pop(k_acct, None)
        for t in [t for t, e in _AUTH_TOKENS.items() if e[1] <= now]:
            _AUTH_TOKENS.pop(t, None)
        _AUTH_TOKENS[token] = (view[0], now + AUTH_TOKEN_TTL_S)
    SRV['log']('WEBAUTH', f'OK {view[0]!r} from {ip} via {via} ({len(view[2])} pilot(s))')
    if via == 'origin':                      # 2026-12-14 (b): the player's own browser called - that address is his
        ip_web_note(handler, view[0], 'web')
    _auth_send(handler, 200, {
        'ok': True, 'account': view[0], 'is_admin': view[1],
        'authorization': {'type': 'Bearer', 'token': token,
                          'expires_in': AUTH_TOKEN_TTL_S,
                          'expires_at': int(now + AUTH_TOKEN_TTL_S)},
        'pilots': view[2]}, origin)

# 2026-12-15 [THE LOGIN PAGES ARE FILES]. Alon 09:11: 'I want to move the login response html code from the webserver.py out
# to an external html file so that it can be manipulated with ease.'
# web_pages/<name>.html beside this file holds the inside of a page (what stands between the page frame of send_html):
#   login.html            the login form (GET /login)                                  {{connected}} {{in_arena}} {{flying}}
#   login_failed.html     the answer to a wrong name or password (POST /login)
#   welcome.html          the page a pilot lands on after logging in (GET /)      {{user}}  {{admin_link}}
#   register.html         the 'create account' form (GET /register)
#   register_ok.html      the answer to a registration                           {{account}}
#   register_failed.html  ... and to one that was refused                        {{error}}
# A file is read again when it has changed on disk - edit it, reload the page in the browser, no restart. {{name}} is
# replaced by the value (escaped for HTML; admin_link is a link the server builds and goes in as it is); a {{name}} the
# server does not know stays as typed. No file, an empty one, or one that cannot be read: the text below is used, so the
# server never depends on the folder. `python web_server.py --write-pages` writes the files that are missing.
WEB_PAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web_pages')
WEB_PAGE_MAX_B = 512 * 1024
WEB_PAGE_DEFAULTS = {
    'welcome': """<div class="nav">
    Logged in as <strong>{{user}}</strong> | 
    <a href="/ladder" style="color:#17a2b8;">Ladder Board</a> |
    <a href="/leaders" style="color:#198754;">Leaders</a> |
    <a href="/scoring" style="color:#fd7e14;">Scoring</a> |
    <a href="/squadrons" style="color:#20c997;">Squadrons</a> |
    <a href="/my_arenas" style="color:#6f42c1;">My Arenas</a> |
    {{admin_link}} 
    <a href="/logout" style="color:#dc3545;">Logout</a>
</div>
<h1>Welcome Pilot</h1>

<div class="card">
    <h2 style="margin-top:0;">Play Fighter Ace</h2>
    <!-- 2026-11-03: the client-path box and its 'Save Path Settings' are gone - the launcher
         (v5.5, L-FIX-13) chooses the exe from the LOCAL launcher.ini game folder, and the
         Debug mode checkbox in the launcher picks FA42D.EXE. -->
    <form method="GET" action="/download">
        <button type="submit" class="btn-green">Launch Game</button>
    </form>
</div>
""",
    'login': """<h1>Server Login</h1>
<!-- players online. The three numbers are written in by the server when the page is made ({{connected}}, {{in_arena}},
     {{flying}}); the script below asks /ticker.json every 5 s and only replaces the numbers. It is written for the old
     Internet Explorer inside the launcher as well: no fetch, no JSON, no frame. Reword or restyle the line freely - keep
     the three ids. -->
<div style="text-align:center; margin:0 0 16px 0;">
    <span id="fa-ticker" style="display:inline-block; background:#1e1e1e; color:#7ec97e; font-family:Consolas,monospace; font-size:15px; padding:8px 14px; border-radius:6px; white-space:nowrap;"><span id="fa-ticker-connected">{{connected}}</span> connected &middot; <span id="fa-ticker-in_arena">{{in_arena}}</span> in arena &middot; <span id="fa-ticker-flying">{{flying}}</span> flying</span>
</div>
<script type="text/javascript">
(function () {
    var keys = ['connected', 'in_arena', 'flying'];
    function ask() {
        var x;
        try { x = window.XMLHttpRequest ? new XMLHttpRequest() : new ActiveXObject('Microsoft.XMLHTTP'); } catch (e1) { return; }
        x.onreadystatechange = function () {
            var i, m, el;
            if (x.readyState !== 4 || x.status !== 200) { return; }
            for (i = 0; i < keys.length; i++) {
                m = new RegExp('"' + keys[i] + '"\\\\s*:\\\\s*(\\\\d+)').exec(x.responseText);
                el = document.getElementById('fa-ticker-' + keys[i]);
                if (m && el) { el.innerHTML = m[1]; }
            }
        };
        try { x.open('GET', '/ticker.json?t=' + (new Date()).getTime(), true); x.send(null); } catch (e2) { }
    }
    window.setInterval(ask, 5000);
}());
</script>
<form method="POST" action="/login">
    <label>Account Name:</label>
    <input type="text" name="account_name" required>
    <label>Password:</label>
    <input type="password" name="password" required>
    <button type="submit">Login</button>
</form>
<div style="text-align:center; margin-top:15px;">
    <a href="/register" style="color: #007bff;">Need an account? Create New Account</a>
</div>
""",
    'login_failed': """<h2 style='color:red;'>Login Failed</h2>
<p>Invalid credentials or account does not exist.</p>
<a href='/login'>Back</a>
""",
    'register': """<h1>Create New Account</h1>
<form method="POST" action="/register">
    <label>Account Name (max 31 chars):</label>
    <input type="text" name="account_name" required>
    <label>Password:</label>
    <input type="password" name="password" required>
    <button type="submit" class="btn-green">Create Account & Generate Ticket</button>
</form>
<div style="text-align:center; margin-top:15px;">
    <a href="/login" style="color: #007bff;">Back to Login</a>
</div>
""",
    'register_ok': """<h2>Success</h2>
<p>Account '{{account}}' registered!</p>
<a href='/login'>Go to Login</a>
""",
    'register_failed': """<h2 style='color:red;'>Registration Failed</h2>
<p>{{error}}</p>
<a href='/register'>Try Again</a>
""",
}
_WEB_PAGE_CACHE = {}

def ticker_counts():
    """{'connected', 'in_arena', 'flying'} - the three public numbers (the game server's player_counts; zeros when it gives none)."""
    c = None
    pc = SRV.get('player_counts')
    if pc:
        try:
            c = pc()
        except Exception:
            c = None
    if not isinstance(c, dict):
        c = {}
    out = {}
    for k in ('connected', 'in_arena', 'flying'):
        try:
            out[k] = max(0, int(c.get(k, 0) or 0))
        except Exception:
            out[k] = 0
    return out

# 2026-12-15 (c): what the badge page and the login page run to refresh the numbers. Plain 1999 JavaScript on purpose - the
# launcher shows the pages in the old Internet Explorer control (no fetch, no JSON, no .catch, a script error is a dialog).
TICKER_JS = ("(function(){var k=['connected','in_arena','flying'];function ask(){var x;"
             "try{x=window.XMLHttpRequest?new XMLHttpRequest():new ActiveXObject('Microsoft.XMLHTTP');}catch(e1){return;}"
             "x.onreadystatechange=function(){var i,m,el,n=0;if(x.readyState!==4||x.status!==200){return;}"
             "for(i=0;i<k.length;i++){m=new RegExp('\"'+k[i]+'\"\\\\s*:\\\\s*(\\\\d+)').exec(x.responseText);"
             "el=document.getElementById('fa-ticker-'+k[i]);if(m&&el){el.innerHTML=m[1];if(i===0){n=parseInt(m[1],10);}}}"
             "el=document.getElementById('t');if(el){el.className=n>0?'':'zero';}};"
             "try{x.open('GET','/ticker.json?t='+(new Date()).getTime(),true);x.send(null);}catch(e2){}}"
             "window.setInterval(ask,5000);}());")

def web_page(name, text=None, html=None):
    """The inside of the page `name`: web_pages/<name>.html when it is there and readable, else the built-in text."""
    body = None
    try:
        p = os.path.join(WEB_PAGES_DIR, name + '.html')
        st = os.stat(p)
        key = (st.st_mtime_ns, st.st_size)
        hit = _WEB_PAGE_CACHE.get(name)
        if hit is not None and hit[0] == key:
            body = hit[1]
        elif 0 < st.st_size <= WEB_PAGE_MAX_B:
            with open(p, encoding='utf-8-sig', errors='replace') as f:
                body = f.read()
            _WEB_PAGE_CACHE[name] = (key, body)
            try:
                SRV['log']('WEB', f'page {name}.html read from web_pages ({st.st_size} B)')
            except Exception:
                pass
    except OSError:
        body = None
    if body is None or not body.strip():
        body = WEB_PAGE_DEFAULTS.get(name, '')
    for k, v in (text or {}).items():
        body = body.replace('{{' + k + '}}', hesc(str(v if v is not None else '')))
    for k, v in (html or {}).items():
        body = body.replace('{{' + k + '}}', str(v if v is not None else ''))
    return body

def web_pages_write(overwrite=False):
    """Write the built-in pages into web_pages/ (the missing ones; all with overwrite). Returns the names written."""
    os.makedirs(WEB_PAGES_DIR, exist_ok=True)
    done = []
    for name, body in WEB_PAGE_DEFAULTS.items():
        p = os.path.join(WEB_PAGES_DIR, name + '.html')
        if overwrite or not os.path.exists(p):
            with open(p, 'w', encoding='utf-8', newline='\n') as f:
                f.write(body)
            done.append(name)
    return done

class WebInterfaceHandler(BaseHTTPRequestHandler):
    def get_current_user(self):
        cookie_header = self.headers.get('Cookie')
        if cookie_header:
            c = cookies.SimpleCookie(cookie_header)
            if 'session' in c:
                token = c['session'].value
                return WEB_SESSIONS.get(token)
        return None

    def send_html(self, content):
        self._perf_ready = time.time()   # 2026-09-29 WEBPERF: page built, transfer starts
        self.send_response(200)
        self.send_header('Content-type', 'text/html; charset=utf-8')
        self.end_headers()
        html = f"""<!DOCTYPE html><html>
        <head>
            <meta charset="utf-8">
            <title>FA Server Control</title>
            <style>
                body {{ font-family: sans-serif; background: #f4f4f9; padding: 20px; color: #333; }}
                .container {{ max-width: 850px; margin: auto; background: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }}
                h1 {{ text-align: center; color: #2c3e50; }}
                .card {{ border: 1px solid #ddd; padding: 20px; margin-bottom: 20px; border-radius: 5px; background: #fafafa; }}
                input[type="text"], input[type="password"] {{ width: 100%; padding: 10px; margin: 10px 0; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; }}
                button {{ background: #007bff; color: white; border: none; padding: 10px 15px; cursor: pointer; border-radius: 4px; font-weight: bold; width: 100%; margin-top: 10px; }}
                button:hover {{ background: #0056b3; }}
                .btn-green {{ background: #28a745; }}
                .btn-green:hover {{ background: #218838; }}
                .btn-red {{ background: #dc3545; }}
                .btn-red:hover {{ background: #c82333; }}
                .btn-yellow {{ background: #ffc107; color: #333; }}
                .btn-yellow:hover {{ background: #e0a800; }}
                .nav {{ text-align: right; margin-bottom: 20px; font-size: 0.95em; border-bottom: 2px solid #eee; padding-bottom: 10px; }}
                .nav a {{ color: #007bff; text-decoration: none; font-weight: bold; margin-left: 10px; }}
                .nav a:hover {{ text-decoration: underline; }}
                table {{ width: 100%; border-collapse: collapse; background: #fff; }}
                th {{ padding: 12px; border-bottom: 2px solid #ddd; text-align: left; background: #f8f9fa; cursor: pointer; user-select: none; }}
                th:hover {{ background: #e2e6ea; }}
                td {{ padding: 10px; border-bottom: 1px solid #eee; vertical-align: middle; }}
                tr:hover td {{ background-color: #f1f1f1; }}
            </style>
        </head>
        <body><div class="container">{content}</div></body></html>"""
        self.wfile.write(html.encode('utf-8'))

    def do_GET(self):
        # v475 [WEBPERF]: per-request timing - the layer never had it, and the 'arena page
        # takes 4-5s with multiple refreshes' report was unanswerable from logs. Anything
        # >=200ms gets a WEBPERF line (path only, query stripped); one page load now names
        # the slow request(s) directly. Wraps the real handler; POST likewise.
        # 2026-09-29: split BUILD vs SEND. wfile.write on TLS blocks until the kernel takes the
        # whole body, so over a long-RTT link the 70 KB logs.json poll 'took' ~310 ms of pure
        # transfer and logged itself every 2 s - and each such INFO line kept the next poll at
        # 70 KB (feedback loop, the 2026-09-29 flood). Handlers stamp self._perf_ready when they
        # start sending (send_html does it for every page); the 200 ms threshold now applies
        # to server-side build time. Unstamped handlers keep the old total-time behaviour.
        _t0 = time.time()
        self._perf_ready = None
        try:
            self._do_GET_inner()
        finally:
            self._perf_log('GET', _t0)

    def _perf_log(self, method, t0):
        _end = time.time()
        _ready = getattr(self, '_perf_ready', None)
        if _ready is not None and not (t0 <= _ready <= _end):
            _ready = None                       # stale stamp from an earlier keep-alive request
        _build = (_ready - t0) if _ready is not None else (_end - t0)
        if _build >= 0.2:
            try:
                _split = (f' (build {_build*1000:.0f}ms + send {(_end - _ready)*1000:.0f}ms)'
                          if _ready is not None else '')
                SRV['log']('WEBPERF', f'{method} {self.path.split("?")[0]} '
                                      f'took {(_end - t0)*1000:.0f}ms{_split}')
            except Exception:
                pass

    def do_OPTIONS(self):
        # 2026-09-30: CORS preflight for the website login API; every other path is a 404.
        _auth_handle_options(self)

    def _do_GET_inner(self):
        if self.path.split('?')[0] == '/auth':      # 2026-09-30: website login API (token check)
            return _auth_handle_get(self)
        user = self.get_current_user()
        
        if self.path == '/':
            if not user:
                self.send_response(302)
                self.send_header('Location', '/login')
                self.end_headers()
                return

            admin_link = '<a href="/admin" style="color:#28a745;">Admin Panel</a> |' if is_user_admin(user) else ''

            content = web_page('welcome', text={'user': user}, html={'admin_link': admin_link})
            self.send_html(content)
            
        elif self.path == '/ladder':
            conn = sqlite3.connect(SRV['db_path'])
            # v405f5: FA keeps TWO boards - Fighter Score and Bomber Score (which one your points
            # feed depends on what you were FLYING, v242). Query both; guard the column for an
            # un-migrated DB. account_name is still queried only to highlight the active user.
            pcols = [r[1] for r in conn.execute("PRAGMA table_info(pilots)").fetchall()]
            def _gc(col):
                return ("COALESCE(" + col + ",0)") if col in pcols else "0"
            stats = conn.execute("SELECT pilot_name, account_name, COALESCE(score,0), "
                                 + _gc('bomber_score') + ", " + _gc('score_ffa') + ", "
                                 + _gc('bscore_ffa') + ", " + _gc('score_tc') + ", "
                                 + _gc('bscore_tc') + ", " + _gc('score_events') + ", "
                                 + _gc('bscore_events') + ", "
                                 + _gc('kills_ffa') + ", " + _gc('deaths_ffa') + ", "
                                 + _gc('kills_tc') + ", " + _gc('deaths_tc') + ", "
                                 + _gc('kills_events') + ", " + _gc('deaths_events') + ", "
                                 "COALESCE(kills,0), COALESCE(deaths,0), "
                                 + _gc('ai_buildings') + ", " + _gc('ai_tanks') + ", " + _gc('ai_ground') + ", "
                                 + _gc('ai_trains') + ", " + _gc('captures') + " FROM pilots").fetchall()   # v714f5
            _ra = {}                                                  # 2026-12-15 (f): rank index and aces of the Total and of each game type
            try:
                for _r in conn.execute("SELECT pilot_name, " + _gc('rank') + ", " + _gc('aces') + ", " + _gc('rank_ffa') + ", " + _gc('aces_ffa') + ", "
                                       + _gc('rank_tc') + ", " + _gc('aces_tc') + ", " + _gc('rank_events') + ", " + _gc('aces_events') + " FROM pilots").fetchall():
                    _ra[_r[0]] = _r[1:]
            except Exception:
                pass
            _split = 'rank_ffa' in pcols
            conn.close()

            _ref = _scoring_ref()
            def _kd(k, d):
                return round(k / d, 2) if d > 0 else float(k)
            pilots = []
            for (p_name, a_name, f_score, b_score, f_ffa, b_ffa, f_tc, b_tc, f_ev, b_ev,
                 k_ffa, d_ffa, k_tc, d_tc, k_ev, d_ev, k, d, g_bld, g_tk, g_gr, g_tr, g_cp) in stats:
                total = (f_score or 0) + (b_score or 0)
                # Rank is ALWAYS the combined-ladder rank - it IS the pilot's rank (the server
                # computes it from fighter+bomber, db_apply_score_delta), same on every tab.
                rname = _rank_name_for_score(_ref, total) if _ref else ''
                pilots.append({'name': p_name, 'acct': a_name, 'rank': rname,
                               'career_f': f_score, 'career_b': b_score, 'career_t': total,
                               'career_k': k, 'career_d': d, 'career_kd': _kd(k, d),
                               'ffa_f': f_ffa, 'ffa_b': b_ffa, 'ffa_t': f_ffa + b_ffa,
                               'ffa_k': k_ffa, 'ffa_d': d_ffa, 'ffa_kd': _kd(k_ffa, d_ffa),
                               'tc_f': f_tc, 'tc_b': b_tc, 'tc_t': f_tc + b_tc,
                               'tc_k': k_tc, 'tc_d': d_tc, 'tc_kd': _kd(k_tc, d_tc),
                               'ev_f': f_ev, 'ev_b': b_ev, 'ev_t': f_ev + b_ev,
                               'ev_k': k_ev, 'ev_d': d_ev, 'ev_kd': _kd(k_ev, d_ev),
                               'bld': g_bld, 'tanks': g_tk, 'ground': g_gr, 'trains': g_tr, 'caps': g_cp})

            def _rank_idx_name(i):                                    # 2026-12-15 (f)
                try:
                    return _ref['ranks'][max(0, min(int(i or 0), len(_ref['ranks']) - 1))]['name'] if _ref else str(int(i or 0))
                except Exception:
                    return ''
            for _p in pilots:
                _r = _ra.get(_p['name']) or (0,) * 8
                for _i, _pre in enumerate(('career', 'ffa', 'tc', 'ev')):
                    # a server from before the split has no rank per type: every board shows the career rank, as it did
                    _p[_pre + '_rank'] = _rank_idx_name(_r[2 * _i]) if (_split or _pre == 'career') and _ra else _p['rank']
                    _p[_pre + '_aces'] = int(_r[2 * _i + 1] or 0) if (_split or _pre == 'career') else int(_r[1] or 0)
            # v408f5: FFA / TC / Events are the MAIN boards (plus Career - the totals the game
            # client itself renders). Fighter and Bomber scores are COLUMNS inside every board,
            # exactly mirroring the career split; each board sorts by its own Total then K/D,
            # and every column header re-sorts. Each mode's kills/deaths/K/D are its own.
            ladder_boards = []
            for tid, prefix in (('lffa', 'ffa'), ('ltc', 'tc'), ('levents', 'ev'),      # 2026-12-15 (f): the three game types, then the Total
                                ('lcareer', 'career')):
                fk, bk, tk = prefix + '_f', prefix + '_b', prefix + '_t'
                kk, dk, kdk = prefix + '_k', prefix + '_d', prefix + '_kd'
                rows = sorted(pilots, key=lambda x: (x[tk], x[kdk]), reverse=True)
                body = ""
                for pos, p in enumerate(rows, 1):
                    row_style = ("background-color: #e8f4f8; font-weight: bold;"
                                 if p['acct'] == user else "")
                    body += ("<tr style='" + row_style + "'><td>" + str(pos) + "</td>"
                             "<td><strong>" + hesc(str(p['name'])) + "</strong></td>"
                             "<td>" + hesc(str(p.get(prefix + '_rank', p['rank']))) + "</td>"
                             "<td>" + str(p.get(prefix + '_aces', 0)) + "</td>"
                             "<td>" + str(p[fk]) + "</td><td>" + str(p[bk]) + "</td>"
                             "<td><strong>" + str(p[tk]) + "</strong></td>"
                             "<td>" + str(p[kk]) + "</td><td>" + str(p[dk]) + "</td>"
                             "<td>" + str(p[kdk]) + "</td>"
                             + (("<td>" + str(p['bld']) + "</td><td>" + str(p['tanks']) + "</td>"
                                 "<td>" + str(p['ground']) + "</td><td>" + str(p['trains']) + "</td>"
                                 "<td>" + str(p['caps']) + "</td>") if tid in ('lcareer', 'ltc') else "")
                             + "</tr>")
                ths = ""
                _hdr = ['#', 'Pilot Name', 'Rank', 'Aces', 'Fighter Score', 'Bomber Score', 'Total',
                        'Kills', 'Deaths', 'K/D Ratio']
                if tid in ('lcareer', 'ltc'):          # v714f5: ground tallies (career counters) on Career + TC
                    _hdr += ['Buildings', 'Tanks', 'Ground Units', 'Trains', 'Captures']
                for i, h in enumerate(_hdr):
                    ths += ('<th onclick="sortLadder(' + "'" + tid + "'," + str(i) + ')">'
                            + h + ' &#x21D5;</th>')
                ladder_boards.append((tid, prefix, ths, body))

            # v545f5 SQUADRONS board: per-squadron career tallies accumulated by the game server
            # (db_squadron_score_add mirrors every member point delta / kill / death onto the
            # squadron they were flying under at credit time). Approved squadrons only.
            try:
                conn = sqlite3.connect(SRV['db_path'])
                scols = [r[1] for r in conn.execute("PRAGMA table_info(squadrons)").fetchall()]
                def _sc(col):
                    return ("COALESCE(s." + col + ",0)") if col in scols else "0"
                sq = conn.execute(
                    "SELECT s.name, COALESCE(s.tag,''), " + _sc('score') + ", " + _sc('kills')
                    + ", " + _sc('deaths') + ", "
                    "(SELECT COUNT(*) FROM squadron_members m WHERE m.squadron_id=s.squadron_id "
                    " AND m.status='approved'), "
                    + _sc('ai_buildings') + ", " + _sc('ai_tanks') + ", " + _sc('ai_ground') + ", "
                    + _sc('ai_trains') + ", " + _sc('captures') + " "          # v713f5: ground tallies
                    "FROM squadrons s WHERE s.status='approved'").fetchall()
                conn.close()
                srows = sorted(({'name': n, 'tag': t, 'score': sc, 'kills': k, 'deaths': d,
                                 'members': m, 'kd': _kd(k, d),
                                 'bld': b, 'tanks': tk, 'ground': g, 'trains': tr, 'caps': cp}
                                for n, t, sc, k, d, m, b, tk, g, tr, cp in sq),
                               key=lambda x: (x['score'], x['kd']), reverse=True)
                sbody = ""
                for pos, q in enumerate(srows, 1):
                    sbody += ("<tr><td>" + str(pos) + "</td>"
                              "<td><strong>" + hesc(str(q['name'])) + "</strong></td>"
                              "<td>" + hesc(str(q['tag'])) + "</td>"
                              "<td>" + str(q['members']) + "</td>"
                              "<td><strong>" + str(q['score']) + "</strong></td>"
                              "<td>" + str(q['kills']) + "</td><td>" + str(q['deaths']) + "</td>"
                              "<td>" + str(q['kd']) + "</td>"
                              "<td>" + str(q['bld']) + "</td><td>" + str(q['tanks']) + "</td>"
                              "<td>" + str(q['ground']) + "</td><td>" + str(q['trains']) + "</td>"
                              "<td>" + str(q['caps']) + "</td></tr>")
                sths = ""
                for i, h in enumerate(('#', 'Squadron', 'Tag', 'Members', 'Score',
                                       'Kills', 'Deaths', 'K/D Ratio',
                                       'Buildings', 'Tanks', 'Ground Units', 'Trains', 'Captures')):
                    sths += ('<th onclick="sortLadder(' + "'lsqn'," + str(i) + ')">'
                             + h + ' &#x21D5;</th>')
                ladder_boards.append(('lsqn', 'sqn', sths, sbody))
            except Exception as _e:
                SRV['log']('WEB', f'squadron ladder board failed: {_e}')

            tabs_html = ""
            panels_html = ""
            for i, (tid, prefix, ths, body) in enumerate(ladder_boards):
                on = ' lon' if i == 0 else ''
                tab_lbl = {'lcareer': 'Total', 'lffa': 'Dogfighting', 'ltc': 'Territorial Combat',
                           'levents': 'Events', 'lsqn': 'Squadrons'}.get(tid, prefix)
                tabs_html += ('<button type="button" class="ltab' + on + '" id="btn-' + tid + '" '
                              'onclick="lshow(' + "'" + tid + "'" + ')">' + tab_lbl + '</button>')
                panels_html += ('<div class="lpanel" id="pan-' + tid + '" style="display:'
                                + ('block' if i == 0 else 'none') + ';">'
                                + '<table id="' + tid + '"><thead><tr>' + ths + '</tr></thead>'
                                + '<tbody>' + body + '</tbody></table></div>')

            _total_txt = ("Total is all three added up: the scores, kills, deaths and aces of Dogfighting, Territorial Combat "
                          "and Events together, with the rank those points give - so a Total rank can be higher than the rank "
                          "in any one game type." if score_total_rule_name() == 'sum' else
                          "Total is a pilot's best: the rank and scores of his best game type, with kills, deaths "
                          "and aces of all three added up.")                # 2026-12-18 (k)
            content = f"""
                <div class="nav"><a href="/">&larr; Back to Dashboard</a> |
                    <a href="/leaders" style="color:#198754;">Leaders of the Week</a> |
                    <a href="/scoring" style="color:#fd7e14;">Scoring Reference</a></div>
                <h1>Top Aces Ladder</h1>
                <div class="card" style="padding: 0;">
                    <div class="lbar">{tabs_html}</div>
                    <p style="color:#888; font-size:0.85em; margin:8px 15px 0;">Every board splits
                    its score into Fighter and Bomber - which one your points feed depends on what
                    you were <em>flying</em> when you earned them. Dogfighting (Nations at War and
                    Free For All), Territorial Combat and Events are scored separately: each has its own
                    points, rank and aces, and in an arena the game shows the set of that arena's type.
                    {_total_txt}</p>
                    <div style="padding: 15px;">
                        <input type="text" id="searchInput" placeholder="Search by pilot name..." style="width: 100%; padding: 10px; margin: 0; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px;">
                    </div>
                    {panels_html}
                </div>
            """ + LADDER_TABS_ASSETS
            self.send_html(content)

        elif self.path == '/admin':
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><p>Administrator privileges required.</p><a href='/'>&larr; Back</a>")
                return
            # v475b [WEBPERF-DETAIL]: coarse per-section timing so the 1.3s /admin build names
            # its own hot spot on the next load. Logged once per request at the end.
            _ps = {}
            _pt0 = time.time()
            conn = sqlite3.connect(SRV['db_path'])
            users = conn.execute("SELECT account_name, is_admin FROM accounts ORDER BY account_name").fetchall()
            _ps['users_q'] = time.time() - _pt0

            # Pilot stats management. Pilots live in the `pilots` table. v240: the msg-25 stat block
            # is fully mapped, so EVERY row of the in-game HQ Scores screen has its own column and is
            # editable - the editor doubles as an end-to-end test harness for the block.
            pilot_html = ""
            _pt0 = time.time()
            try:
                pcols = [r[1] for r in conn.execute("PRAGMA table_info(pilots)").fetchall()]
                if 'pilot_name' in pcols:
                    def _c(col):
                        return f'COALESCE({col},0)' if col in pcols else '0'
                    pilot_rows = conn.execute(
                        "SELECT pilot_name, COALESCE(account_name,''), " + _c('rank') + ", "
                        + _c('score') + ", " + _c('kills') + ", " + _c('deaths') + ", "
                        + _c('aces') + ", " + _c('planes_lost') + ", " + _c('kills_in_a_row') + " "
                        "FROM pilots ORDER BY account_name, pilot_name").fetchall()
                    if not pilot_rows:
                        pilot_html = "<tr><td colspan='2'>No pilots in the database.</td></tr>"
                    for (pname, pacct, prank, pscore, pkills, pdeaths,
                         paces, plost, pstreak) in pilot_rows:
                        acct_lbl = f' <small style="color:#666;">({hesc(str(pacct))})</small>' if pacct else ''
                        pilot_html += f"""
                        <tr>
                            <td><strong>{hesc(str(pname))}</strong>{acct_lbl}<br>
                                <small style="color:#666;">Rank {prank} &middot; Fighter Score {pscore} &middot;
                                {pkills} kills / {pdeaths} lost pilots &middot; {plost} planes lost &middot;
                                {pstreak} in a row &middot; Aces {paces}</small></td>
                            <td style="text-align:right;">
                                <a href="/admin/edit_pilot?pilot={urllib.parse.quote(pname)}" class="btn-green"
                                   style="display:inline-block; width:auto; padding:8px 14px; margin:0;
                                   text-decoration:none;">&#9998; Edit&nbsp;Stats</a>
                                <form method="POST" action="/admin/rename_pilot" style="display:inline-block; margin-left:8px;"
                                      onsubmit="return confirm('Rename this pilot? Stats, arenas and room membership follow the new name.');">
                                    <input type="hidden" name="pilot" value="{hesc(str(pname), quote=True)}">
                                    <input type="text" name="new_name" placeholder="New pilot name" required
                                           maxlength="31" style="width:150px; padding:8px; margin:0; display:inline-block;">
                                    <button type="submit" class="btn-yellow" style="width:auto; padding:8px 12px; margin:0; display:inline-block;">Rename</button>
                                </form>
                                <form method="POST" action="/admin/delete_pilot" style="display:inline-block; margin-left:8px;"
                                      onsubmit="return confirm('Permanently delete the pilot ' + this.pilot.value + ' with all of his scores? His account stays. This cannot be undone.');">
                                    <input type="hidden" name="pilot" value="{hesc(str(pname), quote=True)}">
                                    <button type="submit" class="btn-red" style="width:auto; padding:8px 12px; margin:0; display:inline-block;">Delete</button>
                                </form>
                            </td>
                        </tr>"""
                else:
                    pilot_html = "<tr><td colspan='2'>No pilots table in the database.</td></tr>"
            except Exception as e:
                pilot_html = f"<tr><td colspan='2'>Error loading pilots: {e}</td></tr>"
            _ps['pilots'] = time.time() - _pt0

            # Arena (room) management. Rooms live in the `rooms` table; expose name,
            # title (the arena-list section header / category) and status for editing.
            arena_html = ""
            _pt0 = time.time()
            try:
                rcols = [r[1] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()]
                cat_sel = "COALESCE(category,'Custom Arenas')" if 'category' in rcols else "'Custom Arenas'"
                pers_sel = "COALESCE(persistent,0)" if 'persistent' in rcols else "0"
                pw_sel   = "COALESCE(password_protected,0)" if 'password_protected' in rcols else "0"
                arena_rows = conn.execute(
                    "SELECT room_id, COALESCE(room_name,''), COALESCE(creator_pilot,''), "
                    "COALESCE(status,'open'), COALESCE(terrain,1), " + cat_sel + ", "
                    "(SELECT COUNT(*) FROM room_players rp WHERE rp.room_id=rooms.room_id), "
                    + pers_sel + ", " + pw_sel + " FROM rooms ORDER BY created_at DESC").fetchall()
                if not arena_rows:
                    arena_html = "<tr><td>No arenas in the database.</td><td></td></tr>"
                for rid, rname, creator, status, terrain, category, pcount, pers, pwp in arena_rows:
                    sel_open   = 'selected' if status == 'open' else ''
                    sel_closed = 'selected' if status != 'open' else ''
                    row_bg = '' if status == 'open' else 'background:#f3f3f3;'
                    pers_chk = 'checked' if pers else ''
                    lock_badge = (' <span title="Password protected" style="color:#b8860b;">&#128274;</span>'
                                  if pwp else '')
                    arena_html += f"""
                    <tr style="{row_bg}">
                        <td>
                            <form method="POST" action="/admin/edit_arena" style="margin:0;">
                                <input type="hidden" name="room_id" value="{rid}">
                                <div style="display:flex; gap:10px; flex-wrap:wrap; align-items:flex-end;">
                                    <label style="font-size:0.8em; color:#666;">Name{lock_badge}<br>
                                        <input type="text" name="room_name" value="{hesc(str(rname), quote=True)}" style="width:190px; padding:6px; margin:2px 0;">
                                    </label>
                                    <label style="font-size:0.8em; color:#666;">Title (section header)<br>
                                        <input type="text" name="category" value="{hesc(str(category), quote=True)}" style="width:170px; padding:6px; margin:2px 0;">
                                    </label>
                                    <label style="font-size:0.8em; color:#666;">Status<br>
                                        <select name="status" style="padding:7px; margin:2px 0;">
                                            <option value="open" {sel_open}>open</option>
                                            <option value="closed" {sel_closed}>closed</option>
                                        </select>
                                    </label>
                                    <label style="font-size:0.8em; color:#666; white-space:nowrap;" title="Persistent arenas are exempt from the 24h auto-cleanup and the console 'cleanup' command.">
                                        Persistent<br>
                                        <input type="checkbox" name="persistent" value="1" {pers_chk} style="width:18px; height:18px; margin:8px 0;">
                                    </label>
                                    <button type="submit" class="btn-green" style="width:auto; padding:8px 16px; margin:0;">Save</button>
                                </div>
                                <small style="color:#888;">DB id {rid} &middot; creator {hesc(str(creator), quote=True) or '?'} &middot; terrain {terrain} &middot; players {pcount}</small>
                            </form>
                        </td>
                        <td style="text-align:right; vertical-align:top; white-space:nowrap;">
                            <a href="/admin/arena_settings?room={rid}" class="btn-green" style="display:inline-block; width:auto; padding:8px 14px; margin:0 0 6px 0; text-decoration:none;">&#9881; Edit&nbsp;Settings</a><br>
                            <form method="POST" action="/admin/delete_arena" onsubmit="return confirm('Permanently delete this arena row?');">
                                <input type="hidden" name="table" value="rooms">
                                <input type="hidden" name="rowid" value="{rid}">
                                <button type="submit" class="btn-red" style="width:auto; padding:8px 12px; margin:0;">Delete</button>
                            </form>
                        </td>
                    </tr>"""
            except Exception as e:
                arena_html = f"<tr><td>Error loading arenas: {e}</td><td></td></tr>"
            _ps['arenas'] = time.time() - _pt0

            user_html = ""
            acct_options = ''.join(
                '<option value="' + hesc(str(u), quote=True) + '">' + hesc(str(u)) + '</option>'
                for u, _a in users)
            for u_name, is_adm in users:
                role = "&#128081; Admin" if is_adm else "Player"
                u_esc = hesc(str(u_name), quote=True)
                # v418f5: promote/demote toggle. Hidden (and refused server-side) for the
                # requesting admin's own row and for the pinned built-in 'admin' account.
                if u_name == user or u_name == 'admin':
                    admin_toggle = ''
                elif is_adm:
                    admin_toggle = f"""
                        <form method="POST" action="/admin/set_admin" style="display:inline-block; margin-right:10px;"
                              onsubmit="return confirm('Remove admin rights from this account?');">
                            <input type="hidden" name="account_name" value="{u_esc}">
                            <input type="hidden" name="make_admin" value="0">
                            <button type="submit" class="btn-yellow" style="width:auto; padding:8px 12px; margin:0; display:inline-block;">Demote</button>
                        </form>"""
                else:
                    admin_toggle = f"""
                        <form method="POST" action="/admin/set_admin" style="display:inline-block; margin-right:10px;"
                              onsubmit="return confirm('Grant this account FULL admin rights?\\n\\nThey will be able to edit pilots, arenas, accounts and promote/demote others.');">
                            <input type="hidden" name="account_name" value="{u_esc}">
                            <input type="hidden" name="make_admin" value="1">
                            <button type="submit" class="btn-green" style="width:auto; padding:8px 12px; margin:0; display:inline-block;">Promote</button>
                        </form>"""
                user_html += f"""
                <tr>
                    <td><strong>{u_esc}</strong> <br><small style="color:#666;">{role}</small></td>
                    <td style="text-align:right;">
                        {admin_toggle}
                        <form method="POST" action="/admin/reset_password" style="display:inline-block; margin-right: 10px;">
                            <input type="hidden" name="account_name" value="{u_esc}">
                            <input type="password" name="new_password" placeholder="New Password" required style="width:130px; padding:8px; margin:0; display:inline-block;">
                            <button type="submit" class="btn-yellow" style="width:auto; padding:8px 12px; margin:0; display:inline-block;">Reset</button>
                        </form>
                        <form method="POST" action="/admin/rename_account" style="display:inline-block; margin-right:10px;"
                              onsubmit="return confirm('Rename this account?\\n\\nThe player_id is kept, so pilots and stats follow - but the account name lives inside the .vr1 ticket, so this account MUST re-download its ticket before it can connect again.');">
                            <input type="hidden" name="account_name" value="{u_esc}">
                            <input type="text" name="new_name" placeholder="New account name" required
                                   maxlength="31" style="width:150px; padding:8px; margin:0; display:inline-block;">
                            <button type="submit" class="btn-yellow" style="width:auto; padding:8px 12px; margin:0; display:inline-block;">Rename</button>
                        </form>
                        <form method="POST" action="/admin/delete_user" style="display:inline-block;" onsubmit="return confirm('Delete this user? This permanently deletes their ticket and cannot be undone.');">
                            <input type="hidden" name="account_name" value="{u_esc}">
                            <button type="submit" class="btn-red" style="width:auto; padding:8px 12px; margin:0; display:inline-block;">Delete</button>
                        </form>
                    </td>
                </tr>"""

            # Squadron management: every squadron (pending + approved) with approve / edit / delete
            # and its roster (grant role, remove) + pending join requests. Squadrons live in the game DB.
            squadron_html = ""
            _pt0 = time.time()
            try:
                scols = [r[1] for r in conn.execute("PRAGMA table_info(squadrons)").fetchall()]
                if 'squadron_id' in scols:
                    sq_rows = conn.execute(
                        "SELECT squadron_id, name, COALESCE(tag,''), COALESCE(motto,''), "
                        "COALESCE(password,''), COALESCE(status,'pending'), COALESCE(commander,'') "
                        "FROM squadrons ORDER BY (status='approved'), name").fetchall()
                    if not sq_rows:
                        squadron_html = "<p style='color:#666;'>No squadrons yet.</p>"
                    for (sid, sname, stag, smotto, spw, sstatus, scmdr) in sq_rows:
                        _sid = hesc(str(sid), quote=True)
                        members = conn.execute(
                            "SELECT account_name, COALESCE(role,'member') FROM squadron_members "
                            "WHERE squadron_id=? AND status='approved' ORDER BY "
                            "CASE role WHEN 'commander' THEN 0 WHEN 'officer' THEN 1 ELSE 2 END, account_name",
                            (sid,)).fetchall()
                        pend = conn.execute(
                            "SELECT account_name FROM squadron_members WHERE squadron_id=? AND status='pending' "
                            "ORDER BY account_name", (sid,)).fetchall()
                        badge = ("<span style='color:#28a745;'>approved</span>" if sstatus == 'approved'
                                 else "<span style='color:#e0a800;'>pending</span>")
                        lock = ' &#128274;' if spw else ''
                        mem_html = ""
                        for (macct, mrole) in members:
                            _m = hesc(str(macct), quote=True)
                            opts = "".join(
                                f"<option value='{r}'{' selected' if r == mrole else ''}>{r}</option>"
                                for r in ('member', 'officer', 'commander'))
                            mem_html += f"""
                              <tr><td>{hesc(str(macct))}</td><td style="text-align:right;">
                                <form method="POST" action="/admin/squadron_member" style="display:inline;">
                                  <input type="hidden" name="squadron_id" value="{_sid}">
                                  <input type="hidden" name="member" value="{_m}">
                                  <select name="role" style="padding:4px;">{opts}</select>
                                  <button type="submit" name="op" value="setrole" class="btn-yellow" style="width:auto;padding:5px 10px;margin:0;">Set role</button>
                                  <button type="submit" name="op" value="remove" class="btn-red" style="width:auto;padding:5px 10px;margin:0;" onclick="return confirm('Remove this member?');">Remove</button>
                                </form></td></tr>"""
                        if not mem_html:
                            mem_html = "<tr><td colspan='2' style='color:#666;'>No members.</td></tr>"
                        pend_block = ""
                        if pend:
                            pr = ""
                            for (pacct,) in pend:
                                _p = hesc(str(pacct), quote=True)
                                pr += f"""
                                  <tr><td>{hesc(str(pacct))}</td><td style="text-align:right;">
                                    <form method="POST" action="/admin/squadron_member" style="display:inline;">
                                      <input type="hidden" name="squadron_id" value="{_sid}">
                                      <input type="hidden" name="member" value="{_p}">
                                      <button type="submit" name="op" value="approve" class="btn-green" style="width:auto;padding:5px 10px;margin:0;">Approve</button>
                                      <button type="submit" name="op" value="reject" class="btn-red" style="width:auto;padding:5px 10px;margin:0;">Reject</button>
                                    </form></td></tr>"""
                            pend_block = f'<h4 style="margin:12px 0 4px;">Pending join requests</h4><table>{pr}</table>'
                        approve_block = ""
                        if sstatus != 'approved':
                            approve_block = f"""
                              <form method="POST" action="/admin/squadron_approve" style="display:inline-block; margin-right:8px;">
                                <input type="hidden" name="squadron_id" value="{_sid}">
                                <button type="submit" class="btn-green" style="width:auto;padding:8px 14px;margin:0;">Approve squadron</button>
                              </form>"""
                        squadron_html += f"""
                        <div class="card" style="margin:10px 0;">
                          <h3 style="margin:0 0 6px;">{hesc(str(sname))}{lock} &nbsp;<small>[{badge}]</small>
                              <small style="color:#666;">&middot; {len(members)} member(s) &middot; id {sid}</small></h3>
                          {approve_block}
                          <form method="POST" action="/admin/squadron_delete" style="display:inline-block;"
                                onsubmit="return confirm('Delete this squadron and all memberships? Cannot be undone.');">
                            <input type="hidden" name="squadron_id" value="{_sid}">
                            <button type="submit" class="btn-red" style="width:auto;padding:8px 14px;margin:0;">Delete</button>
                          </form>
                          <form method="POST" action="/admin/squadron_edit" style="margin-top:10px;">
                            <input type="hidden" name="squadron_id" value="{_sid}">
                            <div style="display:flex; gap:10px; align-items:flex-end; flex-wrap:wrap;">
                              <label style="font-size:0.8em; color:#666;">Name<br>
                                <input type="text" name="name" value="{hesc(str(sname), quote=True)}" maxlength="31" style="width:200px; padding:6px;"></label>
                              <label style="font-size:0.8em; color:#666;">Tag<br>
                                <input type="text" name="tag" value="{hesc(str(stag), quote=True)}" maxlength="31" style="width:110px; padding:6px;"></label>
                              <label style="font-size:0.8em; color:#666;">Password (blank = open)<br>
                                <input type="text" name="password" value="{hesc(str(spw), quote=True)}" maxlength="31" autocomplete="off" style="width:150px; padding:6px;"></label>
                            </div>
                            <label style="font-size:0.8em; color:#666; display:block; margin-top:6px;">Notes / motto<br>
                              <textarea name="motto" rows="2" style="width:100%; max-width:500px; padding:6px;">{hesc(str(smotto))}</textarea></label>
                            <button type="submit" class="btn-green" style="width:auto; padding:8px 14px; margin-top:6px;">Save changes</button>
                          </form>
                          <h4 style="margin:12px 0 4px;">Members</h4>
                          <table>{mem_html}</table>
                          {pend_block}
                        </div>"""
                else:
                    squadron_html = "<p style='color:#666;'>Squadrons table not found (start the game server once).</p>"
            except Exception as e:
                squadron_html = f"<p style='color:red;'>Error loading squadrons: {hesc(str(e))}</p>"
            _ps['squadrons'] = time.time() - _pt0

            # 2026-12-13: the Score Reset tab - what it would touch, counted now
            try:
                _rp = conn.execute("SELECT COUNT(*) FROM pilots").fetchone()[0]
                _rc = [c for c in SCORE_RESET_PILOT_COLS if c in _table_cols(conn, 'pilots')]
                _rv = conn.execute("SELECT COUNT(*) FROM pilots WHERE " + ' OR '.join(f'COALESCE({c},0)<>0' for c in _rc)).fetchone()[0] if _rc else 0
                _rs = conn.execute("SELECT COUNT(*) FROM squadrons").fetchone()[0] if _table_cols(conn, 'squadrons') else 0
                _rd = conn.execute("SELECT COUNT(*) FROM pilot_stats_daily").fetchone()[0] if _table_cols(conn, 'pilot_stats_daily') else 0
                _ron = len(pilots_online_now())
                reset_html = (
                    '<p style="margin-top:0;">For the release of the game: <strong>every pilot starts again at zero</strong>, as if he had just '
                    'joined - rank, fighter and bomber score, kills, losses, kills in a row, aces, assists, captures, every ground / AI counter '
                    'and the three ladder boards (FFA / TC / Events).</p>'
                    f'<p>Now in the database: <strong>{_rp}</strong> pilots, <strong>{_rv}</strong> of them with something on their sheet; '
                    f'<strong>{_rs}</strong> squadrons; <strong>{_rd}</strong> rows of the week / month boards. '
                    f'Connected to the game server right now: <strong>{_ron}</strong> pilot(s)'
                    + (' - they see their zeros at their next spawn or HQ screen; a quiet server is the better moment.' if _ron else '.') + '</p>'
                    '<p style="color:#666; font-size:0.9em;">Not touched: accounts and passwords, pilots and their names, squadrons and their '
                    'members, staff rights, arenas and their settings. Before anything is changed the whole database is copied to '
                    '<code>db_backups</code> beside it; if that copy cannot be made, nothing is reset.</p>'
                    '<form method="POST" action="/admin/reset_scores" '
                    'onsubmit="if (this.confirm_text.value !== \'RESET\') { alert(\'Type RESET (capital letters) into the box first.\'); return false; } '
                    'return confirm(\'Reset the scores and ranks of ALL pilots to zero? A backup copy of the database is made first.\');" '
                    'style="background:#fff5f5; border:1px solid #dc3545; border-radius:6px; padding:12px 16px;">'
                    '<label style="display:block; margin:4px 0;"><input type="checkbox" checked disabled> All pilots: scores, ranks and counters</label>'
                    '<label style="display:block; margin:4px 0;"><input type="checkbox" name="squadrons" value="1" checked> Squadron totals (score, kills, losses, ground counters)</label>'
                    '<label style="display:block; margin:4px 0;"><input type="checkbox" name="leaderboards" value="1" checked> Player / squadron of the week and month (the Leaderboards page)</label>'
                    '<label style="display:block; margin:10px 0 4px; font-size:0.9em; color:#666;">Type <code>RESET</code> to arm the button<br>'
                    '<input type="text" name="confirm_text" autocomplete="off" maxlength="5" style="width:120px; padding:8px; margin:2px 0;"></label>'
                    '<button type="submit" class="btn-red" style="width:auto; padding:10px 18px; margin:6px 0 0;">Reset all scores and ranks</button>'
                    '</form>')
            except Exception as e:
                reset_html = f"<p style='color:red;'>Error preparing the reset page: {hesc(str(e))}</p>"

            conn.close()
            try:
                SRV['log']('WEBPERF', 'admin sections: '
                           + ' '.join(f'{k}={v*1000:.0f}ms' for k, v in _ps.items()))
            except Exception:
                pass

            content = f"""
                {ADMIN_TABS_ASSETS}
                <div class="nav"><a href="/">&larr; Back to Dashboard</a> |
                    <a href="/admin/logs" style="color:#17a2b8;">Live Console</a> |
                    <a href="/admin/lobby_news" style="color:#6f42c1;">Lobby News</a> |
                    <a href="/admin/motd" style="color:#b8860b;">Message of the Day</a> |
                    <a href="/admin/leaders" style="color:#198754;">Leaderboards</a> |
                    <a href="/admin/conduct" style="color:#b02a37;">Conduct log</a> |
                    <a href="/admin/ips" style="color:#b02a37;">Addresses</a> |
                    <a href="/admin/badwords" style="color:#dc3545;">Chat Filter</a> |
                    Logged in as <strong>{hesc(str(user))}</strong></div>
                <h1>Server Administration</h1>

                <div class="tabbar">
                    <button class="on" data-btngroup="main" data-target="p-users"
                            onclick="faShow('main','p-users')">User Management</button>
                    <button data-btngroup="main" data-target="p-arenas"
                            onclick="faShow('main','p-arenas')">Arenas</button>
                    <button data-btngroup="main" data-target="p-squadrons"
                            onclick="faShow('main','p-squadrons')">Squadrons</button>
                    <button data-btngroup="main" data-target="p-logs"
                            onclick="faShow('main','p-logs')">Logs</button>
                    <button data-btngroup="main" data-target="p-stalls"
                            onclick="faShow('main','p-stalls')">Stall Dumps</button>
                </div>

                <div class="panel on" data-group="main" data-panel="p-users">
                    <div class="subbar">
                        <button class="on" data-btngroup="user" data-target="s-accounts"
                                onclick="faShow('user','s-accounts')">Users</button>
                        <button data-btngroup="user" data-target="s-pilots"
                                onclick="faShow('user','s-pilots')">Pilot Stats</button>
                        <button data-btngroup="user" data-target="s-reset"
                                onclick="faShow('user','s-reset')">Score Reset</button>
                    </div>

                    <div class="panel on" data-group="user" data-panel="s-accounts">
                        <div class="card">
                            <h2 style="margin-top:0;">Users</h2>
                            <p style="color:#666; margin-top:0; font-size:0.9em;">Login accounts. Each owns
                            its own .vr1 ticket and any number of pilots.</p>
                            <div class="filterbar">
                                <input type="text" placeholder="Filter accounts&hellip;"
                                       data-table="usersTable" data-count="usersCount"
                                       oninput="faFilter(this)">
                                <span class="filtercount" id="usersCount"></span>
                            </div>
                            <table id="usersTable">{user_html}</table>
                        </div>
                    </div>

                    <div class="panel" data-group="user" data-panel="s-pilots">
                        <div class="card">
                            <h2 style="margin-top:0;">Pilot Stats</h2>
                            <p style="color:#666; margin-top:0; font-size:0.9em;">Career totals stored on the
                            server (rank, score, kills, deaths). Aces are awarded live by the game client
                            (5 kills without dying, reset on death) and are not stored here.</p>
                            <form method="POST" action="/admin/create_pilot"
                                  style="background:#fff; border:1px dashed #bbb; border-radius:6px; padding:10px 14px; margin-bottom:6px;">
                                <strong style="font-size:0.95em;">Create a pilot manually</strong>
                                <div style="display:flex; gap:10px; align-items:flex-end; flex-wrap:wrap; margin-top:8px;">
                                    <label style="font-size:0.8em; color:#666;">Account<br>
                                        <select name="account_name" style="padding:8px; margin:2px 0;">{acct_options}</select>
                                    </label>
                                    <label style="font-size:0.8em; color:#666;">Pilot name (max 31)<br>
                                        <input type="text" name="pilot_name" required maxlength="31"
                                               placeholder="@HQ" style="width:210px; padding:8px; margin:2px 0;">
                                    </label>
                                    <button type="submit" class="btn-green" style="width:auto; padding:9px 18px; margin:0;">Create</button>
                                </div>
                                <small style="color:#888;">Any printable ASCII is accepted &mdash; including
                                <code>@ * # !</code> and spaces &mdash; so staff names like
                                <code>@HQ</code>, <code>@FA</code>, <code>@INSTRUCTOR</code> and <code>@HELP</code>
                                can be made here. The game client's own name box refuses these; the server never did.
                                Only control bytes and non-ASCII are rejected (they terminate the name field on the
                                wire and corrupt the client's text parse).</small>
                            </form>
                            <div class="filterbar">
                                <input type="text" placeholder="Filter pilots (name, account, stats)&hellip;"
                                       data-table="pilotsTable" data-count="pilotsCount"
                                       oninput="faFilter(this)">
                                <span class="filtercount" id="pilotsCount"></span>
                            </div>
                            <table id="pilotsTable">{pilot_html}</table>
                        </div>
                    </div>

                    <div class="panel" data-group="user" data-panel="s-reset">
                        <div class="card">
                            <h2 style="margin-top:0;">Score Reset</h2>
                            {reset_html}
                        </div>
                    </div>
                </div>

                <div class="panel" data-group="main" data-panel="p-arenas">
                    <div class="card">
                        <h2 style="margin-top:0;">Arena Management</h2>
                        <p style="color:#666; margin-top:0; font-size:0.9em;">Rooms served in the client's
                        arena list. Use <em>Edit Settings</em> for altitudes and enemy AA/Flak strength.</p>
                        <div class="filterbar">
                            <input type="text" placeholder="Filter arenas (name, title, creator)&hellip;"
                                   data-table="arenasTable" data-count="arenasCount"
                                   oninput="faFilter(this)">
                            <span class="filtercount" id="arenasCount"></span>
                        </div>
                        <table id="arenasTable">{arena_html}</table>
                    </div>
                </div>

                <div class="panel" data-group="main" data-panel="p-squadrons">
                    <div class="card">
                        <h2 style="margin-top:0;">Squadron Management</h2>
                        <p style="color:#666; margin-top:0; font-size:0.9em;">Approve pending squadrons, edit
                        name/tag/notes/password, grant roles (member &harr; officer &harr; commander), approve
                        join requests, remove members, or delete a squadron. Backed by the game DB.</p>
                        {squadron_html}
                    </div>
                </div>

                <div class="panel" data-group="main" data-panel="p-logs">
                    <div class="card">
                        <h2 style="margin-top:0;">Server Logs</h2>
                        <p style="color:#666; margin-top:0; font-size:0.9em;">
                            Download or peek at the server's log files without opening a session on
                            the VM. <em>View tail</em> shows the last 128&nbsp;KB in the browser;
                            <em>Download</em> fetches the whole file.<br>
                            <small style="color:#888;">Directory: <code id="logsDir">&hellip;</code>
                            &middot; <span id="logsSummary"></span></small>
                        </p>
                        <div class="filterbar">
                            <input type="text" id="logsFilter" placeholder="Filter logs (try a date, e.g. 20260724)&hellip;"
                                   data-table="logsTable" data-count="logsCount"
                                   oninput="faFilter(this)">
                            <span class="filtercount" id="logsCount"></span>
                            <button style="width:auto; padding:8px 14px; margin:0;"
                                    onclick="faLoadLogs()">Refresh</button>
                        </div>
                        <table id="logsTable"></table>
                    </div>
                </div>

                <div class="panel" data-group="main" data-panel="p-stalls">
                    <div class="card">
                        <h2 style="margin-top:0;">Stall Dumps (flight recorder)</h2>
                        <p style="color:#666; margin-top:0; font-size:0.9em;">
                            Per-session packet rings flushed by STALL-WATCH when a reliable
                            channel goes quiet - the first thing to pull when a player reports
                            a freeze, a one-sided fight or an 82%-style hang.<br>
                            <small style="color:#888;">Directory: <code id="stallsDir">&hellip;</code>
                            &middot; <span id="stallsSummary"></span></small>
                        </p>
                        <div class="filterbar">
                            <input type="text" id="stallsFilter" placeholder="Filter dumps (pilot or date, e.g. Gary or 20260804)&hellip;"
                                   data-table="stallsTable" data-count="stallsCount"
                                   oninput="faFilter(this)">
                            <span class="filtercount" id="stallsCount"></span>
                            <button style="width:auto; padding:8px 14px; margin:0;"
                                    onclick="faLoadStalls()">Refresh</button>
                        </div>
                        <table id="stallsTable"></table>
                    </div>
                </div>
            """
            self.send_html(content)

        elif self.path.startswith('/admin/edit_pilot'):
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><p>Administrator privileges required.</p>"
                               "<a href='/'>&larr; Back</a>")
                return
            q = urllib.parse.urlparse(self.path).query
            pilot = urllib.parse.parse_qs(q).get('pilot', [''])[0]
            conn = sqlite3.connect(SRV['db_path'])
            pcols = [r[1] for r in conn.execute("PRAGMA table_info(pilots)").fetchall()]

            # v240: one field per HQ Scores row. Every one of these maps to a slot in the msg-25
            # stat block (score+0x30), so whatever is saved here is exactly what the game renders -
            # which makes this form an end-to-end test harness for the block.
            STAT_FIELDS = [
                # (db column,        label,                    msg-25 slot, min, max)
                ('rank',             'Rank',                   'f0  u8',    0,   12),
                ('score',            'Fighter Score',          'f9  float', -2147483648, 2147483647),
                ('bomber_score',     'Bomber Score',           'f10 float', -2147483648, 2147483647),
                ('planes_lost',      'Planes Lost (players)',  'f4  u16',   0,   65535),
                ('planes_lost_ai',   'Planes Lost to AI',      'f13 u16',   0,   65535),
                ('deaths',           'Lost Pilots (deaths)',   'f1  u16',   0,   65535),
                ('kills',            'Kills (total)',          'f5  u16',   0,   65535),
                ('kills_fighters',   'Kills &rsaquo; Fighters','f2  u16',   0,   65535),
                ('kills_bombers',    'Kills &rsaquo; Bombers', 'f3  u16',   0,   65535),
                ('kills_in_a_row',   'Kills In A Row',         'f7  u8',    0,   255),
                ('aces',             'Aces',                   'f8  u8',    0,   255),
                ('ai_fighters',      'AI Fighters',            'f11 u16',   0,   65535),
                ('ai_bombers',       'AI Bombers',             'f12 u16',   0,   65535),
                ('ai_tanks',         'AI Tanks',               'f17 u16',   0,   65535),
                ('ai_ships',         'AI Ships',               'f16 u16',   0,   65535),
                ('ai_ground',        'AI Ground Units',        'f18 u16',   0,   65535),
                ('ai_buildings',     'AI Buildings',           'f19 u16',   0,   65535),
                # v410f5: per-mode ladder boards (web-only columns; the game client never sees
                # them). Same bounds as their career counterparts.
                ('score_ffa',        'FFA Fighter Score',      'FFA board', -2147483648, 2147483647),
                ('bscore_ffa',       'FFA Bomber Score',       'FFA board', -2147483648, 2147483647),
                ('kills_ffa',        'FFA Kills',              'FFA board', 0, 65535),
                ('deaths_ffa',       'FFA Deaths',             'FFA board', 0, 65535),
                ('score_tc',         'TC Fighter Score',       'TC board', -2147483648, 2147483647),
                ('bscore_tc',        'TC Bomber Score',        'TC board', -2147483648, 2147483647),
                ('kills_tc',         'TC Kills',               'TC board', 0, 65535),
                ('deaths_tc',        'TC Deaths',              'TC board', 0, 65535),
                ('score_events',     'Events Fighter Score',   'Events board', -2147483648, 2147483647),
                ('bscore_events',    'Events Bomber Score',    'Events board', -2147483648, 2147483647),
                ('kills_events',     'Events Kills',           'Events board', 0, 65535),
                ('deaths_events',    'Events Deaths',          'Events board', 0, 65535),
            ]
            _TYPE_ROWS = (('rank', 'Rank', 0, 12), ('aces', 'Aces', 0, 255), ('kills_in_a_row', 'Kills In A Row', 0, 255),      # 2026-12-15 (f)
                          ('kills_fighters', 'Kills &rsaquo; Fighters', 0, 65535), ('kills_bombers', 'Kills &rsaquo; Bombers', 0, 65535),
                          ('assists', 'Assists', 0, 65535), ('planes_lost', 'Planes Lost (players)', 0, 65535), ('planes_lost_ai', 'Planes Lost to AI', 0, 65535),
                          ('ai_fighters', 'AI Fighters', 0, 65535), ('ai_bombers', 'AI Bombers', 0, 65535), ('ai_tanks', 'AI Tanks', 0, 65535),
                          ('ai_ships', 'AI Ships', 0, 65535), ('ai_ground', 'AI Ground Units', 0, 65535), ('ai_buildings', 'AI Buildings', 0, 65535),
                          ('ai_trains', 'Trains', 0, 65535), ('captures', 'Captures', 0, 65535))
            for _t in SCORE_TYPES:
                STAT_FIELDS += [(f'{_b}_{_t}', _lbl, SCORE_TYPE_NAMES[_t], _lo, _hi) for _b, _lbl, _lo, _hi in _TYPE_ROWS]
            def _type_cols(_t):
                return (f'rank_{_t}', f'score_{_t}', f'bscore_{_t}', f'kills_{_t}', f'deaths_{_t}') + tuple(f'{_b}_{_t}' for _b, _l, _lo, _hi in _TYPE_ROWS[1:])
            have = [f for f in STAT_FIELDS if f[0] in pcols]
            sel = ', '.join(f'COALESCE({c},0)' for c, _l, _s, _lo, _hi in have)
            row = conn.execute(
                "SELECT pilot_name, COALESCE(account_name,'')" + (', ' + sel if sel else '') +
                " FROM pilots WHERE pilot_name=?", (pilot,)).fetchone()
            conn.close()
            if not row:
                self.send_html("<h2>Pilot not found</h2><a href='/admin'>&larr; Back to Admin</a>")
                return
            pname, pacct = row[0], row[1]
            vals = {c: v for (c, _l, _s, _lo, _hi), v in zip(have, row[2:])}
            pname_esc = hesc(pname, quote=True)
            acct_lbl = f" (account: {hesc(pacct)})" if pacct else ""

            def _grp(title, note, cols):
                inner = ""
                for c, label, slot, lo, hi in have:
                    if c not in cols:
                        continue
                    inner += f"""
                        <label style="display:inline-block; margin:8px 18px 8px 0; font-size:0.9em; color:#333; vertical-align:top;">
                            {label}<br>
                            <input type="number" step="1" name="{c}" value="{vals.get(c, 0)}"
                                   min="{lo}" max="{hi}" required
                                   style="display:block; width:150px; padding:6px; margin-top:3px;">
                            <small style="color:#999;">{slot}</small>
                        </label>"""
                if not inner:
                    return ""
                return f"""
                    <fieldset style="border:1px solid #ddd; border-radius:6px; padding:10px 14px; margin:14px 0;">
                        <legend style="padding:0 6px; color:#444; font-weight:bold;">{title}</legend>
                        <p style="margin:2px 0 6px; color:#888; font-size:0.82em;">{note}</p>
                        {inner}
                    </fieldset>"""

            content = f"""
                <div class="nav"><a href="/admin">&larr; Back to Admin</a></div>
                <h1>Edit Pilot Stats</h1>
                <div class="card">
                    <h2 style="margin-top:0;">{hesc(pname)}{acct_lbl}</h2>
                    <p style="color:#666; font-size:0.9em;">These are the pilot's career stats. Every
                    field below maps 1:1 to a slot in the game's stat block (msg 25), which fills the
                    <strong>HQ &rarr; SCORES</strong> screen in-game &mdash; so whatever you save here is exactly
                    what the client will render. The grey code under each box is its slot and wire type.
                    The server pushes this whenever the pilot opens the HQ screen, spawns, or scores a
                    kill/death.</p>
                    <p style="color:#666; font-size:0.9em;"><strong>Scores are kept per game type</strong> (server v968f13i). In an arena
                    the game shows the set of that arena's type - the three groups at the bottom. The groups above them are the
                    <strong>Total</strong>: its two scores are the three types added up and its rank is what those points give
                    (server v968f13s; before it: the best of the three) - set by the server; the counters add up. A Total rank or
                    score typed here is kept as the pilot's record from before the split and counts while it is more than his
                    game types together, or until the scores are reset.</p>
                    <form method="POST" action="/admin/edit_pilot">
                        <input type="hidden" name="pilot" value="{pname_esc}">
                        {_grp('Overall Scores',
                              'Rank is an index 0-12; the client renders its own name for it (5 = "Major"). '
                              'The HQ "Planes Lost" row displays the SUM of the two Planes-Lost fields.',
                              ('rank', 'score', 'bomber_score', 'planes_lost', 'planes_lost_ai', 'deaths'))}
                        {_grp('Record vs. Other Players',
                              'Kills is the total; Fighters/Bombers break it down. Dying resets Kills In A '
                              'Row, and every 5 without dying earns an Ace.',
                              ('kills', 'kills_fighters', 'kills_bombers', 'kills_in_a_row', 'aces'))}
                        {_grp('AI Units Destroyed',
                              'Not yet tracked by the server - set them here to verify the client renders them.',
                              ('ai_fighters', 'ai_bombers', 'ai_tanks', 'ai_ships', 'ai_ground', 'ai_buildings'))}
                        {_grp('Dogfighting (Nations at War, Free For All)',
                              'What the game shows this pilot in a Dogfighting arena. The rank follows the two scores at his next score there.',
                              _type_cols('ffa'))}
                        {_grp('Territorial Combat',
                              'What the game shows this pilot in a Territorial Combat arena.',
                              _type_cols('tc'))}
                        {_grp('Events',
                              'What the game shows this pilot in an Events arena.',
                              _type_cols('events'))}
                        <div style="margin-top:15px;">
                            <button type="submit" class="btn-green" style="width:auto; padding:10px 20px;">Save Stats</button>
                            &nbsp; <a href="/admin" style="color:#666;">Cancel</a></div>
                    </form>
                </div>
            """
            self.send_html(content)

        elif self.path.startswith('/admin/arena_reset'):
            # v640f5: reset an arena now (admins, or the arena's creator); ?winner=<camp> announces
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                room_id = int(qs.get('room', ['0'])[0])
            except (ValueError, TypeError):
                room_id = 0
            if not user_can_edit_arena(user, room_id):
                return self.send_error(403)
            wq = qs.get('winner', [''])[0].strip()
            if wq == 'ask':
                opts = ''.join(f'<option value="{c}">camp {c}</option>' for c in range(8))
                self.send_html(f"""<div class="card"><h2>Announce a winner and reset arena {room_id}</h2>
                    <form method="get" action="/admin/arena_reset"><input type="hidden" name="room" value="{room_id}">
                    <label>Winning camp (0 = first assigned country, 1 = second, ...)<br><select name="winner">{opts}</select></label>
                    <div style="margin-top:14px;"><button type="submit" class="btn-red">Announce &amp; reset</button>
                    &nbsp; <a href="/admin/arena_settings?room={room_id}" style="color:#666;">Cancel</a></div></form></div>""")
                return
            winner = None
            if wq != '':
                try:
                    winner = max(0, min(7, int(wq)))
                except ValueError:
                    winner = None
            fn = SRV.get('arena_reset')
            if fn:
                try:
                    fn(room_id, winner, f'web:{user}')
                    SRV['log']('WEB', f'{user} reset arena {room_id} (winner {winner})')
                except Exception as e:
                    SRV['log']('WEB', f'arena reset failed: {e!r}')
            self.send_response(302)
            self.send_header('Location', '/admin/arena_settings?room=%d' % room_id)
            self.end_headers()

        elif self.path.startswith('/admin/arena_settings'):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                room_id = int(qs.get('room', ['0'])[0])
            except (ValueError, TypeError):
                room_id = 0
            # Admins may edit any arena; a regular player may edit only arenas they created.
            if not user_can_edit_arena(user, room_id):
                self.send_html("<h2>Access Denied</h2><p>You can only edit arenas you created.</p><a href='/my_arenas'>&larr; Back</a>")
                return
            conn = sqlite3.connect(SRV['db_path'])
            rcols = [r[1] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()]
            sj_sel = "COALESCE(settings_json,'{}')" if 'settings_json' in rcols else "'{}'"
            cat_sel = "COALESCE(category,'Custom Arenas')" if 'category' in rcols else "'Custom Arenas'"
            row = conn.execute(
                "SELECT room_id, COALESCE(room_name,''), " + cat_sel + ", COALESCE(status,'open'), "
                "game_def_raw, " + sj_sel + " FROM rooms WHERE room_id=?", (room_id,)).fetchone()
            conn.close()
            if not row:
                self.send_html("<h2>Arena not found</h2><a href='/admin'>&larr; Back to Admin</a>")
                return
            rid, rname, category, status, gdef, sj = row
            # current value for each field = GAME_DEF as-created value, overlaid with saved edits
            base = {}
            try:
                if SRV.get('settings_read') and gdef:
                    base = SRV['settings_read'](bytes(gdef)) or {}
            except Exception:
                base = {}
            try:
                overrides = json.loads(sj) if sj else {}
            except Exception:
                overrides = {}
            if not isinstance(overrides, dict):
                overrides = {}
            cur = dict(base); cur.update(overrides)
            fields_html = ""
            for key, delta, label in SRV.get('tail_fields', []):
                val = cur.get(key, '')
                edited = ' &bull; <span style="color:#c60;">edited</span>' if key in overrides else ''
                fields_html += (
                    '<label style="display:block; margin:10px 0; font-size:0.9em; color:#333;">'
                    + hesc(str(label)) + edited + '<br>'
                    + '<input type="number" step="1" name="s_' + hesc(str(key)) + '" value="'
                    + hesc(str(val)) + '" style="width:200px; padding:6px;"></label>')
            # REALISM FACTORS (v968f10i): the five sliders of the client's Options > Difficulty page. Values are the
            # game's own hundredths; 'Rudder efficiency' is stored as an increment (-50..50) and shown as 1 + v/100.
            PH_SLIDERS = [
                ('ph_drag_aoa',  'Induced drag factor',        10, 150,   0),
                ('ph_crit_aoa',  'Critical angle of attack',  100, 150,   0),
                ('ph_fusel_mom', 'Fuselage lateral stability', 30, 100,   0),
                ('ph_tail_mom',  'Tail lateral stability',     10, 100,   0),
                ('ph_tail_eff',  'Rudder efficiency',         -50,  50, 100),
            ]
            _phb = {}
            try:
                if SRV.get('physics_read') and gdef:
                    _phb = SRV['physics_read'](bytes(gdef)) or {}
            except Exception:
                _phb = {}
            ph_on = False
            try:
                ph_on = bool(int(overrides.get('ph_enabled') or 0))
            except (TypeError, ValueError):
                ph_on = False
            # v968f10j: saved values count only for the flight model they were saved for (ph_model)
            _ph_stale = False
            try:
                _ph_same = int(overrides.get('ph_model')) == int(_phb.get('ph_model'))
            except (TypeError, ValueError):
                _ph_same = False
            if _phb and not _ph_same:
                _ph_stale = any(k.startswith('ph_') for k in overrides)
                ph_on = False
            if not _phb:
                realism_html = ('<p style="color:#a33; font-size:0.9em; max-width:560px;">The physics block of this arena could not '
                                'be read (it was made from a template with a different layout) - the realism factors cannot be edited here.</p>')
            else:
                ph_edited = ' &bull; <span style="color:#c60;">edited</span>' if ph_on else ''
                realism_html = (
                    '<p style="font-size:0.9em; color:#333; margin:6px 0;">Flight model of this arena: <strong>'
                    + hesc(str(_phb.get('ph_model_name', '?'))) + '</strong>' + ph_edited + '</p>'
                    '<label style="display:block; margin:8px 0; font-size:0.9em; color:#333;">'
                    '<input type="checkbox" name="s_ph_enabled" value="1"' + (' checked' if ph_on else '') + '> '
                    'Use the values below instead of the arena\'s own</label>'
                    '<input type="hidden" name="s_ph_model" value="' + str(int(_phb.get('ph_model', 0))) + '">'
                    + ('<p style="color:#a33; font-size:0.85em; max-width:560px;">Slider values saved earlier were not for this flight model '
                       '(or were saved by the first version of this page, which started three sliders from the wrong set). They are not in use; '
                       'the sliders below stand on the arena\'s own values. Tick the box and save to use new ones.</p>' if _ph_stale else ''))
                for pkey, plabel, plo, phi, padd in PH_SLIDERS:
                    try:
                        pbase = int(_phb.get(pkey, plo))
                    except (TypeError, ValueError):
                        pbase = plo
                    try:
                        pval = int(overrides[pkey]) if (pkey in overrides and _ph_same) else pbase
                    except (TypeError, ValueError):
                        pval = pbase
                    pval = max(plo, min(phi, pval))
                    realism_html += (
                        '<label style="display:block; margin:14px 0; font-size:0.9em; color:#333;">'
                        + hesc(plabel) + '<br>'
                        + '<input type="range" class="phsl" min="' + str(plo) + '" max="' + str(phi) + '" step="1" '
                        + 'name="s_' + pkey + '" value="' + str(pval) + '" data-base="' + str(pbase) + '" data-add="' + str(padd) + '" '
                        + 'oninput="phShow(this)" style="width:320px; vertical-align:middle;">'
                        + '<span style="display:inline-block; width:3.2em; text-align:center; font-weight:bold; color:#2a7;">'
                        + ('%.2f' % ((pval + padd) / 100.0)) + '</span>'
                        + '<span style="color:#999; font-size:0.8em;"> arena\'s own: ' + ('%.2f' % ((pbase + padd) / 100.0))
                        + ' &nbsp; range ' + ('%.2f' % ((plo + padd) / 100.0)) + ' - ' + ('%.2f' % ((phi + padd) / 100.0)) + '</span>'
                        + '</label>')
                realism_html += (
                    '<button type="button" onclick="phReset()" style="padding:5px 12px; margin:2px 0 10px;">Put the sliders back on the arena\'s own values</button>'
                    '<script>function phShow(el){el.nextElementSibling.textContent=((parseInt(el.value,10)+parseInt(el.getAttribute("data-add"),10))/100).toFixed(2);}'
                    'function phReset(){document.querySelectorAll("input.phsl").forEach(function(el){el.value=el.getAttribute("data-base");phShow(el);});}</script>')
            # EvP AA/Flak sliders (0..6, map 1:1 onto the GAME_DEF AA-quality bytes). Stored in
            # settings_json under their own keys; read per-arena by the game server at 212 serve.
            EVP_SLIDERS = [
                ('aa_quality',    'AA (anti-aircraft) quality', 6),
                ('flak_quality',  'Flak quality',               1),
                ('bomber_gunner', 'Bomber gunner quality',      3),
                ('ship_aa',       'Ship AA quality',            1),
                ('tank_aa',       'Tank AA quality',            1),
            ]
            evp_html = ""
            for skey, slabel, sdefault in EVP_SLIDERS:
                sval = cur.get(skey, sdefault)
                try:
                    sval = max(0, min(6, int(sval)))
                except (ValueError, TypeError):
                    sval = sdefault
                sedited = ' &bull; <span style="color:#c60;">edited</span>' if skey in overrides else ''
                evp_html += (
                    '<label style="display:block; margin:14px 0; font-size:0.9em; color:#333;">'
                    + hesc(str(slabel)) + sedited + '<br>'
                    + '<input type="range" min="0" max="6" step="1" name="s_' + hesc(skey) + '" '
                    + 'value="' + str(sval) + '" '
                    + "oninput=\"this.nextElementSibling.textContent=this.value\" "
                    + 'style="width:240px; vertical-align:middle;">'
                    + '<span style="display:inline-block; width:1.5em; text-align:center; '
                    + 'font-weight:bold; color:#2a7;">' + str(sval) + '</span>'
                    + '<span style="color:#999; font-size:0.8em;"> (0 = off, 6 = strongest)</span>'
                    + '</label>')
            # BUILDINGS DIAL (v968f12e): one slider per arena - 0 = every building needs what its counterpart needs on
            # the typical TC map, 100 = the map's own class table (nothing stored). Table data: bridge buildings_read.
            bld_html = ''
            try:
                _bld = SRV['buildings_read'](room_id) if SRV.get('buildings_read') else None
            except Exception:
                _bld = None
            if not _bld:
                bld_html = '<p class="muted" style="max-width:640px;">The dial is shown here once the game server runs v968f12e or later.</p>'
            elif not _bld.get('ok'):
                bld_html = ('<p class="muted" style="max-width:640px;">No buildings table for this arena: '
                            + hesc(str(_bld.get('why') or 'no data')) + '.</p>')
            else:
                try:
                    _bt = max(0, min(100, int(overrides.get('bld_tough', 100))))
                except (TypeError, ValueError):
                    _bt = 100
                _bld_json = (json.dumps(_bld, separators=(',', ':')).replace('<', '\\u003c').replace('>', '\\u003e')
                             .replace('&', '\\u0026'))
                bld_html = (_BLD_DIAL_HTML.replace('__T__', str(_bt)).replace('__JSON__', _bld_json)
                            .replace('__EDITED__', ' &bull; <span style="color:#c60;">edited</span>' if 'bld_tough' in overrides else ''))
            # WAR DATE (v383): full date + opt-in checkbox. Default = settings_json override, else
            # the GAME_DEF's own date (via the date_read bridge), else the stock 22-Jun-1941.
            _wd_def = (22, 6, 1941)
            try:
                if SRV.get('date_read') and gdef:
                    _dr = SRV['date_read'](bytes(gdef))
                    if _dr:
                        _wd_def = _dr
            except Exception:
                _wd_def = (22, 6, 1941)
            war_on = bool(overrides.get('war_enabled'))
            war_d  = overrides.get('war_day',   _wd_def[0])
            war_m  = overrides.get('war_month', _wd_def[1])
            war_y  = overrides.get('war_year',  _wd_def[2])
            war_edited = ' &bull; <span style="color:#c60;">edited</span>' if 'war_enabled' in overrides else ''
            wardate_html = (
                '<label style="display:block; margin:12px 0; font-weight:bold;">'
                '<input type="checkbox" name="s_war_enabled" value="1"'
                + (' checked' if war_on else '') + '> Restrict planes to this war date'
                + war_edited + '</label>'
                '<div style="display:flex; gap:10px; align-items:flex-end;">'
                '<label style="font-size:0.85em; color:#333;">Day<br>'
                '<input type="number" min="1" max="31" name="s_war_day" value="' + hesc(str(war_d))
                + '" style="width:70px; padding:6px;"></label>'
                '<label style="font-size:0.85em; color:#333;">Month<br>'
                '<input type="number" min="1" max="12" name="s_war_month" value="' + hesc(str(war_m))
                + '" style="width:70px; padding:6px;"></label>'
                '<label style="font-size:0.85em; color:#333;">Year<br>'
                '<input type="number" min="1935" max="1955" name="s_war_year" value="' + hesc(str(war_y))
                + '" style="width:90px; padding:6px;"></label>'
                '</div>')
            # DATE, TIME & WEATHER (v948f5): the client's Options > Misc page is read-only for a
            # player - every value there is the arena's GAME_DEF [Reality]/[Weather] block. Defaults
            # come from the stored GAME_DEF (reality_read), overlaid with saved rw_* overrides.
            _rwb = {}
            try:
                if SRV.get('reality_read') and gdef:
                    _rwb = SRV['reality_read'](bytes(gdef)) or {}
            except Exception:
                _rwb = {}
            _rwv = dict(_rwb); _rwv.update({k: v for k, v in overrides.items() if k.startswith('rw_')})
            rw_on = bool(overrides.get('rw_enabled'))
            rw_edited = ' &bull; <span style="color:#c60;">edited</span>' if 'rw_enabled' in overrides else ''
            def _rwi(key, dflt=''):
                v = _rwv.get(key, dflt)
                return hesc('' if v is None else str(v), quote=True)
            def _rwnum(key, label, lo, hi, step=1, width=90, unit=''):
                return ('<label style="font-size:0.85em; color:#333;">' + label + '<br>'
                        '<input type="number" min="' + str(lo) + '" max="' + str(hi) + '" step="' + str(step) + '" '
                        'name="s_' + key + '" value="' + _rwi(key) + '" style="width:' + str(width) + 'px; padding:6px;">'
                        + (' <span style="color:#999;">' + unit + '</span>' if unit else '') + '</label>')
            def _rwsel(key, label, opts):
                cur = str(_rwv.get(key, ''))
                h = '<label style="font-size:0.85em; color:#333;">' + label + '<br><select name="s_' + key + '" style="padding:6px;">'
                for val, text in opts:
                    h += '<option value="' + str(val) + '"' + (' selected' if cur == str(val) else '') + '>' + hesc(text) + '</option>'
                return h + '</select></label>'
            _row = '<div style="display:flex; gap:12px; align-items:flex-end; flex-wrap:wrap; margin:8px 0;">'
            # the client's time spinners are LOGARITHMIC: the Time= value in WindParam is an exponent N
            # and the time is 2^N milliseconds (FUN_00728330: `shl esi, cl` then /3,600,000 for the
            # 'Nh Mm' label) - so the choices are powers of two, 4 s .. 18.6 h.
            def _rwdur(n):
                sec = (1 << n) / 1000.0
                if sec < 60: return '%d s' % round(sec)
                if sec < 3600: return '%.1f min' % (sec / 60)
                return '%dh %02dm' % (int(sec // 3600), int((sec % 3600) // 60))
            _rwtimes = [(n, _rwdur(n)) for n in range(12, 27)]
            for _tk in ('rw_wind_rot_time', 'rw_wind_osc_time'):
                try:
                    if _rwv.get(_tk) not in (None, '') and not (12 <= int(_rwv[_tk]) <= 26):
                        _rwv[_tk] = max(12, min(26, int(_rwv[_tk])))
                except (TypeError, ValueError):
                    pass
            _tzopts = [(m, ('UTC' if m == 0 else 'UTC%+03d:%02d' % (int(m / 60), abs(m) % 60))) for m in range(-720, 841, 30)]
            if _rwv.get('rw_tz') not in (None, '') and int(_rwv.get('rw_tz')) not in [m for m, _ in _tzopts]:
                _tzopts.append((int(_rwv.get('rw_tz')), 'UTC%+d min' % int(_rwv.get('rw_tz'))))
            reality_html = (
                '<label style="display:block; margin:12px 0; font-weight:bold;">'
                '<input type="checkbox" name="s_rw_enabled" value="1"' + (' checked' if rw_on else '') +
                '> Override the arena\'s date, time and weather' + rw_edited + '</label>'
                '<div style="color:#666; font-size:0.85em; margin:4px 0;">Date &amp; time</div>'
                + _row + _rwnum('rw_day', 'Day', 1, 31) + _rwnum('rw_month', 'Month', 1, 12)
                + _rwnum('rw_year', 'Year', 1900, 2000, 1, 90) + _rwnum('rw_hour', 'Hour', 0, 23)
                + _rwnum('rw_minute', 'Minute', 0, 59) + _rwsel('rw_tz', 'Time zone', _tzopts) + '</div>'
                + _row + _rwnum('rw_time_speed', 'Time speed', 0, 100, 0.1, 90, 'x')
                + _rwnum('rw_night_speed', 'Night speed', 0, 100, 0.1, 90, 'x')
                + _rwnum('rw_lat', 'Latitude', -90, 90, 0.01, 100, '&deg; N (negative = S)')
                + _rwnum('rw_lon', 'Longitude', -180, 180, 0.01, 100, '&deg; E (negative = W)') + '</div>'
                '<div style="color:#666; font-size:0.85em; margin:10px 0 4px;">Wind &mdash; speeds in m/s (the game shows mph: 2.0 m/s = 4.5 mph). Constant uses speed + direction; Const. rotating uses speed + rotation time; Oscill. rotating uses min/max speed + oscillation time + rotation time. The times are the game&#39;s own spinner steps (powers of two).</div>'
                + _row + _rwsel('rw_wind_type', 'Wind', [(0, 'Constant'), (1, 'Const. rotating'), (2, 'Oscill. rotating')])
                + _rwnum('rw_wind_speed', 'Speed', 0, 60, 0.1, 80, 'm/s') + _rwnum('rw_wind_dir', 'Direction', 0, 359, 1, 80, 'deg')
                + _rwsel('rw_wind_rot_time', 'Dir. rotation time', _rwtimes) + '</div>'
                + _row + _rwnum('rw_wind_min', 'Oscill. min speed', 0, 60, 0.1, 80, 'm/s')
                + _rwnum('rw_wind_max', 'Oscill. max speed', 0, 60, 0.1, 80, 'm/s')
                + _rwsel('rw_wind_osc_time', 'Oscillation time', _rwtimes) + '</div>'
                '<div style="color:#666; font-size:0.85em; margin:10px 0 4px;">Clouds</div>'
                + _row + _rwsel('rw_clouds_type', 'Clouds', [(0, 'No clouds'), (1, 'Cumulus'), (2, 'Stratus')])
                + _rwnum('rw_clouds_density', 'Density', 0, 100, 1, 80, '%')
                + _rwnum('rw_clouds_min', 'Min. height', 0, 20000, 1, 90, 'm') + _rwnum('rw_clouds_max', 'Max. height', 0, 20000, 1, 90, 'm')
                + '<label style="font-size:0.85em; color:#333;"><input type="checkbox" name="s_rw_rain" value="1"'
                + (' checked' if str(_rwv.get('rw_rain', 0)) in ('1', 'True') else '') + '> Rain'
                + ' <span style="color:#999;">(the game only allows rain with Stratus clouds)</span></label></div>'
                # v949f5 ARENA WORLD CLOCK: the server keeps the arena's time of day running from the start
                # time above (day at Time speed, 18:00-06:00 at Time speed x Night speed) and serves every
                # joiner the CURRENT time, so a fresh pilot gets the same dusk as the ones already flying.
                + '<div style="margin:6px 0;"><label style="font-size:0.85em; color:#333;"><input type="checkbox" name="s_clock_static" value="1"'
                + (' checked' if str(overrides.get('clock_static', '')) in ('1', 'True') else '')
                + '> Reset the clock to the start time on every arena entry'
                + ' <span style="color:#999;">(unticked = the arena clock runs on by itself; a joiner gets the current time of day. '
                  'The clock re-starts at an arena reset or the console\'s <code>clock &lt;room&gt; reset</code>.)</span></label></div>'
                # v962f5 DYNAMIC WEATHER: the server changes clouds / rain live (msg 137) every N minutes,
                # walking a clear -> scattered -> broken -> overcast -> rain -> storm ladder one rung at a time. server v968f13h: a
                # client that shows Cumulus gets the change only 30 s past his spawn (msg 137 right at a spawn crashed clients)
                + '<div style="margin:10px 0;"><label style="font-size:0.85em; color:#333;">Dynamic weather: change the clouds and rain every '
                + '<input type="number" name="s_weather_cycle" min="0" max="240" value="' + hesc(str(overrides.get('weather_cycle', '') or ''), quote=True) + '" '
                  'placeholder="0" style="width:70px; padding:4px;"> minutes'
                + ' <span style="color:#999;">(0 = fixed weather as set above. The live change goes to everyone in the arena at once - no re-entry - '
                  'and is announced as an AI line <code>WEATHER: ...</code>; it walks one step at a time between clear skies and a rain storm, '
                  'starting from the setting above. A pilot who enters gets the current weather with the arena; a pilot who has just spawned under '
                  'Cumulus clouds gets a change 30 seconds after his spawn (the game can crash when its clouds are replaced right at a spawn). '
                  'Console: <code>weather &lt;room&gt; status|clear|scattered|broken|overcast|rain|storm|reset</code>.)</span></label>'
                + '<label style="font-size:0.85em; color:#333; display:block; margin-top:6px;">Max wind for the dynamic weather: '
                + '<input type="number" name="s_weather_max_wind" min="0" max="60" step="0.5" value="' + hesc(str(overrides.get('weather_max_wind', '') or ''), quote=True) + '" '
                  'placeholder="8" style="width:70px; padding:4px;"> m/s'
                + ' <span style="color:#999;">(the cycle blows harder as the weather worsens - 2 m/s clear to 12 m/s storm - but never above this, so nobody is '
                  'blown off the runway; 8 m/s = 18 mph. 0 = the cycle leaves the wind as set above. The direction drifts up to 30&deg; per step.)</span></label></div>'
                # per-type field enabling, mirroring the client's own dialog: Constant = speed + direction;
                # Const. rotating = speed + rotation time; Oscill. rotating = min/max + oscillation + rotation
                '<script>(function(){var f=document.forms[0];function u(){var t=f.s_rw_wind_type.value;'
                'var on={s_rw_wind_speed:t!="2",s_rw_wind_dir:t=="0",s_rw_wind_rot_time:t!="0",'
                's_rw_wind_min:t=="2",s_rw_wind_max:t=="2",s_rw_wind_osc_time:t=="2",s_rw_rain:f.s_rw_clouds_type.value=="2"};'
                'for(var k in on){var e=f[k];if(e){e.disabled=!on[k];e.style.opacity=on[k]?"1":"0.45";}}}'
                'f.s_rw_wind_type.addEventListener("change",u);f.s_rw_clouds_type.addEventListener("change",u);'
                'f.addEventListener("submit",function(){for(var i=0;i<f.elements.length;i++)f.elements[i].disabled=false;});u();})();</script>')
            # RADAR (v949f5): the server-side radar-failure gate (peer planes beyond visual range are
            # relayed only inside a standing radar of the viewer's camp) + the GAME_DEF [Radar] block
            # the client draws the rings and tests its map icons with. Defaults from radar_read.
            _rdb = {}
            try:
                if SRV.get('radar_read') and gdef:
                    _rdb = SRV['radar_read'](bytes(gdef)) or {}
            except Exception:
                _rdb = {}
            _rdv = dict(_rdb); _rdv.update({k: v for k, v in overrides.items() if k.startswith('rd_')})
            rd_on = bool(overrides.get('rd_enabled'))
            rd_edited = ' &bull; <span style="color:#c60;">edited</span>' if ('rd_enabled' in overrides or 'radar_enabled' in overrides) else ''
            def _rdi(key, dflt=''):
                v = _rdv.get(key, dflt)
                return hesc('' if v is None else str(v), quote=True)
            def _rdnum(key, label, lo, hi, step=1, width=90, unit=''):
                return ('<label style="font-size:0.85em; color:#333;">' + label + '<br>'
                        '<input type="number" min="' + str(lo) + '" max="' + str(hi) + '" step="' + str(step) + '" '
                        'name="s_' + key + '" value="' + _rdi(key) + '" style="width:' + str(width) + 'px; padding:6px;">'
                        + (' <span style="color:#999;">' + unit + '</span>' if unit else '') + '</label>')
            def _rdsel(key, label, opts, cur):
                h = '<label style="font-size:0.85em; color:#333;">' + label + '<br><select name="s_' + key + '" style="padding:6px;">'
                for val, text in opts:
                    h += '<option value="' + str(val) + '"' + (' selected' if str(cur) == str(val) else '') + '>' + hesc(text) + '</option>'
                return h + '</select></label>'
            def _rdchk(key, label, note=''):
                return ('<label style="font-size:0.85em; color:#333;"><input type="checkbox" name="s_' + key + '" value="1"'
                        + (' checked' if str(_rdv.get(key, 0)) in ('1', 'True') else '') + '> ' + label
                        + (' <span style="color:#999;">' + note + '</span>' if note else '') + '</label>')
            _rg_en = str(overrides.get('radar_enabled', '') if overrides.get('radar_enabled', '') is not None else '')
            _rg_fr = str(overrides.get('radar_friends', '') if overrides.get('radar_friends', '') is not None else '')
            _rg_vis = overrides.get('radar_visual_m', '')
            radar_html = (
                '<div style="margin:8px 0 14px 0;">'
                + _row + _rdsel('radar_enabled', 'Radar failure (server gate)',
                                [('', 'Arena default (on in Territorial Combat)'), ('1', 'On'), ('0', 'Off')], _rg_en)
                + '<label style="font-size:0.85em; color:#333;">Always visible within<br>'
                  '<input type="number" min="1000" max="100000" step="500" name="s_radar_visual_m" value="'
                + hesc('' if _rg_vis in (None, '') else str(_rg_vis), quote=True)
                + '" placeholder="15000" style="width:100px; padding:6px;"> <span style="color:#999;">m of the pilot</span></label>'
                + _rdsel('radar_friends', 'Outside coverage, hide', [('', 'All aircraft (the game\'s rule)'), ('1', 'All aircraft'), ('0', 'Enemy aircraft only')], _rg_fr)
                + '<label style="font-size:0.85em; color:#333;">Under the radar below<br>'
                  '<input type="number" min="0" max="5000" step="10" name="s_radar_agl_m" value="'
                + hesc('' if overrides.get('radar_agl_m', '') in (None, '') else str(overrides.get('radar_agl_m')), quote=True)
                + '" placeholder="150" style="width:90px; padding:6px;"> <span style="color:#999;">m above terrain (500 ft = 152 m)</span></label>'
                + '</div>'
                + '<label style="font-size:0.9em;">'
                '<input type="checkbox" name="s_rd_enabled" value="1"' + (' checked' if rd_on else '') +
                '> Override the arena\'s [Radar] block (rings and map icons on the client)' + rd_edited + '</label>'
                + _row + _rdnum('rd_always_vis', 'Always visible range', 0, 100000, 100, 100, 'm')
                + _rdnum('rd_range_mult', 'Radar range multiplier', 0.1, 10, 0.1, 80, 'x (Antenna 50 km)')
                + _rdnum('rd_above_terrain', 'Under the radar below', 0, 5000, 10, 90, 'm above terrain')
                + _rdsel('rd_show_range', 'Draw rings for', [(0, 'none'), (1, 'friends'), (2, 'enemies'), (3, 'all')], _rdv.get('rd_show_range', 3))
                + '</div>' + _row
                + _rdchk('rd_works', 'Radar works', '(off = no radar layer at all)')
                + _rdchk('rd_apply_local', 'Low flyers under the radar', '(hides planes beyond the always-visible range that fly below the level above)')
                + '</div></div>')
            # TOURNAMENT (v952f5): the arena-creation dialog's Tournament group, served into the GAME_DEF
            # [Tournament] block (tn_* keys; '' = template value). Defaults from tournament_read.
            _tnb = {}
            try:
                if SRV.get('tournament_read') and gdef:
                    _tnb = SRV['tournament_read'](bytes(gdef)) or {}
            except Exception:
                _tnb = {}
            _tnv = dict(_tnb); _tnv.update({k: v for k, v in overrides.items() if (k.startswith('tn_') or k.startswith('ev_')) and v not in (None, '')})
            tn_edited = ' &bull; <span style="color:#c60;">edited</span>' if any(k.startswith('tn_') for k in overrides) else ''
            ev_edited = ' &bull; <span style="color:#c60;">edited</span>' if any(k.startswith('ev_') for k in overrides) else ''
            def _tnchk(key, label, note=''):
                return ('<label style="font-size:0.85em; color:#333;"><input type="checkbox" name="s_' + key + '" value="1"'
                        + (' checked' if str(_tnv.get(key, 0)) in ('1', 'True') else '') + '> ' + label
                        + (' <span style="color:#999;">' + note + '</span>' if note else '') + '</label>')
            def _tnnum(key, label, lo, hi, unit=''):
                v = _tnv.get(key, '')
                return ('<label style="font-size:0.85em; color:#333;">' + label + '<br>'
                        '<input type="number" min="' + str(lo) + '" max="' + str(hi) + '" step="1" name="s_' + key
                        + '" value="' + hesc('' if v is None else str(v), quote=True) + '" style="width:80px; padding:6px;">'
                        + (' <span style="color:#999;">' + unit + '</span>' if unit else '') + '</label>')
            tournament_html = (
                '<div style="margin:8px 0 14px 0;">' + _row
                + _tnchk('tn_enabled', '<b>Tournament mode enabled</b>', tn_edited)
                + _tnnum('tn_lives', 'Number of lives', 0, 99, '(0 = unlimited)')
                + _tnchk('tn_ghosting', 'Ghosting', '(out of lives = fly on as a ghost)')
                + '</div>' + _row
                + _tnnum('tn_start_delay', 'Joining window', 0, 240, 'min from the start (0 = open until the host closes it / starts the fight)')
                + _tnnum('tn_shoot_delay', 'Shooting starts', 0, 240, 'min after joining closes')
                + _tnchk('tn_allow_tabbing', 'Allow tabbing out', '(exiting to HQ does not cost a life)')
                + _tnchk('tn_last_is_winner', 'Last one flying wins', '(the server announces the winner)')
                + '</div>'
                + '<div style="margin:14px 0 6px 0; font-weight:bold;">Event mode (weapons lock)' + ev_edited + '</div>' + _row
                + _tnchk('ev_enabled', '<b>Event mode: locked until the host starts the event</b>',
                         '(##StartEvent / <code>event start &lt;room&gt;</code> frees them, <code>event stop &lt;room&gt;</code> locks again; off = no event timers at all)')
                + _tnnum('ev_start_delay', 'Unlock', 0, 240, 'min after the event start')
                + _tnchk('ev_fly_button', 'Fly button enabled from the start', '(untick = greyed until ##FlyEnable / <code>event fly on</code>; only with event mode)')
                + '</div>' + _row
                + _tnchk('ev_engines', 'Engines free while locked (weapons-only lock)',
                         '(tick = pilots can start engines and fly at once; guns, rockets, bombs and supplies refuse until the fight. '
                         'Untick = engines are locked too - a held start)')
                + '</div>' + _row
                + _tnnum('ev_length', 'Event length', 0, 1440, 'min from the start of the fight (0 = until ended by hand); the server ends it: tournament finished, weapons locked')
                + '</div>' + _row
                # v968f10n: a server-side rule, independent of tournament and event mode
                + _tnchk('ev_bail_death', '<b>Bail-out counts as a death</b>',
                         '(a pilot who bails out loses his pilot as well as the plane, whatever plane he leaves and wherever he lands - '
                         'and in a tournament a life. Untick = the pilot is safe unless captured or killed under the canopy. '
                         'Works with or without tournament / event mode; takes effect at the next bail-out)')
                + '</div>'
                + '<div style="margin:14px 0 6px 0; font-weight:bold;">Event script (scoring rules, objectives, victory)</div>'
                + '<p style="color:#888; font-size:0.85em; max-width:640px;">JSON. Scoring starts when the fight starts '
                  '(<code>event fight</code>, or the tournament countdown) and ends with the event length or <code>event end</code>; '
                  'every award is announced, a progress report goes out every <code>report_min</code> minutes, and the team with the '
                  'most points (or kills) wins. Team keys: US GB SU GE JP. Point keys: kill_fighter, kill_bomber, kill_any, '
                  'scene_trigger, scene_capture, capture_specific {\"scene\": pts}, hold_specific {\"scene\": pts per minute}, '
                  'scene_damage (per 1 %), damage_specific {\"scene\": pts per 1 %}, bridge, tank, train, troops_drop, supply_delivered / supply_airdrop (per tonne), supply_specific {\"scene\": pts per tonne}, building_repaired; objectives: '
                  'chute_on_target (target pilot, radius_m, points), kill_target = fox hunt (target pilot, points). mode: team (default) or personal - in a personal event every pilot scores for themselves and the top pilot wins. Leave empty for no script.</p>'
                + EVS_BUILDER_HTML
                + '<div style="font-size:0.85em; margin-top:6px;"><b>JSON</b> (what is saved - edit by hand or use the builder above; the form follows what you type here, '
                + '<a href="#" onclick="ebLoad();return false;">&uarr; reload the form from this box</a>)</div>'
                + '<textarea name="s_ev_script" rows="14" spellcheck="false" style="width:100%; max-width:720px; font-family:monospace; font-size:0.85em; padding:6px;">'
                + hesc(str(overrides.get('ev_script', '') or '')) + '</textarea>'
                + '<details style="margin:8px 0;"><summary style="cursor:pointer; color:#2c5f8a;">Example scripts (click to copy from)</summary>'
                + '<p style="margin:6px 0 2px;"><b>Battle of Britain</b> - two teams, different objectives and point tables</p>'
                + '<pre style="background:#f4f6f8; padding:8px; font-size:0.8em; overflow:auto;">' + hesc(EVS_EX_BOB) + '</pre>'
                + '<p style="margin:6px 0 2px;"><b>Pin Point Parachuting</b> - personal event: bail out and land on the plane of PPS@HQ</p>'
                + '<pre style="background:#f4f6f8; padding:8px; font-size:0.8em; overflow:auto;">' + hesc(EVS_EX_PPS) + '</pre>'
                + '<p style="margin:6px 0 2px;"><b>Capture the front</b> - one shared table for every team, a key scene</p>'
                + '<pre style="background:#f4f6f8; padding:8px; font-size:0.8em; overflow:auto;">' + hesc(EVS_EX_TC) + '</pre>'
                + '<p style="margin:6px 0 2px;"><b>Fox hunt</b> - personal event: whoever shoots down FOX@FA scores a point; half a point per ordinary kill</p>'
                + '<pre style="background:#f4f6f8; padding:8px; font-size:0.8em; overflow:auto;">' + hesc(EVS_EX_FOX) + '</pre>'
                + '</details>'
                + '</div>')
            # FIGHTERS ONLY (v391): opt-in checkbox. The game server hides every non-fighter
            # (bombers, attackers, transports - the BOMBER_PLANE_IDS scoring classification)
            # via the same camp-7/byte0 mechanism as the war-date filter.
            fo_on = bool(overrides.get('fighters_only'))
            fo_edited = ' &bull; <span style="color:#c60;">edited</span>' if 'fighters_only' in overrides else ''
            fighters_html = (
                '<label style="display:block; margin:12px 0; font-weight:bold;">'
                '<input type="checkbox" name="s_fighters_only" value="1"'
                + (' checked' if fo_on else '') + '> Fighters only'
                + fo_edited + '</label>')
            # EXIT = CRASH (v400f5): opt-in checkbox. When ON, leaving the plane while airborne
            # counts as a crash/death; the pilot must land (and be undamaged) to exit for free.
            # When OFF (default), an undamaged in-flight exit is a clean bug-out - no death.
            ec_on = bool(overrides.get('exit_is_crash'))
            ec_edited = ' &bull; <span style="color:#c60;">edited</span>' if 'exit_is_crash' in overrides else ''
            exitcrash_html = (
                '<label style="display:block; margin:12px 0; font-weight:bold;">'
                '<input type="checkbox" name="s_exit_is_crash" value="1"'
                + (' checked' if ec_on else '') + '> Exit while airborne counts as a crash'
                + ec_edited + '</label>')
            # HOT GUNS BY RANK (2026-12-14, game server v968f13b): the rookie arena. rank_guns 1/0, rank_guns_max = the highest
            # rank index whose accounts keep hot guns (3 = First Lieutenant).
            _rg_on = str(overrides.get('rank_guns', '')).strip().lower() in ('1', 'true', 'on', 'yes')
            try:
                _rg_max = max(0, min(len(RANK_GUNS_NAMES) - 1, int(overrides.get('rank_guns_max', 3))))
            except (TypeError, ValueError):
                _rg_max = 3
            rankguns_html = (
                '<label style="display:block; margin:12px 0; font-weight:bold;">'
                '<input type="checkbox" name="s_rank_guns" value="1"' + (' checked' if _rg_on else '') + '> '
                'Hot guns only for accounts whose pilots are all at or below this rank'
                + (' &bull; <span style="color:#c60;">on</span>' if _rg_on else '') + '</label>'
                '<label style="display:block; margin:6px 0 12px;">Highest rank with hot guns<br>'
                '<select name="s_rank_guns_max" style="padding:7px; margin-top:3px; min-width:240px;">'
                + ''.join('<option value="%d"%s>%s</option>' % (i, ' selected' if i == _rg_max else '', nm) for i, nm in enumerate(RANK_GUNS_NAMES))
                + '</select></label>')
            # SHOW GROUND OBJECTS (v719f5): the map draws tank / train / soldier icons only when this
            # [UI] flag is set. The templates ship it OFF; default ON here (checked when unset).
            _sgo_key = 'show_ground_objects'
            _sgo_on = bool(int(overrides.get(_sgo_key, 1))) if _sgo_key in overrides else True
            _sgo_edited = ' &bull; <span style="color:#c60;">edited</span>' if _sgo_key in overrides else ''
            showground_html = (
                '<label style="display:block; margin:12px 0; font-weight:bold;">'
                '<input type="checkbox" name="s_show_ground_objects" value="1"'
                + (' checked' if _sgo_on else '') + '> Show tanks / trains / soldiers on the map'
                + _sgo_edited + '</label>')
            # MAP ICONS, EACH KIND BY ITSELF (v968f13o): the server leaves a kind out of what it sends a pilot's maps.
            # settings mapicon_<kind> = 'own' | 'off' (absent = everybody), mapicon_all = every kind at once.
            _mi_opt = {'': 'Shown to everybody', 'own': 'Own team only', 'off': 'Hidden'}
            _mi_rows = (('tanks', 'Tank columns', ('', 'own', 'off'), ''),
                        ('troops', 'Paratroops', ('', 'own', 'off'), ''),
                        ('vehicles', 'Road convoys and vehicles', ('', 'own', 'off'), 'lorries, AA and Flak cars'),
                        ('trains', 'Supply trains', ('', 'off'), 'the big map shows a team its own trains only'),
                        ('ships', 'Ships and ship groups', ('', 'own', 'off'), 'task groups, sea convoys, single ships; also the ships on the HQ map'),
                        ('subs', 'U-boats', ('', 'own', 'off'), 'a submerged boat is on her own side&#39;s map only, whatever is set here'),
                        ('carriers', 'Carriers (floating airfields)', ('', 'own'), 'never hidden from their own team: it spawns on them'),
                        ('planes', 'Friendly planes on the big map', ('', 'off'), 'the big map never shows enemy planes'))
            def _mi_sel(_k, _opts):
                _v = str(overrides.get('mapicon_' + _k, '') or '')
                return ('<select name="s_mapicon_' + _k + '" style="padding:4px; min-width:170px;">'
                        + ''.join('<option value="%s"%s>%s</option>' % (_o, ' selected' if _o == _v else '', _mi_opt[_o]) for _o in _opts)
                        + '</select>' + (' &bull; <span style="color:#c60;">edited</span>' if ('mapicon_' + _k) in overrides else ''))
            showground_html += (
                '<div style="margin:6px 0 14px; max-width:640px;">'
                '<div style="font-weight:bold; margin-bottom:4px;">Each kind of icon by itself</div>'
                '<p style="color:#888; font-size:0.85em; margin:0 0 8px;">The tick above is the game&#39;s own all-or-nothing switch for '
                'tanks, trains and soldiers. Here every kind is set by itself, and for one team only if you like: '
                '<b>Own team only</b> shows a pilot the icons of his own side and leaves the enemy&#39;s to be found (carrier battles). '
                'The server simply does not send the hidden icons, so it works for every client. The in-flight map follows within one '
                'map refresh (about half a minute, nobody has to re-enter); the ships on the HQ map follow the next time the arena is entered. '
                'A ship a pilot gets close enough to see is on his game from then on, hidden or not. Console: <code>mapicons &lt;room&gt;</code>.</p>'
                '<table style="border-collapse:collapse; font-size:0.95em;">'
                + ''.join('<tr><td style="padding:3px 14px 3px 0;">' + _lbl + '</td><td style="padding:3px 10px 3px 0;">' + _mi_sel(_k, _opts)
                          + '</td><td style="color:#888; font-size:0.85em;">' + _note + '</td></tr>' for _k, _lbl, _opts, _note in _mi_rows)
                + '<tr><td style="padding:9px 14px 3px 0; font-weight:bold;">All of the above at once</td><td style="padding:9px 10px 3px 0;">'
                + '<select name="s_mapicon_all" style="padding:4px; min-width:170px;">'
                + ''.join('<option value="%s"%s>%s</option>' % (_o, ' selected' if _o == str(overrides.get('mapicon_all', '') or '') else '', _l)
                          for _o, _l in (('', 'As set in each row'), ('own', 'Own team only'), ('off', 'Hidden')))
                + '</select>' + (' &bull; <span style="color:#c60;">edited</span>' if 'mapicon_all' in overrides else '')
                + '</td><td style="color:#888; font-size:0.85em; padding-top:9px;">overrides every row while it is set (carriers stay with their own team)</td></tr>'
                '</table></div>')
            # SCORING (v404f5): per-arena override of the category-decided scoring mode.
            # '' / absent = decided by the Title/category; 'ffa'/'tc' force that value column;
            # 'none' turns global scoring off for this arena. The game server checks this key
            # FIRST, so it wins over the category.
            sm = str(overrides.get('scoring_mode', '') or '')
            sm_edited = ' &bull; <span style="color:#c60;">edited</span>' if 'scoring_mode' in overrides else ''
            _cl = (str(category) or '').lower()
            _ref_sc = _scoring_ref() or {}
            _ev_col = str(_ref_sc.get('modes', {}).get('events_table', 'ffa')).upper()
            if 'dogfight' in _cl:      eff = 'FFA values'
            elif 'territorial' in _cl: eff = 'TC values'
            elif 'event' in _cl:       eff = 'Events (' + _ev_col + ' values)'
            else:                      eff = 'no global scoring'
            def _sm_opt(v, label):
                s = ' selected' if sm == v else ''
                return '<option value="' + v + '"' + s + '>' + label + '</option>'
            scoring_html = (
                '<label style="display:block; margin:12px 0;">Scoring mode' + sm_edited + '<br>'
                '<select name="s_scoring_mode" style="padding:7px; margin-top:3px; min-width:340px;">'
                + _sm_opt('',     'Default - by Title/category (currently: ' + eff + ')')
                + _sm_opt('ffa',  'Force FFA values')
                + _sm_opt('tc',   'Force TC values')
                + _sm_opt('events', 'Force Events board')
                + _sm_opt('none', 'Force NO global scoring')
                + '</select></label>')
            # TC ECONOMY (v960f5c): production, supplies, trains, tank battalions - its own switch,
            # independent of which ladder the arena scores on (a Battle of Britain event arena is a TC
            # world scored on the Events board).
            _eco = str(overrides.get('economy', '') or '').lower()
            def _eco_opt(v, label):
                return '<option value="' + v + '"' + (' selected' if _eco == v else '') + '>' + label + '</option>'
            scoring_html += (
                '<label style="display:block; margin:12px 0;">Territorial Combat economy<br>'
                '<select name="s_economy" style="padding:7px; margin-top:3px; min-width:340px;">'
                + _eco_opt('',    'Auto - on when the arena scores on the TC board (currently: ' + ('ON' if (sm == 'tc' or (sm == '' and 'territorial' in _cl)) else 'off') + ')')
                + _eco_opt('on',  'On - production, supplies, trains, tank battalions, country scores')
                + _eco_opt('off', 'Off - arcade: full service at every field, no AI ground war')
                + '</select></label>'
                # v968f5z: same-side kills. Default follows the arena's camps block exactly as the
                # client does (one alliance group = free-for-all, everyone hostile, kills count).
                + '<label style="display:block; margin:12px 0;">Same-side kills<br>'
                '<select name="s_team_kills" style="padding:7px; margin-top:3px; min-width:340px;">'
                + ''.join('<option value="' + v + '"' + (' selected' if str(overrides.get('team_kills', '') or '').lower() == v else '') + '>' + l + '</option>'
                          for v, l in (('', 'Default - from the arena camps (one alliance group = free-for-all, kills count)'),
                                       ('everyone', 'Everyone is a target - same-side kills count'),
                                       ('teams', 'Teams - a same-side kill is a death with no credit')))
                + '</select></label>'
                '<p class="muted" style="margin:-6px 0 12px; max-width:640px;">Needs the terrain\'s map data '
                '(trn_tables / scene profiles, rails for trains - see ADDING_A_MAP.md). Pilots inside the arena '
                'see the change at their next spawn; trains and production start within a minute.</p>')
            # TC WIN / RESET (v640f5): tc_win_mode + a Reset button (calls the game server's arena_reset)
            _wm = str(overrides.get('tc_win_mode', 'off') or 'off').lower()
            if _wm == 'wipeout':
                _wm = 'eliminated'                 # v933f5: the old mode name maps to the new rule
            def _wm_opt(v, label):
                s = ' selected' if _wm == v else ''
                return '<option value="' + v + '"' + s + '>' + label + '</option>'
            winmode_html = (
                '<label style="display:block; margin:12px 0;">Win condition<br>'
                '<select name="s_tc_win_mode" style="padding:7px; margin-top:3px; min-width:340px;">'
                + _wm_opt('off', 'Off - the arena runs until reset by hand')
                + _wm_opt('all', 'One country owns every scene -> it has won, arena resets')
                + _wm_opt('eliminated', 'One country is eliminated (has no scenes left) -> the country holding the most scenes has won, arena resets')
                + _wm_opt('carrier', 'Carrier battle: one country owns every scene -> it has won if its carrier is afloat, a DRAW if its carrier is lost; arena resets')
                + _wm_opt('carrier_sunk', 'Carrier battle, enemy carrier must be sunk too: as above, but the round goes on while an enemy carrier is afloat')
                + '</select></label>'
                '<p class="muted" style="margin:-4px 0 12px; max-width:640px;">The two <em>carrier battle</em> rules (v968f12g) need a carrier group for '
                'each country in the arena\'s Naval task groups (Flight &amp; ground tab). A country\'s carrier is lost when the flagship of '
                'every carrier group it has is destroyed. Give each group <code>"respawn": false</code> in the script, or a sunk carrier is '
                'back after the respawn wait and counts as afloat again. A country without a carrier group is judged on the scenes alone. '
                'Checked once a minute; the game server must run v968f12g or later.</p>'
                '<div style="margin:8px 0 16px;"><a href="/admin/arena_reset?room=' + str(room_id) + '" '
                'onclick="return confirm(\'Reset this arena now? Everyone in it is sent back to the lobby after a 3 s countdown.\');" '
                'class="btn-red" style="padding:8px 18px;">Reset arena now</a>'
                ' &nbsp; <a href="/admin/arena_reset?room=' + str(room_id) + '&winner=ask" style="color:#666;">announce a winner first...</a></div>')
            # TEAM ROTATION (v968f10k): after a victory the countries change places on the map
            _rot_on = str(overrides.get('rot_enabled', '') or '').strip().lower() in ('1', 'true', 'on', 'yes')
            _rot_mode = str(overrides.get('rot_mode', 'clockwise') or 'clockwise').lower()
            if _rot_mode not in ('clockwise', 'anticlockwise', 'random'):
                _rot_mode = 'clockwise'
            _rot_st = {}
            try:
                if SRV.get('rotation_read'):
                    _rot_st = SRV['rotation_read'](room_id) or {}
            except Exception:
                _rot_st = {}
            _rot_lines = [str(x) for x in (_rot_st.get('lines') or [])]
            winmode_html += (
                '<h3>Team rotation</h3>'
                '<p style="color:#888; font-size:0.85em; max-width:560px;">When a round ends with a victory the countries change '
                'places on the map for the next round: each country takes over all the start territories (airfields, factories, '
                'everything) of another one. The planes stay with their country. <em>Clockwise</em> and <em>anti-clockwise</em> go '
                'round the map as it is drawn (north up); <em>random</em> draws a new place for every country; with two countries '
                'every choice is a swap. Only a reset <strong>with a winner</strong> rotates (the win condition above, or '
                '<em>announce a winner first</em>); the plain Reset button keeps the positions. Untick the box and the next reset '
                'puts everybody back where the arena was built.</p>'
                '<label style="display:block; margin:12px 0;"><input type="checkbox" name="s_rot_enabled" value="1"'
                + (' checked' if _rot_on else '') + '> Rotate the teams after a victory</label>'
                '<label style="display:block; margin:12px 0;">Direction<br>'
                '<select name="s_rot_mode" style="padding:7px; margin-top:3px; min-width:340px;">'
                + ''.join('<option value="' + v + '"' + (' selected' if _rot_mode == v else '') + '>' + l + '</option>'
                          for v, l in (('clockwise', 'Clockwise - every country moves to the next position clockwise'),
                                       ('anticlockwise', 'Anti-clockwise - every country moves to the next position anti-clockwise'),
                                       ('random', 'Random - a new position for every country, drawn at each victory')))
                + '</select></label>'
                + ('<pre style="background:#f4f4f4; border:1px solid #ddd; padding:8px 10px; max-width:860px; overflow-x:auto; '
                   'font-size:0.85em;">' + hesc('\n'.join(_rot_lines)) + '</pre>' if _rot_lines else
                   '<p class="muted" style="max-width:640px;">Positions are shown here once the game server runs v968f10k or later.</p>')
                + ('<p class="muted" style="max-width:640px;">This terrain has no scene table in mapdata (trn_tables) - the countries '
                   'are ordered by number, not by their place on the map.</p>' if (_rot_lines and not _rot_st.get('geometry', True)) else '')
                + ('<p class="muted" style="max-width:640px;">Fewer than two countries start with territory on this map - nothing to rotate.</p>'
                   if (_rot_lines and int(_rot_st.get('teams', 0) or 0) < 2) else ''))
            # MAP ROTATION (v968f13p): after a victory the arena moves on to the next map of its list.
            # settings maprot_enabled (1) + maprot_list ([terrain numbers]); the server keeps which map the arena is on.
            _mr = {}
            try:
                if SRV.get('maprot_read'):
                    _mr = SRV['maprot_read'](room_id) or {}
            except Exception:
                _mr = {}
            _mr_on = str(overrides.get('maprot_enabled', '') or '').strip().lower() in ('1', 'true', 'on', 'yes')
            _mr_nm = {int(m.get('id')): str(m.get('name')) for m in (_mr.get('maps') or [])}
            _mr_ids = [i for i in (overrides.get('maprot_list') or []) if isinstance(i, int)]
            _mr_txt = ', '.join(_mr_nm.get(i, str(i)) for i in _mr_ids)
            _mr_fit = [m for m in (_mr.get('maps') or []) if m.get('ok')]
            _mr_not = [m for m in (_mr.get('maps') or []) if not m.get('ok')]
            winmode_html += (
                '<h3>Map rotation</h3>'
                '<p style="color:#888; font-size:0.85em; max-width:640px;">After a victory the arena is rebuilt on the <b>next map of the list</b> '
                'below, in order, and round again from the first. The pilots are told in the arena, leave to the lobby with the reset as always, '
                'and load the new map when they come back in. Only a reset <strong>with a winner</strong> moves on (the win condition above, or '
                '<em>announce a winner first</em>); the plain Reset button keeps the map. Untick the box and the next reset takes the arena back '
                'to the map it was built on. Works together with the team rotation. The arena&#39;s own naval task-group script belongs to its '
                'home map: on the other maps each map&#39;s own script is used - except a script that switches the task groups off '
                '(<code>{&quot;enabled&quot;: false, &quot;groups&quot;: []}</code>), which holds on every map (server v968f13t). '   # 2026-12-18 (l)
                'Console: <code>maprot &lt;room&gt;</code>, and '
                '<code>maprot &lt;room&gt; next</code> to change the map now.</p>'
                + ('<p style="max-width:640px;">This arena is on <b>' + hesc(str(_mr.get('now_name', '?'))) + '</b>'
                   + ((' (built on ' + hesc(str(_mr.get('home_name', '?'))) + ')') if _mr.get('now') != _mr.get('home') else ' (the map it was built on)')
                   + ((' &mdash; <b>next round: ' + hesc(_mr_nm.get(int(_mr['pending']), str(_mr['pending']))) + '</b>') if _mr.get('pending') else '')
                   + ((' &mdash; teams with ground: ' + hesc(str(_mr.get('teams')))) if _mr.get('teams') else '') + '.</p>' if _mr else
                   '<p class="muted" style="max-width:640px;">The map the arena is on is shown here once the game server runs v968f13p or later.</p>')
                + '<label style="display:block; margin:12px 0;"><input type="checkbox" name="s_maprot_enabled" value="1"'
                + (' checked' if _mr_on else '') + '> Change the map after a victory</label>'
                '<label style="display:block; margin:12px 0;">Maps, in order (names or numbers, separated by commas)<br>'
                '<input type="text" name="s_maprot_list" value="' + hesc(_mr_txt) + '" placeholder="Terra Nova, Classic_II, Classic_III_Snow" '
                'style="padding:7px; margin-top:3px; width:100%; max-width:640px;"></label>'
                + ('<p class="muted" style="max-width:640px; font-size:0.85em;"><b>Maps this arena can rotate to</b> (the same countries start '
                   'with ground as on its own map): ' + hesc(', '.join(str(m.get('name')) for m in _mr_fit)) + '.'
                   + (' <b>Not these</b> (a team would start with nothing, or countries that do not play here would hold scenes): '
                      + hesc(', '.join(str(m.get('name')) for m in _mr_not)) + '.' if _mr_not else '') + '</p>' if _mr.get('maps') else ''))
            # RUNWAY CRATERS (v686f5): per-arena CratersVanishDelay (minutes) / CratersVanishNumber
            _cvd = overrides.get('craters_vanish_min', '')
            _cvn = overrides.get('craters_vanish_max', '')
            _cv_def = (SRV.get('craters_defaults') or (lambda: (10, 40)))()
            craters_html = (
                '<label style="display:block; margin:10px 0;">Craters vanish tick (minutes between ticks)<br>'
                '<input type="number" name="s_craters_vanish_min" min="1" max="120" value="' + hesc(str(_cvd), quote=True) + '" '
                'placeholder="' + str(_cv_def[0]) + '" style="width:120px; padding:6px;"></label>'
                '<label style="display:block; margin:10px 0;">Crater volume removed per tick<br>'
                '<input type="number" name="s_craters_vanish_max" min="1" max="1000" value="' + hesc(str(_cvn), quote=True) + '" '
                'placeholder="' + str(_cv_def[1]) + '" style="width:120px; padding:6px;"></label>'
                '<p class="muted" style="margin:4px 0 12px; max-width:640px;">Every tick, each map square removes '
                '<b>volume-per-tick</b> from its <b>oldest craters first</b> (whole craters, the last one partly). A 500 lb crater is '
                '10 volume, a 1,000 lb one 15. So a bombed square clears at <b>volume &divide; minutes</b> per minute, and the n-th '
                'oldest crater lasts about <b>n &times; 10 &divide; volume &times; minutes</b>. For 15 &times; 500 lb on one runway: '
                '1 min / 5 &rarr; first gone at 2 min, last at 30; 1 min / 10 &rarr; one crater a minute; 2 min / 4 &rarr; last one at 75 min; '
                '10 min / 40 &rarr; four craters at the first tick.</p>')
            # SUPPLY TRAINS PER TEAM (v959f5): trains_per_camp - the floor of supply trains each
            # team runs (one per rail line is always guaranteed on top of it).
            _tpc = overrides.get('trains_per_camp', '')
            craters_html += (
                '<label style="display:block; margin:10px 0;">Supply trains per team<br>'
                '<input type="number" name="s_trains_per_camp" min="0" max="12" value="' + hesc(str(_tpc), quote=True) + '" '
                'placeholder="3" style="width:120px; padding:6px;"></label>'
                '<p class="muted" style="margin:4px 0 12px; max-width:640px;">Every team gets at least this many supply trains '
                '(default 3), and in any case one per rail line it holds. Trains start at the team\'s depots (factory, port, rail '
                'yard nearest its bomber field), its front airfields and halfway between, on each line in turn. Stations are only '
                'scenes that store or produce something - AA sites and villages are passed through. 0 = no supply trains in this arena. '
                'Needs a rails file for the terrain (rails_trnNN.json).</p>')
            # SUPPLY MODE (v964f5): trains (classic TC), road convoys of lorries, or both; convoy cadence
            # and the on-demand rule (a scene whose stores are shot up calls a convoy).
            _smode = str(overrides.get('supply_mode', 'train') or 'train').lower()
            def _sm_opt(v, label):
                return '<option value="' + v + '"' + (' selected' if _smode == v else '') + '>' + label + '</option>'
            _cvm = overrides.get('convoy_minutes', '')
            _cod = overrides.get('convoy_on_demand', 'on')
            craters_html += (
                '<label style="display:block; margin:10px 0;">Supply traffic<br>'
                '<select name="s_supply_mode" style="padding:7px; margin-top:3px; min-width:340px;">'
                + _sm_opt('train', 'Trains only (classic Territorial Combat; lorries only as the on-demand safety net below)')
                + _sm_opt('car',   'Road convoys only (lorry columns with AA escort, depot to scene overland)')
                + _sm_opt('both',  'Trains and road convoys')
                + '</select></label>'
                '<label style="display:block; margin:10px 0;">Convoy every (minutes, per team)<br>'
                '<input type="number" name="s_convoy_minutes" min="2" max="120" value="' + hesc(str(_cvm), quote=True) + '" '
                'placeholder="10" style="width:120px; padding:6px;"></label>'
                '<label style="display:block; margin:10px 0;">Convoy escort (the cars that shoot back)<br>'
                '<select name="s_convoy_escort" style="padding:7px; margin-top:3px; min-width:340px;">'
                + ''.join('<option value="' + v + '"' + (' selected' if str(overrides.get('convoy_escort', 'both') or 'both').lower() == v else '') + '>' + l + '</option>'
                          for v, l in (('both', 'AA car in front and Flak car at the tail (default)'), ('aa', 'AA car only (machine guns)'),
                                       ('flak', 'Flak car only'), ('none', 'No escort - lorries alone')))
                + '</select></label>'
                '<p class="muted" style="margin:-6px 0 12px; max-width:640px;">The escorts\' guns are driven by each pilot\'s own client '
                'and obey the AA / Flak gunner sliders on the Game Settings tab (there is no separate car-gun setting in the game); this '
                'knob decides how many guns a convoy brings.</p>'
                '<label style="display:block; margin:10px 0;"><input type="checkbox" name="s_convoy_on_demand" value="1"'
                + (' checked' if str(_cod).lower() in ('1', 'on', 'true', 'yes') else '') + '> '
                'On-demand convoys (works in every mode, trains-only included): a scene whose fuel/ammo/metal store falls '
                'below 35% - bombed or drained by refuelling - or whose storage has been destroyed, calls a convoy from the '
                'best friendly depot within 120 km, whatever the trains are doing (one per scene per 10 min, 2 per team at once; '
                'a bombed-out field also gets the metal to rebuild its tanks)</label>'
                '<p class="muted" style="margin:4px 0 12px; max-width:640px;">A convoy is a WWII-style road serial: an AA lorry '
                'in front, 2-6 cargo lorries (fuel tankers 3,000 kg, ammunition 3,000 kg, box lorry 2,500 kg metal) at 60 m '
                'interval, a Flak lorry at the tail, 40 km/h overland from depot to scene (the tank driver: path-finding around obstacles). It unloads at the '
                'depot, waits a minute and drives home empty - a target both ways; every lorry destroyed is cargo the front '
                'does not get. Teams hear their own convoys on the AI channel. Needs the car classes in tank_tables.json.</p>')
            # CARRIER AIRCRAFT (v968f11c): the client's own rule, [PlaneSettings] CarrierLandingReal.
            _cpl = str(overrides.get('carrier_planes', '') or '').lower()
            craters_html += (
                '<label style="display:block; margin:14px 0 4px;">Aircraft allowed on carriers<br>'
                '<select name="s_carrier_planes" style="padding:7px; margin-top:3px; min-width:340px;">'
                + ''.join('<option value="' + v + '"' + (' selected' if _cpl == v else '') + '>' + l + '</option>'
                          for v, l in (('', 'As the arena template has it (any carrier-capable plane)'),
                                       ('navy', 'Navy aircraft only'),
                                       ('any', 'Any carrier-capable plane (everything except the nine heavy bombers)')))
                + '</select></label>'
                '<p class="muted" style="margin:4px 0 12px; max-width:640px;">With "Navy aircraft only" the game itself will not let a pilot make a '
                'carrier his start field in any other plane, skips carriers when he steps through the fields, and marks those planes in the '
                'hangar list. Navy aircraft are the 22 types the game\'s own plane files flag as carrier-borne: F4F / Martlet, F4U, F6F, Seafire, '
                'A6M, J2M3, N1K2-J, SBD / Dauntless, TBF / Avenger, D3A, B5N, FH-1 and HA-200. Pilots inside are told to re-enter when this is saved.</p>')
            # CARRIER TAKE-OFF QUEUE (v968f11d): the two rules the server's queue (msg 55) works by.
            craters_html += (
                '<label style="display:block; margin:10px 0;">Carrier take-off queue: planes cleared at the same time<br>'
                '<input type="number" name="s_carrier_takeoff_requests" min="1" max="20" value="' + hesc(str(overrides.get('carrier_takeoff_requests', '')), quote=True) + '" '
                'placeholder="2" style="width:120px; padding:6px;"></label>'
                '<label style="display:block; margin:10px 0;">Carrier take-off queue: seconds between clearances (0 = none)<br>'
                '<input type="number" name="s_carrier_takeoff_interval" min="0" max="600" value="' + hesc(str(overrides.get('carrier_takeoff_interval', '')), quote=True) + '" '
                'placeholder="20" style="width:120px; padding:6px;"></label>'
                '<p class="muted" style="margin:4px 0 12px; max-width:640px;">A pilot who spawns on a carrier waits on deck until the server clears him: '
                'that many planes may be cleared and not yet airborne at once, and a new clearance is given no sooner than that many seconds after '
                'the previous one. The others see "You are N in take-off queue". A cleared pilot who does not roll within two minutes gives his '
                'slot back. Empty = the game\'s own figures, 2 planes and 20 seconds.</p>')
            # SEA TRANSPORT (v968f10w): tank columns and supplies by ship between the lands of a map.
            _sl = str(overrides.get('sea_lift', 'auto') or 'auto').lower()        # v968f11p: the default is the rule (friendly port in range, else a beach)
            _ss = str(overrides.get('sea_supply', 'on') or 'on').lower()
            craters_html += (
                '<label style="display:block; margin:14px 0 4px;">Tank columns across the sea land at<br>'
                '<select name="s_sea_lift" style="padding:7px; margin-top:3px; min-width:340px;">'
                + ''.join('<option value="' + v + '"' + (' selected' if _sl == v else '') + '>' + l + '</option>'
                          for v, l in (('auto', 'A friendly port within the range below of the target, else a beach (default)'),
                                       ('beach', 'Always a beach: the one nearest the target (from the map; a beach marked by hand wins)'),
                                       ('friendly', 'A friendly port only (no port held on that land = no landing)'),
                                       ('port', 'The port nearest the target, even an enemy one'),
                                       ('off', 'Nowhere - no tank columns by sea')))
                + '</select></label>'
                '<label style="display:block; margin:10px 0;">Friendly-port range for the landing (km from the target; empty = 30)<br>'
                '<input type="number" name="s_sea_port_range_km" min="1" max="250" value="' + hesc(str(overrides.get('sea_port_range_km', '')), quote=True) + '" '
                'placeholder="30" style="width:120px; padding:6px;"></label>'
                '<label style="display:block; margin:10px 0;">Escorts per sea convoy (0 = the transports sail alone)<br>'
                '<input type="number" name="s_sea_escorts" min="0" max="6" value="' + hesc(str(overrides.get('sea_escorts', '')), quote=True) + '" '
                'placeholder="0" style="width:120px; padding:6px;"></label>'
                '<label style="display:block; margin:10px 0;">Supply ships<br>'
                '<select name="s_sea_supply" style="padding:7px; margin-top:3px; min-width:340px;">'
                + '<option value="on"' + (' selected' if _ss != 'off' else '') + '>On need (a port that runs low calls a ship) + the schedule below</option>'
                + '<option value="off"' + (' selected' if _ss == 'off' else '') + '>Off - no supply ships</option>'
                + '</select></label>'
                '<label style="display:block; margin:10px 0;">Scheduled supply ship every (minutes, per team; empty or 0 = on need only)<br>'
                '<input type="number" name="s_sea_supply_minutes" min="0" max="240" value="' + hesc(str(overrides.get('sea_supply_minutes', '')), quote=True) + '" '
                'placeholder="0" style="width:120px; padding:6px;"></label>'
                '<p class="muted" style="margin:4px 0 12px; max-width:640px;">Only on maps with a port and more than one land. The lands come from the '
                'map\'s own water map (or, on the English Channel, from mapdata/sealanes_trn06.json: England and the continent). Tanks and lorries do '
                'not cross from one land to another any more: a tank trigger across the water embarks the column at the team\'s port nearest '
                'its tank factory, 8 tanks per transport, and it lands where this setting says, then drives on to the target. Supply ships '
                'carry up to 60 t between a team\'s own ports - on need when a port falls below 35% (metal is unloaded first, into repairs), '
                'and on the schedule from the fullest port to the emptiest. Every ship that sails, transport or escort (a cruiser), takes one '
                'ship unit from the port and gives it back when she is home; a ship sunk takes her unit, her cargo and her tanks with her. '
                'The landing: a friendly port within the range above of the target; when there is none, a beach near the target, found on the water map '
                '(open water off the shore, dry land all the way to the target). '
                'Console: <code>sea plan &lt;room&gt; &lt;camp&gt; &lt;target scene&gt;</code> (what a lift would do - nothing sails), <code>sea landmass &lt;room&gt;</code>, '
                '<code>sea list</code>, <code>sea beach &lt;room&gt; add &lt;mark&gt; [name]</code>.</p>')
            # NAVAL TASK GROUPS (v968f5b): a fleet script - carrier groups on patrol with escorts in formation,
            # for open-water maps with no ports; overrides mapdata/fleets_trnNN.json for this arena.
            _fs = str(overrides.get('fleet_script', '') or '')
            craters_html += (
                '<label style="display:block; margin:14px 0 4px;">Naval task groups (fleet script, JSON - leave empty to use the terrain\'s mapdata/fleets_trnNN.json; <code>{"groups": []}</code> = no task groups in this arena)<br>'
                '<textarea name="s_fleet_script" rows="8" style="width:100%; max-width:640px; font-family:monospace; font-size:12px; padding:6px; margin-top:3px;" '
                'placeholder=\'{"groups": [{"name": "TF-58", "camp": 0, "flagship": "carrier", "escorts": ["cruiser", "cruiser", "battle"], '
                '"formation": "ring", "spacing": 700, "spawn": "61,BM", "heading": 270, "speed": 12, "patrol": ["61,BM", "61,BQ", "65,BQ", "65,BM"], '
                '"loop": true, "respawn_min": 30, "enabled": true}]}\'>' + hesc(_fs) + '</textarea></label>'
                '<p class="muted" style="margin:0 0 12px; max-width:640px;">Each group is a flagship (carrier = a floating airfield pilots can '
                'spawn on, with its take-off queue) steaming a patrol - a closed loop of open-sea points (loop true) or there and back - at '
                '<i>speed</i> m/s, with the escorts (battle, cruiser, cargo, uboat; a type picks the team\'s own nation) holding station in a '
                'ring, column or line at <i>spacing</i> metres. Groups are raised when pilots are in the arena. A group is lost when its '
                'flagship is destroyed; a new one is raised after the repair time of an airfield hangar (36 min with the present repair '
                'settings) and its team gets an AI line; an arena reset brings every group back at once. Console <code>navy respawn</code> '
                'changes the wait (<i>respawn_min</i> counts only with <code>navy respawn script</code>). A group with <code>"respawn": false</code> '
                'is not raised again once lost, whatever the wait is - until the arena is reset (v968f12g; for carrier battles). <b>A point may be written as a map square, the way the game\'s map names it</b> '
                '(v968f13n): <code>"61,BM"</code> = row 61, column BM. It stands for the middle of that 2 km square; when the middle is land or '
                'hard against it, the spot of the square with the most sea room is taken, and a square that is all land or not on this map '
                'is refused here at the save, with the reason. A patrol can be one line: <code>"patrol": "61,BM 61,BQ 65,BQ 65,BM"</code>. '
                'World metres <code>[x, y]</code> (x east, y north) and <code>##mark</code> labels work as before and can be mixed with squares. '
                'Console: <code>navy script &lt;room&gt;</code> (what the server made of it), <code>navy grid &lt;room&gt;</code> (any script shown in map squares), '
                '<code>ship grid &lt;room&gt; 61,BM</code> (one square), <code>ship ports &lt;room&gt;</code>, <code>navy spawn &lt;room&gt; &lt;name&gt;</code>.</p>'
                # v968f11x (Alon 12-06 16:28: 'add a comment for that in the web server')
                '<p class="muted" style="margin:0 0 12px; max-width:640px;"><b>On by default.</b> Every map with a sea has a fleet script '
                '(mapdata/fleets_trnNN.json: one carrier group per team, stationed at the front), and its groups are raised by themselves '
                'when a pilot enters the arena. <b>To have no task groups in THIS arena</b> put <code>{"groups": []}</code> (or '
                '<code>{"enabled": false}</code>) in the box above and save: the groups the server raised are taken off the sea at once and '
                'none is raised again. Empty the box and save to go back to the map\'s own script. The setting belongs to the arena '
                'whose page this is - check the arena name at the top before saving. For a whole map: <code>"enabled": false</code> at the '
                'top of its file, or on a single group; for the whole server: console <code>navy auto off</code>. '
                '<code>navy script &lt;room&gt;</code> shows what an arena uses.</p>')
            # ARENA PASSWORD (client-side gate). Current value = the editor's override if one has
            # been set, else the password the arena was CREATED with (read from the blob via the
            # game-server bridge). The field is pre-filled with that value so an unchanged save
            # round-trips it; clearing it (or unticking the box) removes protection.
            if 'password' in overrides:
                cur_pw = str(overrides.get('password') or '')
            else:
                cur_pw = ''
                try:
                    if SRV.get('password_read') and gdef:
                        cur_pw = SRV['password_read'](bytes(gdef)) or ''
                except Exception:
                    cur_pw = ''
            pw_on = bool(cur_pw)
            pw_edited = ' &bull; <span style="color:#c60;">edited</span>' if 'password' in overrides else ''
            password_html = (
                '<label style="display:block; margin:12px 0; font-weight:bold;">'
                '<input type="checkbox" name="s_password_protected" value="1"'
                + (' checked' if pw_on else '') + '> Password protected'
                + pw_edited + '</label>'
                '<label style="display:block; margin:8px 0; font-size:0.9em; color:#333;">Arena password<br>'
                '<input type="text" name="s_password" value="' + hesc(str(cur_pw), quote=True) + '" '
                'autocomplete="off" style="width:240px; padding:6px;"></label>')
            # AIRCRAFT PER TEAM (v932f5): a checklist of every aircraft x the five nations. Default
            # ticks = the server's nation table; the arena stores only the planes that differ
            # (settings_json 'plane_teams' = {name: [camps]}, [] = hidden from everyone). The game
            # server turns the ticks into the GAME_DEF byte-0 flyability mask at serve time.
            planes_html = ''
            _pt_over = overrides.get('plane_teams') if isinstance(overrides.get('plane_teams'), dict) else {}
            try:
                _roster = SRV['plane_roster']() if SRV.get('plane_roster') else []
            except Exception:
                _roster = []
            if _roster:
                _NAT = [(0, 'US'), (1, 'GB'), (2, 'SU'), (3, 'GE'), (4, 'JP')]
                _nat_name = {0: 'United States', 1: 'Great Britain', 2: 'Soviet Union', 3: 'Germany', 4: 'Japan', 7: 'Staff / neutral (hidden by default)'}
                _groups = {}
                for slot, name, dcamp, is_bomber, year in _roster:
                    _groups.setdefault(dcamp if dcamp in (0, 1, 2, 3, 4) else 7, []).append((slot, name, dcamp, is_bomber, year))
                _pt_edited = ' &bull; <span style="color:#c60;">' + str(len(_pt_over)) + ' plane(s) edited</span>' if _pt_over else ''
                rows = ''
                for g in (0, 1, 2, 3, 4, 7):
                    if g not in _groups:
                        continue
                    rows += ('<tr style="background:#eef;"><td colspan="7" style="padding:6px 8px; font-weight:bold;">'
                             + hesc(_nat_name.get(g, str(g))) + ' &mdash; default aircraft</td></tr>')
                    for slot, name, dcamp, is_bomber, year in _groups[g]:
                        if name in _pt_over:
                            cur_set = set(int(c) for c in _pt_over[name] if str(c).lstrip('-').isdigit())
                            mark = ' <span style="color:#c60;" title="edited for this arena">&#9998;</span>'
                        else:
                            cur_set = {dcamp} if dcamp in (0, 1, 2, 3, 4) else set()
                            mark = ''
                        cells = ''
                        for c, tag in _NAT:
                            cells += ('<td style="text-align:center;"><input type="checkbox" class="pt pt-c' + str(c) + '" '
                                      'name="pt_' + str(slot) + '_' + str(c) + '" value="1"'
                                      + (' checked' if c in cur_set else '')
                                      + ' data-def="' + ('1' if (dcamp == c) else '0') + '"></td>')
                        rows += ('<tr><td style="padding:3px 8px; white-space:nowrap;">' + hesc(name) + mark
                                 + ('<span style="color:#888; font-size:0.8em;"> bomber/attacker</span>' if is_bomber else '')
                                 + ('<span style="color:#aaa; font-size:0.8em;"> ' + hesc(str(year)) + '</span>' if year else '')
                                 + '</td>' + cells + '<td></td></tr>')
                heads = ''.join('<th style="width:48px;">' + tag + '<br><a href="#" onclick="ptCol(' + str(c) + ',1);return false;" style="font-size:0.75em; font-weight:normal;">all</a> '
                                '<a href="#" onclick="ptCol(' + str(c) + ',0);return false;" style="font-size:0.75em; font-weight:normal;">none</a></th>' for c, tag in _NAT)
                planes_html = (
                    '<input type="hidden" name="pt_present" value="1">'
                    '<p style="margin:6px 0;">' + _pt_edited.lstrip(' &bull;') + '</p>'
                    '<div style="margin:6px 0 10px;">'
                    '<a href="#" onclick="ptReset();return false;" class="btn-red" style="padding:6px 14px; font-size:0.85em;">Reset all to the default nation table</a>'
                    ' &nbsp; <a href="#" onclick="ptToggle();return false;" style="font-size:0.85em;">show / hide the list</a></div>'
                    '<div id="ptbox" style="max-height:520px; overflow:auto; border:1px solid #ccc; padding:4px; display:'
                    + ('block' if _pt_over else 'none') + ';">'
                    '<table style="border-collapse:collapse; font-size:0.85em; min-width:560px;">'
                    '<tr style="position:sticky; top:0; background:#fff;"><th style="text-align:left; padding:4px 8px;">Aircraft</th>' + heads + '<th></th></tr>'
                    + rows + '</table></div>'
                    '<script>'
                    'function ptReset(){document.querySelectorAll("input.pt").forEach(function(e){e.checked=(e.getAttribute("data-def")=="1");});}'
                    'function ptCol(c,on){document.querySelectorAll("input.pt-c"+c).forEach(function(e){e.checked=!!on;});}'
                    'function ptToggle(){var b=document.getElementById("ptbox");b.style.display=(b.style.display=="none")?"block":"none";}'
                    '</script>')
            sel_open = 'selected' if status == 'open' else ''
            sel_closed = 'selected' if status != 'open' else ''
            content = f"""
                <style>
                  .tabbar{{display:flex; flex-wrap:wrap; gap:4px; border-bottom:2px solid #2c5f8a; margin:0 0 14px 0;}}
                  .tabbar a.tabbtn{{padding:8px 16px; border:1px solid #c9d6e2; border-bottom:none; border-radius:6px 6px 0 0; background:#eef3f7; color:#2c5f8a; text-decoration:none; font-weight:bold;}}
                  .tabbar a.tabbtn.active{{background:#2c5f8a; color:#fff; border-color:#2c5f8a;}}
                  .tabpane{{display:none;}} .tabpane.active{{display:block;}}
                  .tabpane h3{{margin-top:18px;}} .tabpane h3:first-child{{margin-top:4px;}}
                  .tabsave{{position:sticky; bottom:0; background:#fff; padding:12px 0 4px 0; border-top:1px solid #ddd; margin-top:18px;}}
                </style>
                <div class="nav"><a href="/admin">&larr; Back to Admin</a></div>
                <h1>Edit Arena &mdash; {hesc(str(rname))}</h1>
                <div class="card">
                <form method="POST" action="/admin/arena_settings">
                    <input type="hidden" name="room_id" value="{rid}">
                    <div class="tabbar"><a href="#general" class="tabbtn" data-tab="general" onclick="return arTab('general')">General</a><a href="#flight" class="tabbtn" data-tab="flight" onclick="return arTab('flight')">Flight & ground</a><a href="#aircraft" class="tabbtn" data-tab="aircraft" onclick="return arTab('aircraft')">Aircraft</a><a href="#world" class="tabbtn" data-tab="world" onclick="return arTab('world')">World & radar</a><a href="#events" class="tabbtn" data-tab="events" onclick="return arTab('events')">Events</a></div>
                    <div class="tabpane" id="tab-general">
                    <h3 >General</h3>
                    <label style="display:block; margin:10px 0;">Name<br>
                        <input type="text" name="room_name" value="{hesc(str(rname), quote=True)}" style="width:280px; padding:6px;"></label>
                    <label style="display:block; margin:10px 0;">Title (arena-list section header)<br>
                        <input type="text" name="category" value="{hesc(str(category), quote=True)}" style="width:280px; padding:6px;"></label>
                    <label style="display:block; margin:10px 0;">Status<br>
                        <select name="status" style="padding:7px;"><option value="open" {sel_open}>open</option><option value="closed" {sel_closed}>closed</option></select></label>
                    <h3>Password protection</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Tick to require a password to join this arena, and set it below (the client prompts for it &mdash; enforcement is client-side, exactly as when the arena was created). Untick, or clear the field, to remove protection. The password shown is the current one; change it and Save to change what players must type. Takes effect the next time the arena is entered.</p>
                    {password_html}
                    <h3>Scoring</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Which value table this
                    arena scores with. <em>Default</em> follows the Title/category (Dogfighting &rarr;
                    FFA, Territorial Combat &rarr; TC, Events &rarr; the server's events column,
                    anything else &rarr; no global scoring). Forcing a mode here overrides the
                    category for this arena only. See the <a href="/scoring">Scoring Reference</a>
                    for the tables. Takes effect on the next death in the arena.</p>
                    {scoring_html}
                    <h3>Hot guns by rank (rookie arena)</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">For an arena where new pilots can learn
                    without being shot down by veterans. When ticked, the server looks at <em>every pilot of the
                    account</em> each time a pilot spawns here: if all of them are at or below the rank chosen, he has
                    hot guns. An account with any pilot above it has <strong>cold guns</strong> in this arena - he flies
                    and fires as usual, but his hits and bombs do not register on anything (the same as ##GunsCold, for
                    him alone); he can still be hit. The pilot is told which guns he has when he enters. Takes effect
                    at each pilot's next spawn. A veteran on a brand-new account counts as a new pilot.</p>
                    {rankguns_html}
                    <h3>Win condition &amp; reset</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Territorial Combat: when the
                    chosen condition is met the server announces the winner, then <em>Arena reset, please
                    leave the arena</em>, counts down and sends everyone to the lobby, and rebuilds the
                    arena from its GAME_DEF (ownership, stores, units, AI units). The button does the
                    same immediately, without a winner.</p>
                    {winmode_html}
                    </div>
                    <div class="tabpane" id="tab-flight">
                    <h3>Arena settings</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">All values in <strong>feet</strong>. Leave a field blank to keep the value the arena was created with. Changes are written into the arena's GAME_DEF and take effect the next time the arena is entered (they are served fresh on entry).</p>
                    {fields_html}
                    <h3>Realism factors (Options &gt; Difficulty)</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">The five "Realism factors" sliders a pilot sees, read-only, on his Options &gt; Difficulty page, for the flight model this arena uses. The numbers are the ones the game shows. A pilot gets a new value the next time he <strong>enters the arena</strong> (leave to the lobby and come back) and flies with it from his next plane; pilots inside are told to re-enter when you save. Until everybody has re-entered, pilots can be flying with different values.</p>
                    {realism_html}
                    <h3>Enemy defences (EvP)</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Strength of the terrain's automatic anti-aircraft defences that fire at players (0 = off, 6 = strongest). Applied the next time the arena is entered.</p>
                    {evp_html}
                    <h3>Buildings (damage needed)</h3>
                    <p style="color:#888; font-size:0.85em; max-width:640px;">How much it takes to destroy this arena's buildings, against the typical Territorial Combat map. A few maps (Solomon Islands, the NAW maps, Five Towers) carry a far heavier building table of their own: there a rocket or a bomb can do nothing at all to a hangar or a factory. The dial moves every building between its own values (100) and those of its counterpart on the typical map (0); the table shows where each one lands before you save.</p>
                    {bld_html}
                    <h3>Exit = crash</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Tick to make LEAVING THE PLANE WHILE AIRBORNE count as a crash (a death and a lost plane) &mdash; pilots must land, and be undamaged, to exit for free. Leave unticked (the default) and an undamaged in-flight exit is a clean bug-out that costs nothing. An exit while <em>damaged</em> is a death either way. Takes effect the next time the arena is entered.</p>
                    {exitcrash_html}
                    <h3>Runway craters</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">How long bomb craters stay on the
                    ground before they are filled in, and how many the arena keeps at once. The room template
                    ships 1 minute / 10 craters, which makes runway bombing pointless; the server default is
                    shown as the placeholder. Leave blank for the server default. Takes effect the next time the
                    arena is entered.</p>
                    {craters_html}
                    <h3>Ground objects on the map</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Territorial Combat: tick to show
                    tanks, supply trains and paratroops as icons on the in-game map (the arena templates ship
                    this off, so ground objects were invisible on the map). Takes effect the next time the
                    arena is entered.</p>
                    {showground_html}
                    
                    </div>
                    <div class="tabpane" id="tab-aircraft">
                    <h3>War date (plane era)</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Tick to restrict this arena to aircraft that had entered service by the date below, and push that date into the arena so the client shows it too (e.g. a 1943 arena hides 1944+ planes). Leave unticked for no restriction (all planes &mdash; today's behaviour). A stopgap for standing arenas; takes effect the next time the arena is entered.</p>
                    {wardate_html}
                    <h3>Fighters only</h3>
                    <p style="color:#888; font-size:0.85em; max-width:560px;">Tick to hide every bomber, attacker and transport in this arena &mdash; a pure fighter-vs-fighter setup. Fighter-bombers on fighter airframes (e.g. Typhoon, the Bf-109 bomb variants, Hurr-IID) stay available. Combines freely with the war date above; takes effect the next time the arena is entered.</p>
                    {fighters_html}
                    <h3>Aircraft per team</h3>
                    <p style="color:#888; font-size:0.85em; max-width:640px;">Tick which aircraft each nation may fly in this arena &mdash; a plane can be opened to several nations (coalition) or to none (hidden). The ticks start from the server's nation table; only planes you change are stored for this arena. The war date and Fighters-only filters above still apply on top (they can only hide). Takes effect the next time the arena is entered.</p>
                    {planes_html}
                    </div>
                    <div class="tabpane" id="tab-world">
                    <h3>Date, time &amp; weather</h3>
                    <p style="color:#888; font-size:0.85em; max-width:640px;">What the client shows read-only under
                    Options &rarr; Misc: the arena's date and clock, time zone, time and night speed, position on the
                    globe, wind, clouds and rain. Untick to keep the arena template's own values. Takes effect the
                    next time the arena is entered (a client that stays in the arena keeps the old sky).</p>
                    {reality_html}
                    <h3>Radar</h3>
                    <p style="color:#888; font-size:0.85em; max-width:640px;">Radar failure: with the gate on, a plane
                    farther than the always-visible range is shown to a pilot only while a standing radar antenna of
                    his own side covers it (or it is within visual range of one of his side&#39;s installations) &mdash;
                    destroy the antenna and its ring goes grey and the contacts in it vanish from the map unless another
                    ring still reaches them. &quot;Under the radar&quot;: a plane lower than the given height above the
                    terrain is dropped from the map beyond the always-visible range even inside coverage (the client
                    tests the ground under it). The lower row edits the arena&#39;s own
                    [Radar] block: ring display, range multiplier (also used by the gate) and the altitude under which a
                    plane slips below the radar. Takes effect the next time the arena is entered.</p>
                    {radar_html}
                    </div>
                    <div class="tabpane" id="tab-events">
                    <h3>Tournament</h3>
                    <p style="color:#888; font-size:0.85em; max-width:640px;">The Tournament group of the game&#39;s
                    arena-creation dialog. <b>With Event mode ticked</b> (below) the host runs it: pilots enter and
                    spawn freely with weapons locked and no life at stake, and ##StartEvent / <code>event fight</code>
                    starts the fight with everybody who is in a plane at that moment - joining closes then.
                    <b>Without Event mode</b> the clock starts when the first pilot spawns (or with the console
                    <code>event open &lt;room&gt;</code>): pilots may join during the joining window, then
                    everybody flies unarmed until shooting starts (the cockpit shows both countdowns). A joining
                    window of <b>0</b> means no clock closes it - joining stays open until the host closes it
                    (<code>event close</code>) or starts the fight. After a finished round <code>event reset
                    &lt;room&gt;</code> opens the arena for the next one. Each pilot has
                    the given number of lives; out of lives he is either grounded or, with ghosting, flies on as a
                    ghost. With &quot;last one flying wins&quot; the server declares the winner when one pilot is left.
                    Event mode is the game&#39;s own weapons lock: the arena starts locked (nobody can start engines,
                    fire, launch rockets, drop bombs or troops - &quot;Event not started yet!&quot; on entry) until the host
                    starts the event (<code>event fight</code> on the console or ##StartEvent in game); <code>event
                    hold</code> locks it again. Arenas without the tick have no event timers at all. See EVENTS.md
                    for the command chain. Values take effect the next time the arena is entered.</p>
                    {tournament_html}
                    </div>
                    <div class="tabsave"><button type="submit" class="btn-green" style="width:auto; padding:10px 26px;">Save</button>
                        &nbsp; <a href="/admin" style="color:#666;">Cancel</a></div>
                </form>
                </div>
                <script>
                  function arTab(t){{
                    document.querySelectorAll('.tabpane').forEach(function(p){{p.classList.toggle('active', p.id==='tab-'+t);}});
                    document.querySelectorAll('.tabbar a.tabbtn').forEach(function(a){{a.classList.toggle('active', a.getAttribute('data-tab')===t);}});
                    try{{ localStorage.setItem('arena_tab', t); }}catch(e){{}}
                    if(history.replaceState){{ history.replaceState(null,'','#'+t); }}
                    return false;
                  }}
                  (function(){{
                    var t=(location.hash||'').replace('#','');
                    if(!document.getElementById('tab-'+t)){{ try{{ t=localStorage.getItem('arena_tab')||''; }}catch(e){{ t=''; }} }}
                    if(!document.getElementById('tab-'+t)){{ t='general'; }}
                    arTab(t);
                  }})();
                </script>
            """
            self.send_html(content)

        elif self.path == '/my_arenas':
            # A logged-in player's own arenas (those they created). Admins get a link to the
            # full admin panel instead. Reuses the same per-arena settings editor.
            if not user:
                self.send_response(302); self.send_header('Location', '/login'); self.end_headers(); return
            conn = sqlite3.connect(SRV['db_path'])
            rcols = [r[1] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()]
            cat_sel = "COALESCE(category,'Custom Arenas')" if 'category' in rcols else "'Custom Arenas'"
            pw_sel  = "COALESCE(password_protected,0)" if 'password_protected' in rcols else "0"
            rows = []
            if 'account_name' in rcols:
                rows = conn.execute(
                    "SELECT room_id, COALESCE(room_name,''), COALESCE(status,'open'), "
                    "COALESCE(terrain,1), " + cat_sel + ", " + pw_sel + " FROM rooms WHERE account_name=? "
                    "ORDER BY created_at DESC", (user,)).fetchall()
            conn.close()
            if rows:
                items = ""
                for rid, rname, status, terrain, category, pwp in rows:
                    lock_badge = (' <span title="Password protected" style="color:#b8860b;">&#128274;</span>'
                                  if pwp else '')
                    items += (
                        '<div class="card" style="margin:10px 0;">'
                        '<div style="display:flex; justify-content:space-between; align-items:center;">'
                        '<div><strong>' + hesc(str(rname) or 'Unnamed') + '</strong>' + lock_badge
                        + '<br><small style="color:#888;">' + hesc(str(category))
                        + ' &middot; ' + hesc(str(status)) + ' &middot; terrain ' + str(terrain)
                        + ' &middot; id ' + str(rid) + '</small></div>'
                        '<a href="/admin/arena_settings?room=' + str(rid) + '" class="btn-green" '
                        'style="display:inline-block; width:auto; padding:8px 16px; text-decoration:none;">'
                        '&#9881; Edit Settings</a>'
                        '</div></div>')
            else:
                items = '<div class="card"><p style="color:#888;">You haven\'t created any arenas yet.</p></div>'
            admin_extra = ('<p><a href="/admin" style="color:#28a745;">Go to full Admin Panel &rarr;</a></p>'
                           if is_user_admin(user) else '')
            content = f"""
                <div class="nav"><a href="/">&larr; Home</a></div>
                <h1>My Arenas</h1>
                <p style="color:#666;">Arenas you created. Edit each one's settings, including enemy AA/Flak strength.</p>
                {admin_extra}
                {items}
            """
            self.send_html(content)

        elif self.path == '/squadrons':
            if not user:
                self.send_response(302); self.send_header('Location', '/login'); self.end_headers(); return
            conn = sqlite3.connect(SRV['db_path'])
            try:
                sqns = conn.execute(
                    "SELECT squadron_id, name, tag, motto, "
                    "CASE WHEN COALESCE(password,'')<>'' THEN 1 ELSE 0 END, "
                    "(SELECT COUNT(*) FROM squadron_members m WHERE m.squadron_id=squadrons.squadron_id "
                    " AND m.status='approved') "
                    "FROM squadrons WHERE status='approved' ORDER BY name").fetchall()
                mine = conn.execute(
                    "SELECT s.name, s.status FROM squadrons s WHERE s.commander IN "
                    "(SELECT pilot_name FROM pilots WHERE account_name=?) OR s.commander=? "
                    "ORDER BY s.status, s.name", (user, user)).fetchall()
                pilots = conn.execute("SELECT pilot_name FROM pilots WHERE account_name=? "
                                      "ORDER BY pilot_name", (user,)).fetchall()
            except Exception:
                sqns, mine, pilots = [], [], []
            conn.close()
            if sqns:
                rows = ""
                for sid, name, tag, motto, locked, cnt in sqns:
                    lock = ' <span title="Password protected">&#128274;</span>' if locked else ''
                    rows += (f"<tr><td><strong>{hesc(str(name))}</strong>{lock}</td>"
                             f"<td>{hesc(str(tag or ''))}</td>"
                             f"<td>{hesc(str(motto or ''))}</td>"
                             f"<td style='text-align:center;'>{cnt}</td></tr>")
                table = ("<table><tr><th>Squadron</th><th>Tag</th><th>Notes</th>"
                         f"<th>Members</th></tr>{rows}</table>")
            else:
                table = ("<p style='color:#666;'>No active squadrons yet. Create one below - it appears "
                         "here once an admin approves it.</p>")
            mine_html = ""
            if mine:
                items = "".join(f"<li>{hesc(str(n))} &mdash; <em>{hesc(str(st))}</em></li>" for n, st in mine)
                mine_html = (f"<div class='card'><h2 style='margin-top:0;'>Squadrons you created</h2>"
                             f"<ul style='margin:0;'>{items}</ul></div>")
            # v851f5 [SQUADRON MANAGEMENT FOR COs AND OFFICERS]: every approved squadron in which one of
            # the user's pilots is commander or officer gets a management card: members with role,
            # a RANK TAG (appended to the pilot's in-game name as ^TAG, e.g. AC2E_Bigalon^CO), pending
            # applications to approve, and removal. The tag rename goes through the same carry-over
            # as any pilot rename, so membership and command follow it.
            manage_html = ""
            try:
                conn = sqlite3.connect(SRV['db_path'])
                _mypilots = [p for (p,) in conn.execute("SELECT pilot_name FROM pilots WHERE account_name=?", (user,)).fetchall()]
                _managed = []
                if _mypilots:
                    _q = ','.join('?' * len(_mypilots))
                    _managed = conn.execute(
                        f"SELECT DISTINCT s.squadron_id, s.name, s.tag FROM squadrons s JOIN squadron_members m "
                        f"ON m.squadron_id=s.squadron_id WHERE s.status='approved' AND m.status='approved' "
                        f"AND m.role IN ('commander','officer') AND m.account_name IN ({_q}) ORDER BY s.name",
                        tuple(_mypilots)).fetchall()
                for _sid, _sname, _stag in _managed:
                    _mem = conn.execute(
                        "SELECT account_name, COALESCE(role,'member'), status FROM squadron_members WHERE squadron_id=? "
                        "ORDER BY status DESC, CASE role WHEN 'commander' THEN 0 WHEN 'officer' THEN 1 ELSE 2 END, account_name",
                        (_sid,)).fetchall()
                    _rows = ""
                    for _mname, _mrole, _mstatus in _mem:
                        _base, _sep, _cur = str(_mname).partition('^')
                        _sidh = hesc(str(_sid), quote=True); _mh = hesc(str(_mname), quote=True)
                        _opts = ''.join(f"<option value='{r}'{' selected' if r == _mrole else ''}>{r}</option>" for r in ('member', 'officer', 'commander'))
                        if _mstatus == 'pending':
                            _rows += (f"<tr><td>{hesc(str(_mname))}</td><td colspan='2'><em>application pending</em></td>"
                                      f"<td><form method='POST' action='/squadrons/manage' style='display:inline;'>"
                                      f"<input type='hidden' name='squadron_id' value='{_sidh}'><input type='hidden' name='member' value='{_mh}'>"
                                      f"<button type='submit' name='op' value='approve' class='btn-green' style='width:auto;padding:5px 10px;margin:0;'>Approve</button> "
                                      f"<button type='submit' name='op' value='remove' class='btn-red' style='width:auto;padding:5px 10px;margin:0;'>Decline</button></form></td></tr>")
                            continue
                        _rows += (f"<tr><td>{hesc(str(_mname))}</td>"
                                  f"<td><form method='POST' action='/squadrons/manage' style='display:inline;'>"
                                  f"<input type='hidden' name='squadron_id' value='{_sidh}'><input type='hidden' name='member' value='{_mh}'>"
                                  f"<select name='role' style='padding:4px;'>{_opts}</select> "
                                  f"<button type='submit' name='op' value='setrole' class='btn-yellow' style='width:auto;padding:5px 10px;margin:0;'>Set role</button></form></td>"
                                  f"<td><form method='POST' action='/squadrons/manage' style='display:inline;'>"
                                  f"<input type='hidden' name='squadron_id' value='{_sidh}'><input type='hidden' name='member' value='{_mh}'>"
                                  f"{hesc(_base)}^<input type='text' name='rank' value='{hesc(_cur, quote=True)}' maxlength='6' size='5' style='padding:4px;' placeholder='CO'> "
                                  f"<button type='submit' name='op' value='setrank' class='btn-yellow' style='width:auto;padding:5px 10px;margin:0;'>Set tag</button></form></td>"
                                  f"<td><form method='POST' action='/squadrons/manage' style='display:inline;'>"
                                  f"<input type='hidden' name='squadron_id' value='{_sidh}'><input type='hidden' name='member' value='{_mh}'>"
                                  f"<button type='submit' name='op' value='remove' class='btn-red' style='width:auto;padding:5px 10px;margin:0;' onclick=\"return confirm('Remove this member?');\">Remove</button></form></td></tr>")
                    manage_html += (f"<div class='card'><h2 style='margin-top:0;'>Manage {hesc(str(_sname))}"
                                    f"{(' [' + hesc(str(_stag)) + ']') if _stag else ''}</h2>"
                                    f"<p style='color:#666; margin-top:0; font-size:0.9em;'>The rank tag is appended to the pilot's "
                                    f"in-game name as <code>name^TAG</code> (letters, digits, _ and -; up to 6). A pilot who is "
                                    f"online sees the new name after his next login.</p>"
                                    f"<table><tr><th>Pilot</th><th>Role</th><th>Rank tag</th><th></th></tr>{_rows}</table></div>")
                conn.close()
            except Exception as _e:
                manage_html = f"<div class='card'><p style='color:#c00;'>Squadron management unavailable: {hesc(str(_e))}</p></div>"
            pilot_opts = "".join(f"<option>{hesc(str(p))}</option>" for (p,) in pilots)
            if pilot_opts:
                create_card = f"""
                <div class="card">
                    <h2 style="margin-top:0;">Create a Squadron</h2>
                    <p style="color:#666; margin-top:0; font-size:0.9em;">New squadrons start as
                    <em>pending</em> and become visible &amp; joinable once an admin approves them.
                    The pilot you choose becomes its commander.</p>
                    <form method="POST" action="/squadrons/create">
                        <div style="display:flex; gap:10px; align-items:flex-end; flex-wrap:wrap;">
                            <label style="font-size:0.8em; color:#666;">Commander (your pilot)<br>
                                <select name="commander" required style="padding:8px;">{pilot_opts}</select></label>
                            <label style="font-size:0.8em; color:#666;">Name (max 31)<br>
                                <input type="text" name="name" required maxlength="31" style="width:220px; padding:8px;"></label>
                            <label style="font-size:0.8em; color:#666;">Tag / prefix (max 31)<br>
                                <input type="text" name="tag" maxlength="31" style="width:130px; padding:8px;"></label>
                            <label style="font-size:0.8em; color:#666;">Password (optional)<br>
                                <input type="text" name="password" maxlength="31" autocomplete="off" style="width:150px; padding:8px;"></label>
                        </div>
                        <label style="font-size:0.8em; color:#666; display:block; margin-top:8px;">Notes / motto<br>
                            <textarea name="motto" rows="2" style="width:100%; max-width:520px; padding:8px;"></textarea></label>
                        <button type="submit" class="btn-green" style="margin-top:8px;">Create (pending approval)</button>
                    </form>
                </div>"""
            else:
                create_card = ("<div class='card'><h2 style='margin-top:0;'>Create a Squadron</h2>"
                               "<p style='color:#666;'>You need a pilot first &mdash; launch the game and create "
                               "a pilot, then come back here to found a squadron.</p></div>")
            content = f"""
                <div class="nav"><a href="/">&larr; Back to Dashboard</a> |
                    Logged in as <strong>{hesc(str(user))}</strong></div>
                <h1>Squadrons</h1>
                <div class="card">
                    <h2 style="margin-top:0;">Active Squadrons</h2>
                    {table}
                </div>
                {mine_html}
                {manage_html}
                {create_card}
            """
            self.send_html(content)

        elif self.path == '/scoring':
            # v404f5: the live scoring reference - rendered from the GAME SERVER's own constants
            # (injected as a callable), so this page can never drift from the code in force.
            ref = _scoring_ref()
            if not ref:
                self.send_html("<h2>Scoring reference unavailable</h2><p>The game server did not "
                               "inject its scoring tables (older server build?).</p>"
                               "<a href='/'>&larr; Back</a>")
                return
            ev_tbl = str(ref.get('modes', {}).get('events_table', 'ffa')).upper()
            rank_rows = ""
            for r in ref.get('ranks', []):
                hi = ('{:,}'.format(r['hi']) if r.get('hi') is not None else '&infin;')
                rank_rows += (f"<tr><td>{r['idx']}</td><td><strong>{hesc(str(r['name']))}</strong></td>"
                              f"<td>{r['lo']:,} &ndash; {hi}</td><td>{r['loss_pct']}%</td></tr>")
            plane_rows = ""
            planes = sorted(ref.get('planes', []), key=lambda x: (x['bomber'], str(x['name']).lower()))
            for p in planes:
                cls = 'Bomber' if p['bomber'] else 'Fighter'
                note = '' if p.get('listed', True) else ' <small style="color:#c60;">(class default)</small>'
                plane_rows += (f"<tr><td><strong>{hesc(str(p['name']))}</strong>{note}</td><td>{cls}</td>"
                               f"<td>{p['ffa']}</td><td>{p['tc']}</td></tr>")
            ai_rows = ""
            for nm, v in ref.get('ai', {}).items():
                ai_rows += (f"<tr><td><strong>{hesc(str(nm).replace('_', ' '))}</strong></td>"
                            f"<td>{v['ffa']}</td><td>{v['tc']}</td></tr>")
            ev_rows = ''.join(f"<tr><td>{hesc(str(k))}</td><td>{v}</td></tr>"
                              for k, v in ref.get('events', {}).items())
            content = f"""
                <div class="nav"><a href="/">&larr; Back to Dashboard</a> |
                    <a href="/ladder" style="color:#17a2b8;">Ladder Board</a></div>
                <h1>Scoring Reference</h1>
                <div class="card">
                    <h2 style="margin-top:0;">How arenas score</h2>
                    <p style="color:#555; font-size:0.95em; max-width:720px;">
                    Every plane has TWO point values. Which one an arena uses is decided by the
                    arena's list category (its Title / section header):
                    <strong>Dogfighting</strong> arenas use the <strong>FFA value</strong>,
                    <strong>Territorial Combat</strong> arenas use the <strong>TC value</strong>,
                    and <strong>Events</strong> arenas score with the {ev_tbl} column.
                    Arenas in any other category (including <em>Custom Arenas</em>) do
                    <strong>not</strong> change global scores, kills, deaths, aces or ranks at all
                    &mdash; unless the arena's editor forces a scoring mode.
                    A kill pays the killer the shot-down plane's value <em>plus</em> the Destroy Plane
                    Bonus (points gained are never reduced by rank). A loss costs the owner his plane's
                    value, and the Pilot Death penalty if he died, both scaled by his rank percentage below.</p>
                </div>
                <div class="card" style="padding:0;">
                    <div style="padding:15px 15px 0;"><h2 style="margin:0;">Ranks</h2>
                    <p style="color:#666; font-size:0.9em;">Rank comes from score: the rank of a game type from the
                    points of that game type, the Total rank from the points of all three together. The
                    percentage is how much of a loss's base cost a pilot of that rank actually
                    pays (points GAINED are never reduced).</p></div>
                    <table>
                        <thead><tr><th>Idx</th><th>Rank</th><th>Score</th><th>% of losses paid</th></tr></thead>
                        <tbody>{rank_rows}</tbody>
                    </table>
                </div>
                <div class="card" style="padding:0;">
                    <div style="padding:15px 15px 0;"><h2 style="margin:0;">Plane values</h2>
                    <p style="color:#666; font-size:0.9em;">The value is what the killer GAINS for
                    shooting the plane down (on top of the Destroy Plane Bonus) and what its owner
                    LOSES when it goes down (before the rank percentage). Blank-TC planes in the
                    original table fall back to their FFA value.</p>
                    <input type="text" id="planeSearch" placeholder="Search planes..."
                           style="width:100%; padding:10px; margin:0 0 10px; box-sizing:border-box;
                                  border:1px solid #ccc; border-radius:4px;"></div>
                    <table id="planeTable">
                        <thead><tr><th>Plane</th><th>Class</th><th>FFA value</th><th>TC value</th></tr></thead>
                        <tbody>{plane_rows}</tbody>
                    </table>
                </div>
                <div class="card" style="padding:0;">
                    <div style="padding:15px 15px 0;"><h2 style="margin:0;">AI objects</h2></div>
                    <table>
                        <thead><tr><th>Object</th><th>FFA value</th><th>TC value</th></tr></thead>
                        <tbody>{ai_rows}</tbody>
                    </table>
                </div>
                <div class="card" style="padding:0;">
                    <div style="padding:15px 15px 0;"><h2 style="margin:0;">Event bonuses / penalties</h2>
                    <p style="color:#666; font-size:0.9em;">Flat amounts (positive and negative)
                    applied on the event, before rank scaling where losses are concerned.</p></div>
                    <table>
                        <thead><tr><th>Event</th><th>Base points</th></tr></thead>
                        <tbody>{ev_rows}</tbody>
                    </table>
                </div>
                <script>
                document.getElementById('planeSearch').addEventListener('keyup', function() {{
                    let filter = this.value.toLowerCase();
                    let rows = document.querySelectorAll('#planeTable tbody tr');
                    rows.forEach(row => {{
                        row.style.display = row.textContent.toLowerCase().includes(filter) ? '' : 'none';
                    }});
                }});
                </script>
            """
            self.send_html(content)

        # ---- Public player ticker (no login needed) ------------------------
        # /ticker.json - bare counts as JSON, CORS-open so any site can poll it.
        # /ticker      - a tiny self-refreshing dark badge page made for
        #                embedding in an <iframe> on the community website.
        # Exposes ONLY the three aggregate counts (nothing about who they are).
        elif self.path.split('?')[0] == '/ticker.json':
            counts = ticker_counts()
            body = json.dumps(counts).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)

        # ---- WHO'S ONLINE (v968f7a, Alon 10-30: for the fa-re.net "WHO'S ONLINE" block) ------------
        # /whosonline/onlineplayers.json - the feed: who is connected and in which arena, CORS-open,
        #                                  no-store, so the website (or anyone) can poll it.
        # /whosonline                    - the embeddable page: a dark badge like /ticker, refreshed
        #                                  every 5 s from the feed, grouped by arena; colours can be
        #                                  matched to the site with ?bg=&fg=&accent=&muted= (hex, no #).
        elif self.path.split('?')[0] in ('/whosonline/onlineplayers.json', '/whosonline.json'):
            data = None
            fn = SRV.get('online_players')
            if fn:
                try:
                    data = fn()
                except Exception:
                    data = None
            if not isinstance(data, dict):
                data = {'updated': None, 'connected': 0, 'in_arena': 0, 'flying': 0, 'arenas': [], 'players': []}
            body = json.dumps(data, ensure_ascii=False).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(body)

        elif self.path.split('?')[0] in ('/whosonline', '/whosonline/'):
            _q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            def _hex(k, d):
                v = (_q.get(k, [''])[0] or '').strip().lstrip('#')
                return ('#' + v) if re.fullmatch(r'[0-9a-fA-F]{3}|[0-9a-fA-F]{6}', v or '') else d
            bg, fg, accent, muted = _hex('bg', '#1e1e1e'), _hex('fg', '#e6e6e6'), _hex('accent', '#7ec97e'), _hex('muted', '#888888')
            page = ("""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Fighter Ace - who's online</title>
<style>
html,body{margin:0;padding:0;background:%(bg)s;color:%(fg)s;font-family:Consolas,'Courier New',monospace;font-size:14px;}
#w{padding:8px 14px;}
.hd{color:%(accent)s;letter-spacing:.06em;text-transform:uppercase;font-size:13px;margin:0 0 6px 0;}
.hd .n{color:%(fg)s;}
.ar{margin:8px 0 2px 0;color:%(accent)s;text-transform:uppercase;font-size:12px;letter-spacing:.05em;}
.ar .c{color:%(muted)s;text-transform:none;letter-spacing:0;}
.pl{margin:0;padding:0 0 0 12px;list-style:none;}
.pl li{line-height:1.5;white-space:nowrap;}
.pl .side{color:%(muted)s;font-size:12px;}
.pl .fly{color:%(accent)s;}
.lobby{color:%(muted)s;margin-top:8px;font-size:12px;}
.zero{color:%(muted)s;}
</style></head><body><div id="w"><div class="hd">Who's online <span class="n">&hellip;</span></div><div id="b"></div></div>
<script>
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function tick(){
 fetch('/whosonline/onlineplayers.json').then(function(r){return r.json();}).then(function(d){
  var n=document.querySelector('.hd .n'); var b=document.getElementById('b');
  n.textContent='\u00b7 '+d.connected+' connected \u00b7 '+d.in_arena+' in arena \u00b7 '+d.flying+' flying';
  n.className='n'+(d.connected>0?'':' zero');
  var html='';
  var byArena={};
  d.players.forEach(function(p){ if(p.arena_id===null||p.arena_id===undefined) return; (byArena[p.arena_id]=byArena[p.arena_id]||[]).push(p); });
  d.arenas.forEach(function(a){
   html+='<div class="ar">'+esc(a.arena)+' <span class="c">('+a.players+(a.flying?', '+a.flying+' flying':'')+')</span></div><ul class="pl">';
   (byArena[a.arena_id]||[]).forEach(function(p){
    html+='<li>'+(p.state==='flying'?'<span class="fly">&#9992;</span> ':'&nbsp;&nbsp;')+esc(p.pilot)
        +(p.side?' <span class="side">'+esc(p.side)+'</span>':'')
        +(p.minutes!==null&&p.minutes!==undefined?' <span class="side">'+p.minutes+' min</span>':'')+'</li>';
   });
   html+='</ul>';
  });
  var lobby=d.players.filter(function(p){return p.arena_id===null||p.arena_id===undefined;});
  if(lobby.length) html+='<div class="lobby">In the lobby: '+lobby.map(function(p){return esc(p.pilot);}).join(', ')+'</div>';
  if(!d.players.length) html='<div class="zero">Nobody online right now.</div>';
  b.innerHTML=html;
 }).catch(function(){});
}
tick();setInterval(tick,5000);
</script></body></html>""" % {'bg': bg, 'fg': fg, 'accent': accent, 'muted': muted})
            body = page.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        elif self.path.split('?')[0] == '/ticker':
            _tc = ticker_counts()
            page = ("<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
                    "<title>Fighter Ace - players online</title>"
                    "<style>"
                    "html,body{margin:0;padding:0;background:#1e1e1e;}"
                    "#t{font-family:Consolas,monospace;color:#7ec97e;font-size:15px;"
                    "padding:8px 14px;white-space:nowrap;}"
                    "#t.zero{color:#888;}"
                    "</style></head><body>"
                    f"<div id=\"t\"{'' if _tc['connected'] > 0 else ' class=' + chr(34) + 'zero' + chr(34)}>"
                    f"<span id=\"fa-ticker-connected\">{_tc['connected']}</span> connected &middot; "
                    f"<span id=\"fa-ticker-in_arena\">{_tc['in_arena']}</span> in arena &middot; "
                    f"<span id=\"fa-ticker-flying\">{_tc['flying']}</span> flying</div>"
                    "<script type=\"text/javascript\">" + TICKER_JS + "</script></body></html>")
            body = page.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        elif self.path.startswith('/admin/badwords'):
            # v780f5: the chat word filter list (badwords.txt next to server.py, reloaded live)
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><a href='/'>&larr; Back</a>"); return
            _dir = os.path.dirname(os.path.abspath(SRV.get('server_py') or __file__))
            try:
                with open(os.path.join(_dir, 'badwords.txt'), 'r', encoding='utf-8', errors='replace') as f:
                    _cur = f.read()
            except Exception:
                _cur = ''
            _saved = 'saved' in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            content = f"""
                <div class="nav"><a href="/admin">&larr; Back to Admin</a></div>
                <h1>Chat Word Filter</h1>
                {'<p style="color:#198754;"><strong>Saved.</strong> In effect immediately.</p>' if _saved else ''}
                <div class="card">
                  <p style="color:#888; max-width:640px;">One word per line. Matched words are replaced by asterisks in
                  lobby and arena chat (whole words, case-insensitive, common leetspeak folded: 0=o 1=i 3=e 4=a 5=s
                  7=t). End a line with <code>*</code> to match any word starting with it. Start a line with
                  <code>+</code> to <strong>whitelist</strong> a word that a prefix would otherwise catch (e.g.
                  <code>+cockpit</code> alongside <code>cock*</code>). <code>#</code> starts a
                  comment. Hits are logged under CHATFILTER with the sender's name.</p>
                  <form method="POST" action="/admin/badwords">
                    <textarea name="words" rows="20" style="width:100%; font-family:monospace;">{hesc(_cur)}</textarea>
                    <p><button type="submit">Save</button></p>
                  </form>
                </div>"""
            self.send_html(content)

        elif self.path.startswith('/admin/motd'):
            # v891f5: message of the day - yellow server lines sent to each pilot entering an arena's world
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><a href='/'>&larr; Back</a>"); return
            _dir = os.path.dirname(os.path.abspath(SRV.get('server_py') or __file__))
            try:
                with open(os.path.join(_dir, 'motd.txt'), 'r', encoding='utf-8', errors='replace') as f:
                    _cur = f.read()
            except Exception:
                _cur = ''
            _saved = 'saved' in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            content = f"""
                <div class="nav"><a href="/admin">&larr; Back to Administration</a></div>
                <h1>Message of the Day</h1>
                {'<p style="color:#198754;"><strong>Saved.</strong> Pilots get it the next time they enter an arena.</p>' if _saved else ''}
                <div class="card">
                  <p style="color:#888; max-width:680px;">Each line below is shown to every pilot, in the small yellow
                  server text, a few seconds after he enters an arena's world (once per arena entry, not on every
                  respawn). Up to <strong>8 lines</strong> of up to <strong>74 characters</strong> each (the limit of the
                  client's system-message line); longer lines are cut. Blank lines are skipped. Leave it empty to send nothing.</p>
                  <form method="POST" action="/admin/motd">
                    <textarea name="motd" rows="9" maxlength="700" style="width:100%; font-family:monospace;">{hesc(_cur)}</textarea>
                    <p><button type="submit">Save</button></p>
                  </form>
                </div>"""
            self.send_html(content)

        elif self.path.startswith('/admin/leaders') or self.path.split('?')[0] == '/leaders':
            # v891f5: player / squadron of the week / month from pilot_stats_daily
            # 2026-12-13: the same page for everybody at /leaders (no login); /admin/leaders stays for the admins
            _pub = not self.path.startswith('/admin/')
            if not _pub and not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><a href='/'>&larr; Back</a>"); return
            _q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            _period = _q.get('period', ['week'])[0]
            _room = _q.get('room', ['all'])[0]
            import datetime as _dt
            _today = _dt.datetime.utcnow().date()
            _mon = _today - _dt.timedelta(days=_today.weekday())
            _m1 = _today.replace(day=1)
            _periods = {
                'week':       ('This week',  _mon, _today),
                'lastweek':   ('Last week',  _mon - _dt.timedelta(days=7), _mon - _dt.timedelta(days=1)),
                'month':      ('This month', _m1, _today),
                'lastmonth':  ('Last month', (_m1 - _dt.timedelta(days=1)).replace(day=1), _m1 - _dt.timedelta(days=1)),
            }
            if _period not in _periods:
                _period = 'week'
            _plabel, _d0, _d1 = _periods[_period]
            conn = sqlite3.connect(SRV['db_path'])
            try:
                _has = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='pilot_stats_daily'").fetchone()
                _dcols = [r[1] for r in conn.execute("PRAGMA table_info(pilot_stats_daily)").fetchall()] if _has else []
                _rooms = conn.execute("SELECT room_id, room_name FROM rooms ORDER BY room_name").fetchall()
                _rname = {int(r[0]): (r[1] or f'Arena {r[0]}') for r in _rooms}
                if _pub:                      # the public page offers the arenas that have something in this period
                    _live = {int(r[0]) for r in conn.execute("SELECT DISTINCT room_id FROM pilot_stats_daily WHERE day >= ? AND day <= ?",
                                                             (_d0.isoformat(), _d1.isoformat())).fetchall()} if _has else set()
                    _rname = {k: v for k, v in _rname.items() if k in _live}
                _sq = {int(r[0]): (r[1], r[2]) for r in conn.execute("SELECT squadron_id, name, tag FROM squadrons").fetchall()}
                _where = "day >= ? AND day <= ?"
                _args = [_d0.isoformat(), _d1.isoformat()]
                if _room != 'all' and _room.isdigit():
                    _where += " AND room_id = ?"; _args.append(int(_room))
                def _top(col, by_squad, extra=''):
                    if not _has or col not in _dcols:
                        return []
                    if by_squad:
                        return conn.execute(f"SELECT squadron_id, SUM({col}) v FROM pilot_stats_daily WHERE {_where} "
                                            f"AND squadron_id > 0 {extra} GROUP BY squadron_id HAVING v > 0 ORDER BY v DESC LIMIT 10",
                                            _args).fetchall()
                    return conn.execute(f"SELECT pilot, SUM({col}) v FROM pilot_stats_daily WHERE {_where} {extra} "
                                        f"GROUP BY pilot HAVING v > 0 ORDER BY v DESC LIMIT 10", _args).fetchall()
                # TC triggers only count in TC rooms (the trigger hook only fires there anyway)
                _boards = [
                    ('Most time online', 'online_s', 'time'),
                    ('Most kills', 'kills', 'n'),
                    ('Most TC triggers', 'triggers', 'n'),
                    ('Most ship kills', 'ships', 'n'),           # 2026-12-13: server v968f12y writes the column
                ]
                def _fmt(v, kind):
                    if kind == 'time':
                        v = int(v or 0); return f'{v // 3600}h {(v % 3600) // 60:02d}m'
                    return str(int(v or 0))
                def _table(title, rows, kind, squad):
                    if not rows:
                        return f"<div class='card' style='flex:1; min-width:280px;'><h3 style='margin-top:0;'>{title}</h3><p style='color:#888;'>No data yet.</p></div>"
                    trs = ''
                    for i, (k, v) in enumerate(rows):
                        if squad:
                            nm, tg = _sq.get(int(k), (f'Squadron {k}', ''))
                            label = hesc(str(nm)) + (f' [{hesc(str(tg))}]' if tg else '')
                        else:
                            label = hesc(str(k))
                        star = ' &#9733;' if i == 0 else ''
                        style = " style='font-weight:bold; background:#fff8dc;'" if i == 0 else ''
                        trs += f"<tr{style}><td>{i + 1}</td><td>{label}{star}</td><td style='text-align:right;'>{_fmt(v, kind)}</td></tr>"
                    return (f"<div class='card' style='flex:1; min-width:280px;'><h3 style='margin-top:0;'>{title}</h3>"
                            f"<table><tr><th>#</th><th>{'Squadron' if squad else 'Pilot'}</th><th></th></tr>{trs}</table></div>")
                _html = ''
                for title, col, kind in _boards:
                    _html += (f"<h2>{title}</h2><div style='display:flex; gap:16px; flex-wrap:wrap;'>"
                              + _table('Player', _top(col, False), kind, False)
                              + _table('Squadron', _top(col, True), kind, True) + "</div>")
            finally:
                conn.close()
            _popts = ''.join(f"<option value='{k}'{' selected' if k == _period else ''}>{v[0]}</option>" for k, v in _periods.items())
            _ropts = "<option value='all'>All arenas</option>" + ''.join(
                f"<option value='{rid}'{' selected' if str(rid) == _room else ''}>{hesc(nm)}</option>" for rid, nm in _rname.items())
            if _pub:
                _nav = ('<div class="nav"><a href="/">&larr; Back to Dashboard</a> | '
                        '<a href="/ladder" style="color:#17a2b8;">Ladder Board</a></div>')
            else:
                _nav = ('<div class="nav"><a href="/admin">&larr; Back to Administration</a> | '
                        '<a href="/leaders" style="color:#198754;">The public page (/leaders)</a></div>')
            _act = '/leaders' if _pub else '/admin/leaders'
            content = f"""
                {_nav}
                <h1>Player &amp; Squadron of the {'Week' if 'week' in _period else 'Month'}</h1>
                <form method="GET" action="{_act}" style="margin-bottom:12px;">
                  <select name="period" style="padding:6px;">{_popts}</select>
                  <select name="room" style="padding:6px;">{_ropts}</select>
                  <button type="submit" style="width:auto; padding:6px 14px;">Show</button>
                </form>
                <p style="color:#888;">{_plabel}: {_d0.isoformat()} to {_d1.isoformat()} (UTC days, weeks start Monday).
                Time online counts time inside an arena's world, not the lobby. A pilot's squadron is the one he
                flew under when the time or kill was recorded. The starred row is the player / squadron of the period.
                A ship kill is a ship credit: at least a tenth of the damage on a ship that went down (the 'Ships' row of the
                HQ Scores screen) - several pilots can earn one on the same ship.</p>
                {_html}"""
            self.send_html(content)

        elif self.path.split('?')[0] == '/admin/ips':
            # 2026-12-14 (b): the addresses accounts log in from (table account_ips) - admins only
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><a href='/'>&larr; Back</a>"); return
            self.send_html(ips_page(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)))

        elif self.path.split('?')[0] == '/admin/conduct':
            # 2026-12-13 (c): the staff conduct log (table pilot_conduct, game server v968f12z) - admins only
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><a href='/'>&larr; Back</a>"); return
            self.send_html(conduct_page(urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)))

        elif self.path.startswith('/admin/lobby_news'):
            # v731f5: edit the lobby News page (msg 202): the right-hand news lines and the left
            # welcome pane. Files live next to server.py so the game server picks them up live.
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><a href='/'>&larr; Back</a>"); return
            _dir = os.path.dirname(os.path.abspath(SRV.get('server_py') or __file__))
            def _rd(nm):
                try:
                    with open(os.path.join(_dir, nm), 'r', encoding='utf-8', errors='replace') as f:
                        return f.read()
                except Exception:
                    return ''
            _saved = 'saved' in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            content = f"""
                <div class="nav"><a href="/">&larr; Back to Dashboard</a></div>
                <h1>Lobby News</h1>
                {'<p style="color:#198754;"><strong>Saved.</strong> Pilots see it when they open the News page (or on their next login).</p>' if _saved else ''}
                <div class="card">
                  <p style="color:#888; max-width:640px;">The <strong>News</strong> lines fill the right-hand pane of the
                  lobby's News page, one line each, in order. The <strong>Welcome</strong> text replaces the left pane
                  (the client's built-in "you are in offline mode" message). Plain text; keep lines under ~120
                  characters or they are trimmed. Leave Welcome empty to keep the client's own text.</p>
                  <form method="POST" action="/admin/lobby_news">
                    <h3>News (right pane)</h3>
                    <textarea name="news" rows="14" style="width:100%; font-family:monospace;">{hesc(_rd('lobby_news.txt'))}</textarea>
                    <h3>Welcome (left pane)</h3>
                    <textarea name="welcome" rows="8" style="width:100%; font-family:monospace;">{hesc(_rd('lobby_welcome.txt'))}</textarea>
                    <p><button type="submit">Save</button></p>
                  </form>
                </div>"""
            self.send_html(content)

        elif self.path == '/login':
            content = web_page('login', text=ticker_counts())
            self.send_html(content)

        elif self.path == '/register':
            content = web_page('register')
            self.send_html(content)
            
        elif self.path == '/logout':
            self.send_response(302)
            self.send_header('Set-Cookie', 'session=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT')
            self.send_header('Location', '/login')
            self.end_headers()

        elif self.path.startswith('/download'):
            if not user:
                self.send_error(401, 'Unauthorized')
                return
                
            try:
            
                ticket_bytes, pid_hex = SRV['get_existing_ticket'](user)
                # Tell the launcher the client path THIS account has stored, so it can
                # save the ticket next to the right FA.exe and launch it - instead of
                # relying on a path hard-coded in launcher.ini. Header must be latin-1
                # safe (HTTP header), so we percent-safe it minimally.
                try:
                    conn = sqlite3.connect(SRV['db_path'])
                    row = conn.execute("SELECT client_path FROM accounts WHERE account_name=?", (user,)).fetchone()
                    conn.close()
                    client_path = (row[0] if row and row[0] else DEFAULT_CLIENT_PATH)
                except Exception:
                    client_path = DEFAULT_CLIENT_PATH
                self.send_response(200)
                self.send_header('Content-Type', 'application/octet-stream')
                self.send_header('Content-Disposition', f'attachment; filename="ticket_{pid_hex}.vr1"')
                # Custom header the FA launcher reads to locate the game client.
                self.send_header('X-Game-Client-Path', client_path)
                self.end_headers()
                self.wfile.write(ticket_bytes)
            except Exception as e:
                self.send_error(500, f"Error generating ticket: {str(e)}")
        elif self.path == '/admin/logs':
            if not is_user_admin(user):
                self.send_html("<h2>Access Denied</h2><a href='/'>&larr; Back</a>")
                return
            self.send_html(LOG_CONSOLE_PAGE)
        elif self.path.startswith('/admin/logs.json'):
            if not _log_read_ok(self, user):
                self.send_error(403); return
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            level = (qs.get('level', ['INFO'])[0] or 'INFO').upper()
            getter = SRV.get('get_logs')
            lines = []
            if getter:
                try:
                    raw = getter(500, 'DEBUG')
                except Exception:
                    raw = []
                order = {'DEBUG': 10, 'INFO': 20, 'WARNING': 30, 'ERROR': 40}
                want = order.get(level, 20)
                for ln in raw:
                    lv = _infer_level_from_line(ln)
                    if order.get(lv, 20) >= want:
                        lines.append({'level': lv, 'line': ln})
            # v418f5: piggyback the live player counts on the poll the console already makes
            # every 2s - no extra endpoint, no extra request, counter is as fresh as the log.
            counts = None
            pc = SRV.get('player_counts')
            if pc:
                try:
                    counts = pc()
                except Exception:
                    counts = None
            body = json.dumps({'lines': lines, 'players': counts,
                               'version': SRV.get('version')}).encode('utf-8')     # v798f5: server build on the console
            self._perf_ready = time.time()     # 2026-09-29 WEBPERF: built; the rest is transfer
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)
        elif self.path.startswith('/admin/evs_library.json'):
            # v958f5e: event-script library listing for the Events tab
            if not is_user_admin(user):
                self.send_error(403); return
            _evs_lib_json(self, 200, {'dir': _evs_lib_dir(), 'scripts': _evs_lib_list()})

        elif self.path.startswith('/admin/evs_library_get'):
            if not is_user_admin(user):
                self.send_error(403); return
            _q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            _n = _evs_lib_safe(_q.get('name', [''])[0])
            _p = os.path.join(_evs_lib_dir(), _n + '.json') if _n else ''
            if not _n or not os.path.isfile(_p):
                _evs_lib_json(self, 404, {'ok': False, 'error': 'no such script'}); return
            with open(_p, encoding='utf-8') as f:
                _txt = f.read()
            if 'download' in _q:
                body = _txt.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Disposition', f'attachment; filename="{_n}.json"')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers(); self.wfile.write(body)
            else:
                _evs_lib_json(self, 200, {'ok': True, 'name': _n, 'script': _txt})

        elif self.path.startswith('/admin/logfiles.json'):
            # v321: directory listing for the admin Logs tab. Loaded lazily by the page so
            # /admin stays fast even with hundreds of run_*.log files accumulated.
            if not _log_read_ok(self, user):
                self.send_error(403); return
            files = _list_log_files()
            body = json.dumps({'dir': _log_dir() or '', 'files': files}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        elif self.path.startswith('/admin/stallfiles.json'):
            # v418f5: listing for the Stall Dumps sub-tab (STALL-WATCH flight recorder).
            if not is_user_admin(user):
                self.send_error(403); return
            files = _list_stall_files()
            body = json.dumps({'dir': _stall_dir() or '', 'files': files}).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(body)

        elif self.path.startswith('/admin/log_download'):
            if not _log_read_ok(self, user):
                self.send_error(403); return
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            name = q.get('name', [''])[0]
            # v418f5: src=stall selects the flightrec root. The parameter picks WHICH of the
            # two pre-defined roots resolves the bare filename - it is never part of a path.
            src_kind = q.get('src', [''])[0]
            path = _safe_stall_path(name) if src_kind == 'stall' else _safe_log_path(name)
            if not path:
                SRV['log']('WEB', f'log download REJECTED for {user!r}: name={name!r} src={src_kind!r}')
                self.send_error(404); return
            try:
                size = os.path.getsize(path)
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain; charset=utf-8')
                self.send_header('Content-Length', str(size))
                self.send_header('Content-Disposition',
                                 'attachment; filename="' + name + '"')
                self.end_headers()
                # Stream in chunks rather than read()-ing the whole file: some run logs are
                # megabytes, and the live server.log is being APPENDED TO while we read. We
                # send exactly the `size` bytes we advertised, so a file that grows mid-read
                # can't desync Content-Length from the body.
                sent = 0
                with open(path, 'rb') as f:
                    while sent < size:
                        chunk = f.read(min(65536, size - sent))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        sent += len(chunk)
                    if sent < size:                 # file shrank (rotated) mid-read: pad so
                        self.wfile.write(b'\n' * (size - sent))   # the body matches the header
                SRV['log']('WEB', f'Admin {user} downloaded log {name} ({size} bytes)')
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                pass                                # client cancelled the download; harmless
            except Exception as e:
                SRV['log']('WEB', f'log download failed for {name!r}: {e!r}')

        elif self.path.startswith('/admin/log_view'):
            # Show the TAIL of a log in the browser, so a 2 MB run log can be peeked at
            # without downloading it.
            if not _log_read_ok(self, user):
                self.send_error(403); return
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            name = q.get('name', [''])[0]
            try:
                kb = max(1, min(1024, int(q.get('kb', ['128'])[0])))
            except (ValueError, TypeError):
                kb = 128
            src_kind = q.get('src', [''])[0]      # v418f5: same two-root selection as download
            path = _safe_stall_path(name) if src_kind == 'stall' else _safe_log_path(name)
            if not path:
                SRV['log']('WEB', f'log view REJECTED for {user!r}: name={name!r} src={src_kind!r}')
                self.send_error(404); return
            try:
                size = os.path.getsize(path)
                want = kb * 1024
                with open(path, 'rb') as f:
                    if size > want:
                        f.seek(size - want)
                        f.readline()               # drop the partial first line
                    data = f.read()
                text = data.decode('utf-8', 'replace')
            except Exception as e:
                self.send_html(f"<h2 style='color:red;'>Could not read log</h2><p>{hesc(str(e))}</p>"
                               "<a href='/admin'>&larr; Back to Admin</a>")
                return
            trunc = ('<p style="color:#c60;">Showing the last '
                     + str(kb) + ' KB of ' + f'{size/1024.0:,.0f}' + ' KB &mdash; '
                     + '<a href="/admin/log_view?name=' + urllib.parse.quote(name) + '&kb=1024">last 1 MB</a>'
                     + ' &middot; <a href="/admin/log_download?name=' + urllib.parse.quote(name)
                     + '">download the whole file</a></p>') if size > want else ''
            self.send_html(
                '<div class="nav"><a href="/admin">&larr; Back to Admin</a></div>'
                '<h1>' + hesc(name) + '</h1>' + trunc
                + '<pre style="background:#1e1e1e;color:#ddd;padding:12px;border-radius:6px;'
                  'height:70vh;overflow:auto;font-size:12px;line-height:1.4;'
                  'white-space:pre-wrap;word-break:break-word;">' + hesc(text) + '</pre>')

        else:
            self.send_error(404)

    def do_POST(self):
        _t0 = time.time()   # v475 [WEBPERF] - see do_GET (2026-09-29 build/send split)
        self._perf_ready = None
        try:
            self._do_POST_inner()
        finally:
            self._perf_log('POST', _t0)

    def _do_POST_inner(self):
        if self.path.split('?')[0] == '/auth':      # 2026-09-30: website login API - JSON body,
            return _auth_handle_post(self)          # read by the handler itself, not as a form
        content_length = int(self.headers.get('Content-Length', 0))
        post_data = self.rfile.read(content_length).decode('utf-8')
        qs = urllib.parse.parse_qs(post_data)
        
        user = self.get_current_user()

        if self.path == '/admin/evs_library':
            # v958f5e: save / delete an event script in the server library (JSON reply for the page's JS)
            if not is_user_admin(user):
                _evs_lib_json(self, 403, {'ok': False, 'error': 'admin only'}); return
            _act = qs.get('action', [''])[0]
            _n = _evs_lib_safe(qs.get('name', [''])[0])
            if not _n:
                _evs_lib_json(self, 400, {'ok': False, 'error': 'give the script a name (letters, digits, space, - _ . )'}); return
            _p = os.path.join(_evs_lib_dir(), _n + '.json')
            if _act == 'delete':
                try:
                    os.remove(_p)
                    SRV['log']('WEB', f'{user} deleted event script "{_n}" from the library')
                    _evs_lib_json(self, 200, {'ok': True, 'scripts': _evs_lib_list()})
                except FileNotFoundError:
                    _evs_lib_json(self, 404, {'ok': False, 'error': 'no such script'})
                except Exception as e:
                    _evs_lib_json(self, 500, {'ok': False, 'error': str(e)})
                return
            _txt = qs.get('script', [''])[0].strip()
            try:
                _obj = json.loads(_txt)
                if not isinstance(_obj, dict):
                    raise ValueError('the script must be a JSON object')
                _chk = SRV.get('evs_parse')
                if _chk:
                    _sc, _err = _chk(_txt)
                    if _err:
                        raise ValueError(_err)
                _txt = json.dumps(_obj, indent=2)
            except Exception as e:
                _evs_lib_json(self, 400, {'ok': False, 'error': f'not a valid event script: {e}'}); return
            try:
                with open(_p, 'w', encoding='utf-8') as f:
                    f.write(_txt)
                SRV['log']('WEB', f'{user} saved event script "{_n}" to the library ({len(_txt)} bytes)')
                _evs_lib_json(self, 200, {'ok': True, 'name': _n, 'scripts': _evs_lib_list()})
            except Exception as e:
                _evs_lib_json(self, 500, {'ok': False, 'error': str(e)})
            return

        if self.path == '/admin/badwords':
            if not is_user_admin(user):
                self.send_response(302); self.send_header('Location', '/'); self.end_headers(); return
            _dir = os.path.dirname(os.path.abspath(SRV.get('server_py') or __file__))
            _txt = qs.get('words', [''])[0].replace('\r\n', '\n')
            try:
                with open(os.path.join(_dir, 'badwords.txt'), 'w', encoding='utf-8') as f:
                    f.write(_txt)
                SRV['log']('WEB', f'{user} updated the chat word filter ({len([l for l in _txt.splitlines() if l.strip() and not l.strip().startswith("#")])} entries)')
            except Exception as e:
                SRV['log']('WEB', f'badwords save failed: {e!r}')
            self.send_response(302); self.send_header('Location', '/admin/badwords?saved=1'); self.end_headers()
            return

        if self.path == '/admin/motd':
            # v891f5: save the message of the day (admin only)
            if not is_user_admin(user):
                self.send_response(302); self.send_header('Location', '/'); self.end_headers(); return
            _dir = os.path.dirname(os.path.abspath(SRV.get('server_py') or __file__))
            _txt = qs.get('motd', [''])[0].replace('\r\n', '\n')
            try:
                with open(os.path.join(_dir, 'motd.txt'), 'w', encoding='utf-8') as f:
                    f.write(_txt)
                SRV['log']('WEB', f'{user} updated the message of the day ({len([l for l in _txt.splitlines() if l.strip()])} line(s))')
            except Exception as e:
                SRV['log']('WEB', f'motd save failed: {e!r}')
            self.send_response(302); self.send_header('Location', '/admin/motd?saved=1'); self.end_headers()
            return

        if self.path == '/admin/lobby_news':
            # v731f5: save the lobby News / Welcome text (admin only)
            if not is_user_admin(user):
                self.send_response(302); self.send_header('Location', '/'); self.end_headers(); return
            _dir = os.path.dirname(os.path.abspath(SRV.get('server_py') or __file__))
            for _key, _nm in (('news', 'lobby_news.txt'), ('welcome', 'lobby_welcome.txt')):
                _txt = qs.get(_key, [''])[0].replace('\r\n', '\n')
                try:
                    with open(os.path.join(_dir, _nm), 'w', encoding='utf-8') as f:
                        f.write(_txt)
                except Exception as e:
                    SRV['log']('WEB', f'lobby news save failed ({_nm}): {e!r}')
            SRV['log']('WEB', f'{user} updated the lobby news '
                              f'({len(qs.get("news", [""])[0].splitlines())} news line(s), '
                              f'{len(qs.get("welcome", [""])[0].strip())} welcome chars)')
            # v870f5: NO push to connected clients here - the News pane is append-only until the client
            # re-opens the page and asks again (0xca), and an unsolicited push would double the text.
            # The request is now always answered (the pilot-select push that swallowed it is gone),
            # so pilots see the edit the next time they open the News tab.
            self.send_response(302); self.send_header('Location', '/admin/lobby_news?saved=1'); self.end_headers()
            return

        if self.path == '/register':
            acct = qs.get('account_name', [''])[0].strip()
            pwd = qs.get('password', [''])[0].strip()
            
            if acct and pwd:
                try:
                    SRV['generate_ticket'](acct) 
                    
                    conn = sqlite3.connect(SRV['db_path'])
                    is_adm = 1 if acct.lower() == 'admin' else 0
                    conn.execute("UPDATE accounts SET web_password=?, is_admin=? WHERE account_name=?", (hash_password(pwd), is_adm, acct))
                    conn.commit()
                    conn.close()
                    
                    ip_web_note(self, acct, 'reg')                       # 2026-12-14 (b): the address it was registered from (staff only)
                    self.send_html(web_page('register_ok', text={'account': acct}))
                except Exception as e:
                    self.send_html(web_page('register_failed', text={'error': str(e)}))

        elif self.path == '/login':
            acct = qs.get('account_name', [''])[0].strip()
            pwd = qs.get('password', [''])[0].strip()
            
            conn = sqlite3.connect(SRV['db_path'])
            record = conn.execute("SELECT web_password FROM accounts WHERE account_name=?", (acct,)).fetchone()
            conn.close()
            
            if record and record[0] == hash_password(pwd):
                token = secrets.token_hex(16)
                WEB_SESSIONS[token] = acct
                ip_web_note(self, acct, 'web')                           # 2026-12-14 (b): the address of a website login (staff only)
                self.send_response(302)
                self.send_header('Set-Cookie', f'session={token}; Path=/; HttpOnly')
                self.send_header('Location', '/')
                self.end_headers()
            else:
                self.send_html(web_page('login_failed'))

        elif self.path == '/update_path':
            # 2026-11-03: retired - the client path is the launcher's local launcher.ini business now
            # (an old page still posting here just lands back on the front page; nothing is stored).
            if not user: return self.send_error(401)
            self.send_response(302)
            self.send_header('Location', '/')
            self.end_headers()

        elif self.path == '/launch':
            if not user: return self.send_error(401)
            
            conn = sqlite3.connect(SRV['db_path'])
            client_path = conn.execute("SELECT client_path FROM accounts WHERE account_name=?", (user,)).fetchone()[0]
            conn.close()
            client_path = client_path if client_path else DEFAULT_CLIENT_PATH
            
            try:
                ticket_bytes, pid_hex = SRV['get_existing_ticket'](user)
                
                game_dir = os.path.dirname(client_path)
                ticket_path = os.path.join(game_dir, 'ticket.vr1')
                with open(ticket_path, 'wb') as f:
                    f.write(ticket_bytes)
                
                cmd_string = f'"{client_path}" /NET /Name:{pid_hex} /MK:0 "/MCD1:0 /MCD2:0 /MTD:0 /NoPreload /PPS:5 /FPS:50 /SDM:1000"'
                
                SRV['log']('WEB', f'Launching game locally for {user}: {cmd_string}')
                subprocess.Popen(cmd_string, cwd=game_dir)
                
                self.send_html(f"<h2>Game Launched!</h2><p>Deployed to: {game_dir}</p><a href='/'>Back to Dashboard</a>")
            except Exception as e:
                self.send_html(f"<h2 style='color:red;'>Launch Error</h2><p>{str(e)}</p><a href='/'>Back</a>")
                
        elif self.path == '/squadrons/manage':
            # v851f5: commander/officer management of their own squadron (see the GET card)
            if not user: return self.send_error(401)
            sid = qs.get('squadron_id', [''])[0].strip(); member = qs.get('member', [''])[0].strip()
            op = qs.get('op', [''])[0].strip()
            if not sid.isdigit() or not member:
                return self.send_error(400)
            conn = sqlite3.connect(SRV['db_path'])
            try:
                _mypilots = [p for (p,) in conn.execute("SELECT pilot_name FROM pilots WHERE account_name=?", (user,)).fetchall()]
                _my = conn.execute(
                    "SELECT role FROM squadron_members WHERE squadron_id=? AND status='approved' AND account_name IN (%s) "
                    "ORDER BY CASE role WHEN 'commander' THEN 0 WHEN 'officer' THEN 1 ELSE 2 END LIMIT 1"
                    % ','.join('?' * max(1, len(_mypilots))), (int(sid), *(_mypilots or ['']))).fetchone()
                _myrole = _my[0] if _my else None
                if _myrole not in ('commander', 'officer'):
                    conn.close(); return self.send_error(403)
                _trow = conn.execute("SELECT role, status FROM squadron_members WHERE squadron_id=? AND account_name=?",
                                     (int(sid), member)).fetchone()
                if _trow is None:
                    conn.close(); return self.send_error(404)
                _trole = _trow[0]
                # v871f5: an officer may not REMOVE or re-ROLE the commander, but may set anyone's tag
                # (the CO's ^CO included) - the blanket rule refused an officer tagging his own CO (403)
                if _myrole == 'officer' and (op == 'setrole' or (_trole == 'commander' and op == 'remove')):
                    conn.close(); return self.send_error(403)
                msg = ''
                if op == 'setrole':
                    role = qs.get('role', ['member'])[0].strip()
                    if role in ('member', 'officer', 'commander'):
                        conn.execute("UPDATE squadron_members SET role=? WHERE squadron_id=? AND account_name=?", (role, int(sid), member))
                        if role == 'commander':
                            conn.execute("UPDATE squadrons SET commander=? WHERE squadron_id=?", (member, int(sid)))
                            conn.execute("UPDATE squadron_members SET role='officer' WHERE squadron_id=? AND role='commander' AND account_name<>?", (int(sid), member))
                        msg = f'{member} role -> {role}'
                elif op == 'remove':
                    conn.execute("DELETE FROM squadron_members WHERE squadron_id=? AND account_name=?", (int(sid), member))
                    _c = conn.execute("SELECT commander FROM squadrons WHERE squadron_id=?", (int(sid),)).fetchone()
                    if _c and _c[0] == member:
                        conn.execute("UPDATE squadrons SET commander='' WHERE squadron_id=?", (int(sid),))
                    msg = f'{member} removed'
                elif op == 'approve':
                    conn.execute("UPDATE squadron_members SET status='approved' WHERE squadron_id=? AND account_name=?", (int(sid), member))
                    msg = f'{member} approved'
                elif op == 'setrank':
                    rank = qs.get('rank', [''])[0].strip()[:6]
                    _allowed = set('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-')
                    if any(c not in _allowed for c in rank):
                        conn.close(); return self.send_html("<h2 style='color:red;'>Tag may use letters, digits, _ and - only</h2><a href='/squadrons'>Back</a>")
                    _base = member.split('^', 1)[0]
                    new_name = (_base + '^' + rank) if rank else _base
                    if new_name != member:
                        if len(new_name) > 24:
                            conn.close(); return self.send_html("<h2 style='color:red;'>Name with tag would exceed 24 characters</h2><a href='/squadrons'>Back</a>")
                        if conn.execute("SELECT 1 FROM pilots WHERE pilot_name=?", (new_name,)).fetchone():
                            conn.close(); return self.send_html(f"<h2 style='color:red;'>A pilot named {hesc(new_name)} already exists</h2><a href='/squadrons'>Back</a>")
                        # the rename with the v850 carry-over: pilot record, membership rows, command
                        conn.execute("UPDATE pilots SET pilot_name=? WHERE pilot_name=?", (new_name, member))
                        conn.execute("UPDATE squadron_members SET account_name=? WHERE account_name=?", (new_name, member))
                        conn.execute("UPDATE squadrons SET commander=? WHERE commander=?", (new_name, member))
                        msg = f'{member} -> {new_name}'
                conn.commit()
                if msg:
                    SRV['log']('WEB', f'{user} ({_myrole}) squadron {sid}: {msg}')
            finally:
                conn.close()
            self.send_response(302); self.send_header('Location', '/squadrons'); self.end_headers()

        elif self.path == '/squadrons/create':
            if not user: return self.send_error(401)
            name = qs.get('name', [''])[0].strip()[:31]
            tag = qs.get('tag', [''])[0].strip()[:31]
            motto = qs.get('motto', [''])[0].strip()
            password = qs.get('password', [''])[0].strip()[:31]
            commander = qs.get('commander', [''])[0].strip()
            if name and commander:
                try:
                    conn = sqlite3.connect(SRV['db_path'])
                    # the commander must be one of THIS account's pilots (squadrons are per-pilot,
                    # keyed by pilot name to match in-game membership)
                    owns = conn.execute("SELECT 1 FROM pilots WHERE account_name=? AND pilot_name=?",
                                        (user, commander)).fetchone()
                    if owns:
                        _now = time.strftime('%Y-%m-%d %H:%M:%S')
                        cur = conn.execute(
                            "INSERT INTO squadrons(name, tag, password, motto, status, commander, created_at) "
                            "VALUES(?,?,?,?, 'pending', ?, ?)", (name, tag, password, motto, commander, _now))
                        sid = cur.lastrowid
                        conn.execute(
                            "INSERT INTO squadron_members(squadron_id, account_name, role, status, joined_at) "
                            "VALUES(?,?, 'commander', 'approved', ?)", (sid, commander, _now))
                        conn.commit()
                        SRV['log']('WEB', f'{user} created squadron {name!r} cmdr={commander!r} (pending, id={sid})')
                    conn.close()
                except Exception as e:
                    SRV['log']('WEB', f'{user} create squadron failed: {e}')
            self.send_response(302); self.send_header('Location', '/squadrons'); self.end_headers()

        elif self.path == '/admin/ips_backfill':
            # 2026-12-14 (b): read the old run logs into account_ips - its own process (fa_ip_backfill.py), admins only
            if not is_user_admin(user): return self.send_error(403)
            _ok, _why = ips_backfill_start()
            SRV['log']('WEB', f'Admin {user} asked for the address history from the run logs: {_why}')
            self.send_response(302)
            self.send_header('Location', '/admin/ips?bf=' + ('1' if _ok else '0') + '#history')
            self.end_headers()

        elif self.path == '/admin/delete_user':
            if not is_user_admin(user): return self.send_error(403)
            target_user = qs.get('account_name', [''])[0].strip()
            if target_user and target_user != user:
                conn = sqlite3.connect(SRV['db_path'])
                # Delete from accounts and cascade to pilots
                conn.execute("DELETE FROM accounts WHERE account_name=?", (target_user,))
                try:    # 2026-12-15 (f): the pre-split records of its pilots
                    conn.execute("DELETE FROM pilots_pre_split WHERE pilot_name IN (SELECT pilot_name FROM pilots WHERE account_name=?)", (target_user,))
                except Exception:
                    pass
                conn.execute("DELETE FROM pilots WHERE account_name=?", (target_user,))
                try:    # 2026-12-14 (b): its address history stays for the staff, under a name that says so
                    conn.execute("UPDATE OR REPLACE account_ips SET account=? WHERE account=?",
                                 (f'{target_user} (deleted {time.strftime("%Y-%m-%d", time.gmtime())})', target_user))
                except Exception:
                    pass
                conn.commit()
                conn.close()
                SRV['log']('WEB', f'Admin {user} deleted account: {target_user}')
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/reset_password':
            if not is_user_admin(user): return self.send_error(403)
            target_user = qs.get('account_name', [''])[0].strip()
            new_pwd = qs.get('new_password', [''])[0].strip()
            if target_user and new_pwd:
                conn = sqlite3.connect(SRV['db_path'])
                conn.execute("UPDATE accounts SET web_password=? WHERE account_name=?", (hash_password(new_pwd), target_user))
                conn.commit()
                conn.close()
                SRV['log']('WEB', f'Admin {user} reset password for: {target_user}')
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/set_admin':
            # v418f5: promote/demote an account. Any admin may flip any OTHER account's
            # is_admin flag. Two refusals, enforced here (not merely hidden in the HTML):
            #   * your own account - self-demotion mid-session is a lock-out footgun, and
            #     self-"promotion" is a no-op (you got here, so you are already admin);
            #   * the built-in 'admin' account - init_db pins is_admin=1 on every start,
            #     so a demote would silently revert on restart. Refusing is honest.
            if not is_user_admin(user): return self.send_error(403)
            target_user = qs.get('account_name', [''])[0].strip()
            make_admin = 1 if qs.get('make_admin', ['0'])[0].strip() == '1' else 0
            if target_user and target_user != user and target_user != 'admin':
                conn = sqlite3.connect(SRV['db_path'])
                cur = conn.execute("UPDATE accounts SET is_admin=? WHERE account_name=?",
                                   (make_admin, target_user))
                conn.commit()
                conn.close()
                if cur.rowcount:
                    verb = 'promoted' if make_admin else 'demoted'
                    SRV['log']('WEB', f'Admin {user} {verb} account: {target_user} (is_admin={make_admin})')
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/squadron_approve':
            if not is_user_admin(user): return self.send_error(403)
            sid = qs.get('squadron_id', [''])[0].strip()
            if sid.isdigit():
                conn = sqlite3.connect(SRV['db_path'])
                conn.execute("UPDATE squadrons SET status='approved' WHERE squadron_id=?", (int(sid),))
                conn.commit(); conn.close()
                SRV['log']('WEB', f'Admin {user} approved squadron id={sid}')
            self.send_response(302); self.send_header('Location', '/admin'); self.end_headers()

        elif self.path == '/admin/squadron_edit':
            if not is_user_admin(user): return self.send_error(403)
            sid = qs.get('squadron_id', [''])[0].strip()
            if sid.isdigit():
                name = qs.get('name', [''])[0].strip()[:31]
                tag = qs.get('tag', [''])[0].strip()[:31]
                motto = qs.get('motto', [''])[0].strip()
                password = qs.get('password', [''])[0].strip()[:31]
                if name:
                    conn = sqlite3.connect(SRV['db_path'])
                    conn.execute("UPDATE squadrons SET name=?, tag=?, motto=?, password=? WHERE squadron_id=?",
                                 (name, tag, motto, password, int(sid)))
                    conn.commit(); conn.close()
                    SRV['log']('WEB', f'Admin {user} edited squadron id={sid} name={name!r}')
            self.send_response(302); self.send_header('Location', '/admin'); self.end_headers()

        elif self.path == '/admin/squadron_delete':
            if not is_user_admin(user): return self.send_error(403)
            sid = qs.get('squadron_id', [''])[0].strip()
            if sid.isdigit():
                conn = sqlite3.connect(SRV['db_path'])
                conn.execute("DELETE FROM squadron_members WHERE squadron_id=?", (int(sid),))
                conn.execute("DELETE FROM squadrons WHERE squadron_id=?", (int(sid),))
                conn.commit(); conn.close()
                SRV['log']('WEB', f'Admin {user} deleted squadron id={sid}')
            self.send_response(302); self.send_header('Location', '/admin'); self.end_headers()

        elif self.path == '/admin/squadron_member':
            if not is_user_admin(user): return self.send_error(403)
            sid = qs.get('squadron_id', [''])[0].strip()
            member = qs.get('member', [''])[0].strip()
            op = qs.get('op', [''])[0].strip()
            if sid.isdigit() and member:
                conn = sqlite3.connect(SRV['db_path'])
                if op == 'setrole':
                    role = qs.get('role', ['member'])[0].strip()
                    if role in ('member', 'officer', 'commander'):
                        conn.execute("UPDATE squadron_members SET role=? WHERE squadron_id=? AND account_name=?",
                                     (role, int(sid), member))
                        if role == 'commander':
                            conn.execute("UPDATE squadrons SET commander=? WHERE squadron_id=?", (member, int(sid)))
                elif op in ('remove', 'reject'):
                    conn.execute("DELETE FROM squadron_members WHERE squadron_id=? AND account_name=?",
                                 (int(sid), member))
                elif op == 'approve':
                    conn.execute("UPDATE squadron_members SET status='approved' "
                                 "WHERE squadron_id=? AND account_name=?", (int(sid), member))
                conn.commit(); conn.close()
                SRV['log']('WEB', f'Admin {user} squadron id={sid} member {member!r} op={op}')
            self.send_response(302); self.send_header('Location', '/admin'); self.end_headers()

        elif self.path == '/admin/edit_arena':
            if not is_user_admin(user): return self.send_error(403)
            try:
                rid = int(qs.get('room_id', ['0'])[0])
            except (ValueError, TypeError):
                rid = 0
            room_name = qs.get('room_name', [''])[0].strip() or 'Unnamed'
            category  = qs.get('category', [''])[0].strip() or 'Custom Arenas'
            status    = qs.get('status', ['open'])[0].strip()
            if status not in ('open', 'closed'):
                status = 'open'
            if rid:
                conn = sqlite3.connect(SRV['db_path'])
                rcols = [r[1] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()]
                # v475: the persistent checkbox lives in THIS form (row form -> this endpoint,
                # its own handler - the settings form posts elsewhere and never touches it).
                # Absence of the field = unchecked = 0, standard checkbox semantics.
                _pers = 1 if qs.get('persistent', [''])[0] == '1' else 0
                _pers_set = ', persistent=?' if 'persistent' in rcols else ''
                _pers_args = [_pers] if _pers_set else []
                if 'category' in rcols:
                    conn.execute("UPDATE rooms SET room_name=?, category=?, status=?"
                                 + _pers_set + " WHERE room_id=?",
                                 (room_name, category, status, *_pers_args, rid))
                else:
                    conn.execute("UPDATE rooms SET room_name=?, status=?"
                                 + _pers_set + " WHERE room_id=?",
                                 (room_name, status, *_pers_args, rid))
                conn.commit(); conn.close()
                SRV['log']('WEB', f"Admin {user} edited arena {rid}: name={room_name!r} title={category!r} "
                                  f"status={status}"
                                  + (f" persistent={_pers}" if _pers_set else ""))
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/edit_pilot':
            if not is_user_admin(user): return self.send_error(403)
            pilot = qs.get('pilot', [''])[0].strip()
            def _clamp(name, lo, hi, default=0):
                try:
                    v = int(qs.get(name, [str(default)])[0])
                except (ValueError, TypeError):
                    v = default
                return max(lo, min(hi, v))
            # v240: every column that feeds the msg-25 stat block (the HQ Scores screen).
            # (column, lo, hi) - the bounds match each slot's wire width so a typo can't corrupt the
            # packet. rank is capped at 12 because the client clamps anything higher to 12 anyway.
            SAVE_FIELDS = [
                ('rank',           0, 12),           # f0  u8
                ('deaths',         0, 65535),        # f1  u16  "Lost Pilots"
                ('kills_fighters', 0, 65535),        # f2  u16
                ('kills_bombers',  0, 65535),        # f3  u16
                ('planes_lost',    0, 65535),        # f4  u16
                ('kills',          0, 65535),        # f5  u16
                ('kills_in_a_row', 0, 255),          # f7  u8
                ('aces',           0, 255),          # f8  u8
                ('score',          -2147483648, 2147483647),   # f9  float (Fighter Score)
                ('bomber_score',   -2147483648, 2147483647),   # f10 float
                ('ai_fighters',    0, 65535),        # f11 u16
                ('ai_bombers',     0, 65535),        # f12 u16
                ('planes_lost_ai', 0, 65535),        # f13 u16
                ('ai_ships',       0, 65535),        # f16 u16
                ('ai_tanks',       0, 65535),        # f17 u16
                ('ai_ground',      0, 65535),        # f18 u16
                ('ai_buildings',   0, 65535),        # f19 u16
                # v410f5: per-mode ladder boards (web-only; same widths as career counterparts)
                ('score_ffa',      -2147483648, 2147483647),
                ('bscore_ffa',     -2147483648, 2147483647),
                ('kills_ffa',      0, 65535),
                ('deaths_ffa',     0, 65535),
                ('score_tc',       -2147483648, 2147483647),
                ('bscore_tc',      -2147483648, 2147483647),
                ('kills_tc',       0, 65535),
                ('deaths_tc',      0, 65535),
                ('score_events',   -2147483648, 2147483647),
                ('bscore_events',  -2147483648, 2147483647),
                ('kills_events',   0, 65535),
                ('deaths_events',  0, 65535),
            ]
            for _t in SCORE_TYPES:                                    # 2026-12-15 (f): the rest of each game type's set
                SAVE_FIELDS += [(f'rank_{_t}', 0, 12), (f'aces_{_t}', 0, 255), (f'kills_in_a_row_{_t}', 0, 255)]
                SAVE_FIELDS += [(f'{_b}_{_t}', 0, 65535) for _b in SCORE_TYPE_BASES if _b not in ('rank', 'aces', 'kills_in_a_row')]
            if pilot:
                conn = sqlite3.connect(SRV['db_path'])
                exists = conn.execute("SELECT 1 FROM pilots WHERE pilot_name=?", (pilot,)).fetchone()
                if exists:
                    pcols = [r[1] for r in conn.execute("PRAGMA table_info(pilots)").fetchall()]
                    # Only touch columns that (a) exist in this DB and (b) were actually posted, so an
                    # un-migrated DB or a partial form still saves cleanly.
                    upd = [(c, _clamp(c, lo, hi)) for c, lo, hi in SAVE_FIELDS
                           if c in pcols and c in qs]
                    if upd:
                        _was = None                                   # 2026-12-15 (f): the Total as it stood
                        if all(c in pcols for c in ('rank', 'score', 'bomber_score')):
                            _was = conn.execute("SELECT COALESCE(rank,0), COALESCE(score,0), COALESCE(bomber_score,0) FROM pilots WHERE pilot_name=?", (pilot,)).fetchone()
                        sets = ', '.join(f'{c}=?' for c, _v in upd)
                        args = [v for _c, v in upd] + [pilot]
                        conn.execute(f"UPDATE pilots SET {sets} WHERE pilot_name=?", args)
                        try:
                            _d = dict(upd)
                            if _was is not None and 'rank_ffa' in pcols:
                                _now = (_d.get('rank', _was[0]), _d.get('score', _was[1]), _d.get('bomber_score', _was[2]))
                                if tuple(_now) != tuple(int(v or 0) for v in _was):      # a Total typed by hand: his record 'from before the split'
                                    score_pre_set(conn, pilot, *_now)
                                _tot = score_total_refresh_sql(conn, pilot)
                                if _tot is not None:
                                    upd = [(c, v) for c, v in upd if c not in ('rank', 'score', 'bomber_score')] + [('rank', _tot[2]), ('score', _tot[0]), ('bomber_score', _tot[1])]
                        except Exception as _e:
                            SRV['log']('WEB', f'edit pilot {pilot!r}: the Total was not recomputed: {_e!r}')
                        conn.commit()
                        SRV['log']('WEB', f"Admin {user} edited pilot {pilot!r} stats: "
                                          + ' '.join(f'{c}={v}' for c, v in upd))
                conn.close()
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/console_cmd':
            # v317: run a server console command from the web. The command is queued onto the
            # SAME queue the server terminal feeds, so console_handler executes it identically;
            # its log('CONSOLE', ...) output shows up in the live stream on this page.
            if not is_user_admin(user): return self.send_error(403)
            cmd = qs.get('cmd', [''])[0].strip()
            runner = SRV.get('exec_console')
            if cmd and runner:
                try:
                    runner(cmd, 'web:' + str(user))
                    SRV['log']('WEB', f'Admin {user} ran console command: {cmd!r}')
                except Exception as e:
                    SRV['log']('WEB', f'console command failed: {e!r}')
            elif not runner:
                SRV['log']('WEB', 'console command ignored - server did not inject a runner')
            self.send_response(204)      # fetch() call; the page refreshes the log itself
            self.end_headers()

        elif self.path == '/admin/rename_account':
            if not is_user_admin(user): return self.send_error(403)
            old = qs.get('account_name', [''])[0].strip()
            ok, new = _valid_name(qs.get('new_name', [''])[0])
            if not ok:
                self.send_html(f"<h2 style='color:red;'>Rename failed</h2><p>{hesc(new)}</p>"
                               "<a href='/admin'>&larr; Back to Admin</a>")
                return
            conn = _connect()
            try:
                if not conn.execute("SELECT 1 FROM accounts WHERE account_name=?", (old,)).fetchone():
                    raise ValueError(f'No such account "{old}".')
                if new.lower() != old.lower() and _name_taken(conn, 'accounts', 'account_name', new):
                    raise ValueError(f'An account named "{new}" already exists.')
                done = _rename_everywhere(conn, ACCOUNT_REFS, old, new)
                conn.commit()
            except Exception as e:
                conn.rollback(); conn.close()
                self.send_html(f"<h2 style='color:red;'>Rename failed</h2><p>{hesc(str(e))}</p>"
                               "<a href='/admin'>&larr; Back to Admin</a>")
                return
            conn.close()
            # Keep any live web session pointing at the renamed account.
            for tok, who in list(WEB_SESSIONS.items()):
                if who == old:
                    WEB_SESSIONS[tok] = new
            SRV['log']('WEB', f'Admin {user} renamed account {old!r} -> {new!r} ({", ".join(done)})')
            self.send_html(
                "<h2>Account renamed</h2>"
                f"<p><strong>{hesc(old)}</strong> is now <strong>{hesc(new)}</strong>.<br>"
                f"<small style='color:#666;'>Updated: {hesc(', '.join(done) or 'nothing')}</small></p>"
                "<div class='card' style='border-left:4px solid #ffc107;'>"
                "<strong>The ticket must be re-downloaded.</strong><br>"
                "The player_id is unchanged, so all pilots, stats and arenas stay attached - but the "
                "account name is stored <em>inside</em> the .vr1 ticket, and the game server "
                "identifies a connection by the name in the ticket before anything else. Until this "
                "account logs in to the web page and launches/downloads again, its old ticket will "
                "re-create the old account name on connect.</div>"
                "<a href='/admin'>&larr; Back to Admin</a>")

        elif self.path == '/admin/rename_pilot':
            if not is_user_admin(user): return self.send_error(403)
            old = qs.get('pilot', [''])[0].strip()
            ok, new = _valid_name(qs.get('new_name', [''])[0])
            if not ok:
                self.send_html(f"<h2 style='color:red;'>Rename failed</h2><p>{hesc(new)}</p>"
                               "<a href='/admin'>&larr; Back to Admin</a>")
                return
            conn = _connect()
            try:
                if not conn.execute("SELECT 1 FROM pilots WHERE pilot_name=?", (old,)).fetchone():
                    raise ValueError(f'No such pilot "{old}".')
                if new.lower() != old.lower() and _name_taken(conn, 'pilots', 'pilot_name', new):
                    raise ValueError(f'A pilot named "{new}" already exists.')
                done = _rename_everywhere(conn, PILOT_REFS, old, new)
                conn.commit()
            except Exception as e:
                conn.rollback(); conn.close()
                self.send_html(f"<h2 style='color:red;'>Rename failed</h2><p>{hesc(str(e))}</p>"
                               "<a href='/admin'>&larr; Back to Admin</a>")
                return
            conn.close()
            SRV['log']('WEB', f'Admin {user} renamed pilot {old!r} -> {new!r} ({", ".join(done)})')
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/create_pilot':
            if not is_user_admin(user): return self.send_error(403)
            acct = qs.get('account_name', [''])[0].strip()
            ok, pname = _valid_name(qs.get('pilot_name', [''])[0])
            if not ok:
                self.send_html(f"<h2 style='color:red;'>Create failed</h2><p>{hesc(pname)}</p>"
                               "<a href='/admin'>&larr; Back to Admin</a>")
                return
            conn = _connect()
            try:
                if not conn.execute("SELECT 1 FROM accounts WHERE account_name=?", (acct,)).fetchone():
                    raise ValueError(f'No such account "{acct}".')
                if _name_taken(conn, 'pilots', 'pilot_name', pname):
                    raise ValueError(f'A pilot named "{pname}" already exists.')
                pcols = [r[1] for r in conn.execute("PRAGMA table_info(pilots)").fetchall()]
                cols, vals = ['pilot_name', 'account_name'], [pname, acct]
                if 'slot_index' in pcols:
                    row = conn.execute("SELECT MAX(slot_index) FROM pilots WHERE account_name=?",
                                       (acct,)).fetchone()
                    cols.append('slot_index'); vals.append((row[0] or 0) + 1)
                conn.execute("INSERT INTO pilots (" + ','.join(cols) + ") VALUES ("
                             + ','.join('?' * len(cols)) + ")", vals)
                conn.commit()
            except Exception as e:
                conn.rollback(); conn.close()
                self.send_html(f"<h2 style='color:red;'>Create failed</h2><p>{hesc(str(e))}</p>"
                               "<a href='/admin'>&larr; Back to Admin</a>")
                return
            conn.close()
            SRV['log']('WEB', f'Admin {user} created pilot {pname!r} on account {acct!r}')
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/reset_scores':
            # 2026-12-13: the release reset - every pilot's scores and ranks to 0, after a backup copy of the database
            if not is_user_admin(user): return self.send_error(403)
            _back = "<a href='/admin'>&larr; Back to Admin</a>"
            if qs.get('confirm_text', [''])[0].strip() != 'RESET':
                self.send_html("<h2 style='color:red;'>Nothing was reset</h2><p>The word RESET was not typed into the box.</p>" + _back)
                return
            try:
                _bk = db_backup_copy('before_score_reset')
            except Exception as e:
                SRV['log']('WEB', f'Admin {user}: score reset NOT done - the backup copy failed: {e!r}')
                self.send_html("<h2 style='color:red;'>Nothing was reset</h2><p>The backup copy of the database could not be made: "
                               f"{hesc(str(e))}</p>" + _back)
                return
            _on = len(pilots_online_now())
            conn = _connect()
            try:
                rep = scores_reset_all(conn, squadrons=('squadrons' in qs), daily=('leaderboards' in qs))
                conn.commit()
            except Exception as e:
                conn.rollback(); conn.close()
                SRV['log']('WEB', f'Admin {user}: score reset FAILED and was rolled back: {e!r} (backup: {_bk})')
                self.send_html(f"<h2 style='color:red;'>Reset failed - nothing was changed</h2><p>{hesc(str(e))}</p>"
                               f"<p>The backup made first: <code>{hesc(_bk)}</code></p>" + _back)
                return
            conn.close()
            SRV['log']('WEB', f"Admin {user} RESET ALL SCORES: {rep['pilots']} pilots ({rep['had_values']} had something), columns "
                              f"{' '.join(rep['pilot_cols'])}; squadrons: {rep['squadrons'] if rep['squadrons'] is not None else 'not asked'}; "
                              f"week/month rows deleted: {rep['daily_rows'] if rep['daily_rows'] is not None else 'not asked'}; "
                              f"columns left alone: {' '.join(rep['left_alone']) or 'none'}; {_on} pilot(s) connected; backup: {_bk}")
            self.send_html(
                "<h2 style='color:#198754;'>All scores and ranks are reset</h2>"
                f"<p><strong>{rep['pilots']}</strong> pilots are at zero ({rep['had_values']} of them had something on their sheet).</p>"
                + (f"<p>Squadron totals: <strong>{rep['squadrons']}</strong> squadrons at zero.</p>" if rep['squadrons'] is not None else "<p>Squadron totals: not reset (not ticked).</p>")
                + (f"<p>Week / month boards: <strong>{rep['daily_rows']}</strong> rows removed.</p>" if rep['daily_rows'] is not None else "<p>Week / month boards: not reset (not ticked).</p>")
                + (f"<p style='color:#b8860b;'>Columns of the pilots table this page does not know and left alone: {hesc(' '.join(rep['left_alone']))}</p>" if rep['left_alone'] else "")
                + (f"<p>{_on} pilot(s) are connected - they see their zeros at their next spawn or HQ screen.</p>" if _on else "")
                + f"<p>The database as it was before: <code>{hesc(_bk)}</code><br><small style='color:#666;'>To go back: stop the game server, "
                  "copy that file over fa_server.db, start the server.</small></p>" + _back)

        elif self.path == '/admin/delete_pilot':
            # 2026-12-13: remove one pilot (his account stays)
            if not is_user_admin(user): return self.send_error(403)
            pilot = qs.get('pilot', [''])[0].strip()
            _back = "<a href='/admin'>&larr; Back to Admin</a>"
            if pilot and pilot.lower() in pilots_online_now():
                self.send_html(f"<h2 style='color:red;'>Delete refused</h2><p>{hesc(pilot)} is connected to the game server right now. "
                               "Try again when he has left.</p>" + _back)
                return
            conn = _connect()
            try:
                rec, done = pilot_delete(conn, pilot)
                SRV['log']('WEB', f'Admin {user} is deleting pilot {pilot!r} - his row, to put him back by hand: ' + json.dumps(rec, default=str))
                conn.commit()
            except Exception as e:
                conn.rollback(); conn.close()
                self.send_html(f"<h2 style='color:red;'>Delete failed</h2><p>{hesc(str(e))}</p>" + _back)
                return
            conn.close()
            SRV['log']('WEB', f'Admin {user} deleted pilot {pilot!r} of account {rec.get("account_name")!r} ({", ".join(done)})')
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/delete_arena':
            if not is_user_admin(user): return self.send_error(403)
            table = qs.get('table', [''])[0].strip()
            rowid = qs.get('rowid', [''])[0].strip()
            if table in ('rooms', 'arenas') and rowid.isdigit():
                conn = sqlite3.connect(SRV['db_path'])
                conn.execute(f"DELETE FROM {table} WHERE rowid=?", (int(rowid),))
                conn.commit()
                conn.close()
                SRV['log']('WEB', f'Admin {user} deleted arena ID {rowid} from {table}')
            self.send_response(302)
            self.send_header('Location', '/admin')
            self.end_headers()

        elif self.path == '/admin/arena_settings':
            try:
                rid = int(qs.get('room_id', ['0'])[0])
            except (ValueError, TypeError):
                rid = 0
            # Admins may edit any arena; a regular player may edit only arenas they created.
            if not user_can_edit_arena(user, rid):
                return self.send_error(403)
            room_name = qs.get('room_name', [''])[0].strip() or 'Unnamed'
            category  = qs.get('category', [''])[0].strip() or 'Custom Arenas'
            status    = qs.get('status', ['open'])[0].strip()
            if status not in ('open', 'closed'): status = 'open'
            # collect the arena-setting fields (name prefix s_) into a {key: feet} override dict.
            # Blank fields are omitted so the GAME_DEF keeps its as-created value for them.
            settings = {}
            for key, delta, label in SRV.get('tail_fields', []):
                v = qs.get('s_' + key, [''])[0].strip()
                if v != '':
                    try:
                        settings[key] = int(round(float(v)))
                    except ValueError:
                        pass
            # EvP AA/Flak sliders (0..6). Always present (range inputs post a value), stored as
            # ints clamped to 0..6 under their own keys; read per-arena by the game server.
            for skey in ('aa_quality', 'flak_quality', 'bomber_gunner', 'ship_aa', 'tank_aa'):
                v = qs.get('s_' + skey, [''])[0].strip()
                if v != '':
                    try:
                        settings[skey] = max(0, min(6, int(round(float(v)))))
                    except ValueError:
                        pass
            # REALISM FACTORS (v968f10i): checkbox + five range inputs (they always post). Stored regardless of the
            # checkbox so that ticking it again brings the last values back; only ph_enabled=1 makes the server use them.
            settings['ph_enabled'] = 1 if qs.get('s_ph_enabled', [''])[0].strip() else 0
            _ph_any = False
            for _pk, _plo, _phi in (('ph_drag_aoa', 10, 150), ('ph_crit_aoa', 100, 150), ('ph_fusel_mom', 30, 100),
                                    ('ph_tail_mom', 10, 100), ('ph_tail_eff', -50, 50)):
                _pv = qs.get('s_' + _pk, [''])[0].strip()
                if _pv != '':
                    try:
                        settings[_pk] = max(_plo, min(_phi, int(round(float(_pv)))))
                        _ph_any = True
                    except ValueError:
                        pass
            if not _ph_any:
                settings.pop('ph_enabled', None)       # the arena's physics block was not readable: nothing to store
            else:
                try:                                   # v968f10j: the flight model these values belong to
                    settings['ph_model'] = max(0, min(2, int(qs.get('s_ph_model', [''])[0].strip())))
                except ValueError:
                    settings['ph_enabled'] = 0
            # WAR DATE (v383): opt-in checkbox + full date. The checkbox only posts when ticked, so
            # its absence means off. The date values are stored regardless so toggling back on
            # remembers them. The game server reads war_enabled/war_year/war_month/war_day per arena.
            settings['war_enabled'] = 1 if qs.get('s_war_enabled', [''])[0].strip() else 0
            # FIGHTERS ONLY (v391): checkbox only posts when ticked; absence means off.
            settings['fighters_only'] = 1 if qs.get('s_fighters_only', [''])[0].strip() else 0
            # DATE, TIME & WEATHER (v948f5): checkbox + the rw_* fields; values stored whether or not the
            # override is on, so toggling it back on remembers them. Blank fields are left out (the
            # game server keeps the template's value for those).
            settings['rw_enabled'] = 1 if qs.get('s_rw_enabled', [''])[0].strip() else 0
            for _rk, _lo, _hi, _isf in (('rw_day', 1, 31, 0), ('rw_month', 1, 12, 0), ('rw_year', 1900, 2000, 0),
                                        ('rw_hour', 0, 23, 0), ('rw_minute', 0, 59, 0), ('rw_tz', -720, 840, 0),
                                        ('rw_time_speed', 0, 100, 1), ('rw_night_speed', 0, 100, 1),
                                        ('rw_lat', -90, 90, 1), ('rw_lon', -180, 180, 1),
                                        ('rw_wind_type', 0, 2, 0), ('rw_wind_speed', 0, 60, 1), ('rw_wind_dir', 0, 359, 0),
                                        ('rw_wind_rot_time', 12, 26, 0), ('rw_wind_min', 0, 60, 1), ('rw_wind_max', 0, 60, 1),
                                        ('rw_wind_osc_time', 12, 26, 0), ('rw_clouds_type', 0, 2, 0),
                                        ('rw_clouds_density', 0, 100, 0), ('rw_clouds_min', 0, 20000, 0), ('rw_clouds_max', 0, 20000, 0)):
                _rv = qs.get('s_' + _rk, [''])[0].strip()
                if _rv == '':
                    continue
                try:
                    _rf = float(_rv)
                    settings[_rk] = round(max(_lo, min(_hi, _rf)), 3) if _isf else int(round(max(_lo, min(_hi, _rf))))
                except ValueError:
                    pass
            settings['rw_rain'] = 1 if qs.get('s_rw_rain', [''])[0].strip() else 0
            settings['clock_static'] = 1 if qs.get('s_clock_static', [''])[0].strip() else 0   # v949f5 arena world clock
            _wc = qs.get('s_weather_cycle', [''])[0].strip()                                 # v962f5 dynamic weather
            if _wc == '':
                settings.pop('weather_cycle', None)
            else:
                try:
                    settings['weather_cycle'] = max(0, min(240, int(_wc)))
                except ValueError:
                    pass
            _wm = qs.get('s_weather_max_wind', [''])[0].strip()                              # v962f5c max wind for the cycle
            if _wm == '':
                settings.pop('weather_max_wind', None)
            else:
                try:
                    settings['weather_max_wind'] = round(max(0.0, min(60.0, float(_wm))), 1)
                except ValueError:
                    pass
            # RADAR (v949f5): the server gate (radar_enabled ''/1/0, radar_visual_m, radar_friends ''/1/0) and the
            # GAME_DEF [Radar] override (rd_enabled + rd_* fields; the two checkboxes are stored as 1/0).
            for _gk in ('radar_enabled', 'radar_friends'):
                _gv = qs.get('s_' + _gk, [''])[0].strip()
                if _gv in ('0', '1'):
                    settings[_gk] = _gv
                else:
                    settings.pop(_gk, None)
            for _gk, _glo, _ghi in (('radar_visual_m', 1000, 100000), ('radar_agl_m', 0, 5000)):
                _gv = qs.get('s_' + _gk, [''])[0].strip()
                try:
                    settings[_gk] = int(max(_glo, min(_ghi, float(_gv)))) if _gv else None
                except ValueError:
                    settings[_gk] = None
                if settings.get(_gk) is None:
                    settings.pop(_gk, None)
            settings['rd_enabled'] = 1 if qs.get('s_rd_enabled', [''])[0].strip() else 0
            for _rk, _lo, _hi, _isf in (('rd_always_vis', 0, 100000, 1), ('rd_range_mult', 0.1, 10, 1),
                                        ('rd_above_terrain', 0, 5000, 1), ('rd_show_range', 0, 3, 0)):
                _rv = qs.get('s_' + _rk, [''])[0].strip()
                if _rv == '':
                    continue
                try:
                    _rf = float(_rv)
                    settings[_rk] = round(max(_lo, min(_hi, _rf)), 3) if _isf else int(round(max(_lo, min(_hi, _rf))))
                except ValueError:
                    pass
            settings['rd_works'] = 1 if qs.get('s_rd_works', [''])[0].strip() else 0
            settings['rd_apply_local'] = 1 if qs.get('s_rd_apply_local', [''])[0].strip() else 0
            # TOURNAMENT (v952f5): checkboxes stored 1/0, numbers only when given (blank = template value)
            for _tk in ('tn_enabled', 'tn_ghosting', 'tn_allow_tabbing', 'tn_last_is_winner', 'ev_enabled', 'ev_fly_button', 'ev_engines',
                        'ev_bail_death'):                                  # v968f10n
                settings[_tk] = 1 if qs.get('s_' + _tk, [''])[0].strip() else 0
            _scr = qs.get('s_ev_script', [''])[0].strip()
            if _scr:
                try:
                    _j = json.loads(_scr)
                    if not isinstance(_j, dict):
                        raise ValueError('the script must be a JSON object')
                    if SRV.get('evs_parse'):                       # v958f5e: full engine validation
                        _sc_ok, _sc_err = SRV['evs_parse'](_scr)
                        if _sc_err:
                            raise ValueError(_sc_err)
                    settings['ev_script'] = _scr
                except Exception as _ex:
                    self.send_html(f"<h2 style='color:red;'>Event script not saved</h2><p>{hesc(str(_ex))}</p>"
                                   "<p>Fix the JSON and save again (the other settings were not saved either).</p>"
                                   f"<a href='/admin/arena_settings?room_id={rid}#events'>&larr; Back to the arena</a>")
                    return
            else:
                settings.pop('ev_script', None)
            for _tk, _lo, _hi in (('tn_lives', 0, 99), ('tn_start_delay', 0, 240), ('tn_shoot_delay', 0, 240), ('ev_start_delay', 0, 240),
                                  ('ev_length', 0, 1440)):
                _tv = qs.get('s_' + _tk, [''])[0].strip()
                try:
                    settings[_tk] = int(max(_lo, min(_hi, float(_tv)))) if _tv else None
                except ValueError:
                    settings[_tk] = None
                if settings.get(_tk) is None:
                    settings.pop(_tk, None)
            # AIRCRAFT PER TEAM (v932f5): the grid posts pt_<slot>_<camp>=1 for every tick. Store only
            # the planes whose tick set differs from the server's default nation table; [] = hidden.
            # The grid is always on the page (pt_present), so a save without it keeps nothing stale.
            if qs.get('pt_present', [''])[0].strip():
                try:
                    _roster = SRV['plane_roster']() if SRV.get('plane_roster') else []
                except Exception:
                    _roster = []
                _pt = {}
                for slot, name, dcamp, is_bomber, year in _roster:
                    picked = [c for c in (0, 1, 2, 3, 4) if qs.get('pt_%d_%d' % (slot, c), [''])[0].strip()]
                    default = [dcamp] if dcamp in (0, 1, 2, 3, 4) else []
                    if picked != default:
                        _pt[name] = picked
                if _pt:
                    settings['plane_teams'] = _pt
            # EXIT = CRASH (v400f5): checkbox only posts when ticked; absence means off (the
            # default - an undamaged airborne exit is a clean bug-out, not a death).
            settings['exit_is_crash'] = 1 if qs.get('s_exit_is_crash', [''])[0].strip() else 0
            # HOT GUNS BY RANK (2026-12-14): the tick box posts only when ticked; the rank is kept either way so that
            # unticking and ticking again brings the same rank back.
            settings['rank_guns'] = 1 if qs.get('s_rank_guns', [''])[0].strip() else 0
            _rgm = qs.get('s_rank_guns_max', [''])[0].strip()
            if _rgm.isdigit() and int(_rgm) < len(RANK_GUNS_NAMES):
                settings['rank_guns_max'] = int(_rgm)
            # SHOW GROUND OBJECTS (v719f5): default ON. Checkbox absence = off; a first save with it
            # ticked stores 1. Stored explicitly so the default-on can be turned off per arena.
            settings['show_ground_objects'] = 1 if qs.get('s_show_ground_objects', [''])[0].strip() else 0
            # MAP ICONS, EACH KIND (v968f13o): stored only when it is not 'everybody'
            for _mk in ('all', 'tanks', 'troops', 'vehicles', 'trains', 'ships', 'subs', 'carriers', 'planes'):
                _mv = qs.get('s_mapicon_' + _mk, [''])[0].strip().lower()
                if _mv in ('own', 'off') and not (_mk == 'carriers' and _mv == 'off') and not (_mk in ('planes', 'trains') and _mv == 'own'):
                    settings['mapicon_' + _mk] = _mv
                else:
                    settings.pop('mapicon_' + _mk, None)
            # SCORING MODE (v404f5): only stored when forced; '' (Default) leaves no key so the
            # category keeps deciding.
            _sm = qs.get('s_scoring_mode', [''])[0].strip().lower()
            if _sm in ('ffa', 'tc', 'none', 'events'):
                settings['scoring_mode'] = _sm
            _tk = qs.get('s_team_kills', [''])[0].strip().lower()            # v968f5z
            if _tk in ('everyone', 'teams'):
                settings['team_kills'] = _tk
            _eco = qs.get('s_economy', [''])[0].strip().lower()              # v960f5c
            if _eco in ('on', 'off'):
                settings['economy'] = _eco
            else:
                settings.pop('economy', None)
            _wm = qs.get('s_tc_win_mode', [''])[0].strip().lower()          # v640f5
            if _wm in ('off', 'all', 'eliminated', 'wipeout', 'carrier', 'carrier_sunk'):       # v968f12g: the two carrier-battle rules
                settings['tc_win_mode'] = 'eliminated' if _wm == 'wipeout' else _wm   # v933f5
            _mrt = qs.get('s_maprot_list', [''])[0].strip()                  # v968f13p: map rotation after a victory
            if _mrt:
                _mck = SRV.get('maprot_check')
                if _mck:
                    _mids, _merr, _mnote = _mck(rid, _mrt)
                    if _merr:
                        self.send_html("<h2 style='color:red;'>Map list not saved</h2><ul>" + ''.join('<li>' + hesc(str(_e)) + '</li>' for _e in _merr)
                                       + "</ul><p>Correct the list and save again (the other settings were not saved either).</p>"
                                       f"<a href='/admin/arena_settings?room_id={rid}'>&larr; Back to the arena</a>")
                        return
                else:
                    _mids = [int(_w) for _w in _mrt.replace(';', ',').split(',') if _w.strip().isdigit()]
                if _mids:
                    settings['maprot_list'] = [int(_i) for _i in _mids]
            if qs.get('s_maprot_enabled', [''])[0].strip() and settings.get('maprot_list'):
                settings['maprot_enabled'] = 1
            if qs.get('s_rot_enabled', [''])[0].strip():                     # v968f10k: team rotation after a victory
                settings['rot_enabled'] = 1
            _rm = qs.get('s_rot_mode', [''])[0].strip().lower()
            if _rm in ('anticlockwise', 'random') or (_rm == 'clockwise' and settings.get('rot_enabled')):
                settings['rot_mode'] = _rm
            _smv = qs.get('s_supply_mode', [''])[0].strip().lower()        # v964f5
            if _smv in ('car', 'both'):
                settings['supply_mode'] = _smv
            else:
                settings.pop('supply_mode', None)
            settings['convoy_on_demand'] = 'on' if qs.get('s_convoy_on_demand', [''])[0].strip() else 'off'
            _fsv = qs.get('s_fleet_script', [''])[0].strip()                 # v968f5b
            if _fsv:
                try:
                    _fsd = json.loads(_fsv)
                    if isinstance(_fsd, dict) and _fsd.get('enabled', True) is False and 'groups' not in _fsd:
                        _fsd['groups'] = []                                  # v968f11x: {"enabled": false} alone = no task groups
                    if not isinstance(_fsd, dict) or not isinstance(_fsd.get('groups'), list):
                        raise ValueError('top level must be {"groups": [...]}')
                    for _g in _fsd['groups']:
                        if not isinstance(_g, dict) or not _g.get('name'):
                            raise ValueError('every group needs a "name"')
                        if not (_g.get('spawn') or _g.get('patrol')):
                            raise ValueError('group %r needs "spawn" or "patrol"' % _g.get('name'))
                    _fck = SRV.get('fleet_check')                            # v968f13n: map squares / marks on THIS arena's map
                    if _fck:
                        _ferr, _fnote = _fck(rid, _fsd)
                        if _ferr:
                            raise ValueError('; '.join(_ferr))
                    settings['fleet_script'] = json.dumps(_fsd)
                except Exception as _fe:
                    self.send_html(f"<h2 style='color:red;'>Fleet script not saved</h2><p>{hesc(str(_fe))}</p>"
                                   "<p>Fix the JSON and save again (the other settings were not saved either).</p>"
                                   f"<a href='/admin/arena_settings?room_id={rid}'>&larr; Back to the arena</a>")
                    return
            else:
                settings.pop('fleet_script', None)
            _esc = qs.get('s_convoy_escort', [''])[0].strip().lower()        # v967f5c
            if _esc in ('aa', 'flak', 'none'):
                settings['convoy_escort'] = _esc
            else:
                settings.pop('convoy_escort', None)
            _cplv = qs.get('s_carrier_planes', [''])[0].strip().lower()      # v968f11c
            if _cplv in ('navy', 'any'):
                settings['carrier_planes'] = _cplv
            else:
                settings.pop('carrier_planes', None)
            _slv = qs.get('s_sea_lift', [''])[0].strip().lower()             # v968f10w sea transport
            if _slv in ('friendly', 'beach', 'off', 'port'):                   # v968f11p: 'auto' is the default and is not stored
                settings['sea_lift'] = _slv
            else:
                settings.pop('sea_lift', None)
            if qs.get('s_sea_supply', [''])[0].strip().lower() == 'off':
                settings['sea_supply'] = 'off'
            else:
                settings.pop('sea_supply', None)
            for _ck, _lo, _hi in (('craters_vanish_min', 1, 120), ('craters_vanish_max', 1, 1000), ('trains_per_camp', 0, 12),
                                  ('convoy_minutes', 2, 120), ('sea_escorts', 0, 6), ('sea_supply_minutes', 0, 240), ('sea_port_range_km', 1, 250),
                                  ('carrier_takeoff_requests', 1, 20), ('carrier_takeoff_interval', 0, 600)):   # v968f11d   # v686f5, v959f5, v964f5
                _cv = qs.get('s_' + _ck, [''])[0].strip()
                if _cv == '':
                    settings.pop(_ck, None)
                else:
                    try:
                        _cvi = int(_cv)
                        if _lo <= _cvi <= _hi:
                            settings[_ck] = _cvi
                    except ValueError:
                        pass
            for _wk, _lo, _hi in (('war_year', 1935, 1955), ('war_month', 1, 12), ('war_day', 1, 31)):
                _wv = qs.get('s_' + _wk, [''])[0].strip()
                if _wv != '':
                    try:
                        settings[_wk] = max(_lo, min(_hi, int(round(float(_wv)))))
                    except ValueError:
                        pass
            if rid:
                conn = sqlite3.connect(SRV['db_path'])
                rcols = [r[1] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()]
                # ARENA PASSWORD (client-side gate): fold the toggle + field into settings_json's
                # 'password' key and keep the denormalised password_protected column in sync. The
                # editor pre-fills the field with the current password, so an unchanged save round-
                # trips it. Semantics: box off -> '' (removed); box on + field -> that password;
                # box on + blank field -> fall back to the existing override / the arena's created-
                # with password; none available -> treated as off.
                pw_req   = bool(qs.get('s_password_protected', [''])[0].strip())
                pw_typed = qs.get('s_password', [''])[0].strip()
                prev_over = {}; blob_pw = ''
                try:
                    _pr = conn.execute("SELECT game_def_raw, COALESCE(settings_json,'{}') "
                                       "FROM rooms WHERE room_id=?", (rid,)).fetchone()
                    if _pr:
                        _blob, _sj = _pr
                        try:
                            _po = json.loads(_sj) if _sj else {}
                            if isinstance(_po, dict): prev_over = _po
                        except Exception:
                            prev_over = {}
                        try:
                            if SRV.get('password_read') and _blob:
                                blob_pw = SRV['password_read'](bytes(_blob)) or ''
                        except Exception:
                            blob_pw = ''
                except Exception:
                    pass
                if not pw_req:
                    desired_pw = ''
                elif pw_typed != '':
                    desired_pw = pw_typed
                else:
                    desired_pw = str(prev_over.get('password') or '') if 'password' in prev_over else blob_pw
                # store the key only when it changes something: a real password, OR an explicit
                # clear of an arena that IS currently protected (created-with or prior override).
                if desired_pw:
                    settings['password'] = desired_pw
                elif blob_pw or ('password' in prev_over):
                    settings['password'] = ''
                pw_col = 1 if desired_pw else 0
                # BUILDINGS DIAL (v968f12e): 0..99 stored; 100 = the map's own table = no key. A page without the slider
                # (older game server, terrain without a table) keeps what was stored.
                _bt = qs.get('s_bld_tough', [''])[0].strip()
                if _bt == '':
                    if 'bld_tough' in prev_over:
                        settings['bld_tough'] = prev_over['bld_tough']
                else:
                    try:
                        _bti = max(0, min(100, int(round(float(_bt)))))
                        if _bti >= 100:
                            settings.pop('bld_tough', None)
                        else:
                            settings['bld_tough'] = _bti
                    except ValueError:
                        if 'bld_tough' in prev_over:
                            settings['bld_tough'] = prev_over['bld_tough']
                has_pw_col = 'password_protected' in rcols
                if 'settings_json' in rcols and has_pw_col:
                    conn.execute("UPDATE rooms SET room_name=?, category=?, status=?, settings_json=?, "
                                 "password_protected=? WHERE room_id=?",
                                 (room_name, category, status, json.dumps(settings), pw_col, rid))
                elif 'settings_json' in rcols:
                    conn.execute("UPDATE rooms SET room_name=?, category=?, status=?, settings_json=? WHERE room_id=?",
                                 (room_name, category, status, json.dumps(settings), rid))
                else:
                    conn.execute("UPDATE rooms SET room_name=?, category=?, status=? WHERE room_id=?",
                                 (room_name, category, status, rid))
                conn.commit(); conn.close()
                _log_settings = dict(settings)
                if 'password' in _log_settings:      # don't write the arena password to the log
                    _log_settings['password'] = '***' if _log_settings['password'] else ''
                SRV['log']('WEB', f"Admin {user} edited arena {rid}: name={room_name!r} title={category!r} "
                                  f"status={status} password_protected={pw_col} settings={_log_settings}")
                try:
                    if SRV.get('exec_console'):
                        SRV['exec_console'](f'arena_changed {rid}', 'web:settings')   # v953f5e: tell pilots inside to re-enter
                except Exception:
                    pass
            self.send_response(302)
            self.send_header('Location', '/admin' if is_user_admin(user) else '/my_arenas')
            self.end_headers()

    def log_message(self, format, *args):
        pass

    def handle_one_request(self):
        # Suppress the harmless ConnectionResetError (WinError 10054) that occurs when
        # the FA launcher's embedded browser opens a download connection and then hands
        # off to its own WinINet fetch, abandoning the browser's half-opened socket.
        # Nothing actually failed - the real ticket fetch succeeds on its own connection.
        try:
            super().handle_one_request()
        except (ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True

# A per-request-threaded HTTP server. Each request runs in its own daemon thread, so one slow
# or stalled request (a half-open launcher socket, a SQLite lock, a client that opened the
# auto-refreshing console and walked away) can no longer wedge the single accept loop and freeze
# the whole web UI - which is what made it "stop responding after a few hours" under the plain
# serial HTTPServer.
# 2026-12-05: what socketserver does with an exception that escapes a request handler. The
# default prints a traceback to stderr - console only, never in the log file, and most of the
# time it is just a client that went away. A dropped connection is not news; anything else is,
# and belongs in the log.
_NET_NOISE = (ConnectionError, TimeoutError, ssl.SSLError)   # reset / aborted / broken pipe / timed out / TLS teardown

class _QuietErrorsMixin:
    def handle_error(self, request, client_address):
        exc_type, exc, tb = sys.exc_info()
        if isinstance(exc, _NET_NOISE):
            return
        try:
            where = ' <- '.join(f'{os.path.basename(f.filename)}:{f.lineno} {f.name}'
                                for f in reversed(traceback.extract_tb(tb)[-4:]))
            SRV['log']('WEB', f'ERROR: request from {client_address[0]}:{client_address[1]} failed: '
                              f'{exc!r} at {where}')
        except Exception:
            super().handle_error(request, client_address)     # no logger yet: keep the old print

class _ThreadedWebServer(_QuietErrorsMixin, ThreadingHTTPServer):
    daemon_threads = True          # worker threads don't block process/thread shutdown
    allow_reuse_address = True     # let a restart re-bind port 80 immediately (no TIME_WAIT wait)

# 2026-08-23 HOTFIX: the first HTTPS build wrapped the LISTENING socket, which runs the TLS
# handshake inside accept() - i.e. on the single serve_forever loop. Any internet scanner that
# opened TCP to public port 443 and then sent nothing parked the accept loop in a blocking
# handshake with no timeout. Health pings then failed, the watchdog called shutdown(), and
# shutdown() waits for serve_forever() to exit - which it never could - so the watchdog itself
# wedged and the web UI stayed dead until a process restart (field-observed on the GCP VM,
# 2026-08-23 11:27 log). Fix: accept plain TCP on the main loop and perform the handshake in
# the per-connection worker thread, bounded by a 15s timeout. A stalled scanner now costs one
# daemon thread for 15s instead of the whole server.
_TLS_CTX = None

def _tls_context():
    global _TLS_CTX
    if _TLS_CTX is None:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(certfile=WEB_CERT_FILE, keyfile=WEB_KEY_FILE)
        _TLS_CTX = ctx
    return _TLS_CTX

class _TLSThreadedWebServer(_ThreadedWebServer):
    """HTTPS server whose TLS handshake happens in the worker thread (see hotfix note above).
    finish_request() is called by ThreadingMixIn.process_request_thread, already off the accept
    loop, so blocking or garbage handshakes cannot freeze serve_forever()."""
    def finish_request(self, request, client_address):
        request.settimeout(15)      # hard cap on the handshake: silent scanners get dropped
        try:
            tls = _tls_context().wrap_socket(request, server_side=True)
        except (ssl.SSLError, OSError):
            # Plain-HTTP probes, TLS scanners, resets mid-handshake: close quietly, no traceback
            # spam in the journal.
            try:
                request.close()
            except OSError:
                pass
            return
        tls.settimeout(60)          # per-IO cap for real requests; idle keep-alives get reaped
        self.RequestHandlerClass(tls, client_address, self)

# The live server + the thread running it, so the watchdog can restart just this part.
_WEB = {'httpd': None, 'thread': None}

def _serve_forever_guarded():
    """Run the current httpd.serve_forever(); if it ever throws, log it instead of silently
    killing the web thread (the old code had no guard, so any unexpected error left the UI dead
    with no trace)."""
    httpd = _WEB.get('httpd')
    if httpd is None:
        return
    try:
        httpd.serve_forever(poll_interval=0.5)
    except Exception as e:
        try:
            SRV['log']('WEB', f'serve_forever exited with error: {e!r}')
        except Exception:
            pass

def _build_httpd():
    server_address = ('', WEB_PORT)
    # 2026-08-23 HOTFIX: TLS handshakes must not run on the accept loop - see the note above
    # _TLSThreadedWebServer. The listening socket itself stays plain TCP in both modes.
    server_cls = _TLSThreadedWebServer if WEB_TLS else _ThreadedWebServer
    httpd = server_cls(server_address, WebInterfaceHandler)
    # Cap how long a single request may tie up its worker. request_queue_size raises the accept
    # backlog so bursts don't get refused while workers spin up.
    httpd.timeout = 30
    httpd.request_queue_size = 64
    return httpd

class _RedirectHandler(BaseHTTPRequestHandler):
    # 2026-12-05: was nested in _start_http_redirector with no timeout - a connection that
    # never sent a request held its thread until the peer went away (and then raised).
    timeout = 30                    # idle / silent connections are dropped after 30 s
    def _redir(self):
        # Redirect to whatever host the client asked for (minus any :port), so both
        # fa-re-srv.ddns.net and localhost tests land on the right https URL.
        host = (self.headers.get('Host') or 'fa-re-srv.ddns.net').split(':')[0]
        self.send_response(301)
        self.send_header('Location', f'https://{host}{self.path}')
        self.send_header('Content-Length', '0')
        self.send_header('Connection', 'close')
        self.end_headers()
    do_GET  = _redir
    do_HEAD = _redir
    do_POST = _redir
    def log_message(self, fmt, *args):
        pass                    # silent - redirect hits are not worth log lines

class _RedirectServer(_QuietErrorsMixin, ThreadingHTTPServer):
    daemon_threads = True

def _start_http_redirector(port=80):
    """2026-08-23: When serving HTTPS on 443, keep a tiny listener on port 80 that 301s
    every request to its https:// equivalent, so old http:// bookmarks and bare-hostname
    entries keep working. Runs as a daemon thread with no watchdog - if it ever dies the
    main site is unaffected. If port 80 is already taken the failure is logged and the
    redirector is simply skipped. Returns the server (None when it could not bind)."""
    try:
        redirector = _RedirectServer(('', port), _RedirectHandler)
    except OSError as e:
        SRV['log']('WEB', f'http->https redirector could not bind port {port} ({e!r}) - skipped')
        return None
    threading.Thread(target=redirector.serve_forever, name='web-http-redirect',
                     daemon=True).start()
    SRV['log']('WEB', f'http->https redirector listening on port {port}')
    return redirector

def _start_httpd_thread():
    """(Re)build the httpd and start its serving thread. Any previous instance must already be
    shut down by the caller. Returns the new thread."""
    _WEB['httpd'] = _build_httpd()
    t = threading.Thread(target=_serve_forever_guarded, name='web-serve', daemon=True)
    t.start()
    _WEB['thread'] = t
    return t

def _restart_httpd(reason=''):
    """Tear down the current web server and stand a fresh one up on the same port. Called by the
    watchdog when the UI stops answering. shutdown() unblocks serve_forever(); server_close()
    frees the listening socket so the rebuild can re-bind."""
    old = _WEB.get('httpd')
    SRV['log']('WEB', f'restarting web server{(" - " + reason) if reason else ""}')
    if old is not None:
        try:
            old.shutdown()          # signals serve_forever() to return (must not be called from
                                    # the serving thread itself - the watchdog is a separate thread)
        except Exception as e:
            SRV['log']('WEB', f'shutdown() during restart raised: {e!r}')
        try:
            old.server_close()      # release the port
        except Exception as e:
            SRV['log']('WEB', f'server_close() during restart raised: {e!r}')
    # Give the old thread a moment to unwind, then rebuild.
    old_thread = _WEB.get('thread')
    if old_thread is not None:
        old_thread.join(timeout=5)
    for attempt in range(1, 6):
        try:
            _start_httpd_thread()
            SRV['log']('WEB', f'web server restarted on {"https" if WEB_TLS else "http"}://localhost:{WEB_PORT}')
            return True
        except OSError as e:
            SRV['log']('WEB', f'rebind attempt {attempt}/5 failed ({e!r}); retrying in 2s')
            time.sleep(2)
    SRV['log']('WEB', 'ERROR: web server could not be restarted after 5 attempts')
    return False

def _health_ping(timeout=10.0):
    """GET http://localhost:<port>/login and return the elapsed seconds, or None if it failed /
    timed out. /login is used because it needs no DB row and no auth, so a slow reply means the
    server itself is wedged, not a slow query. This is the wget-with-10s-timeout check."""
    scheme = 'https' if WEB_TLS else 'http'
    url = f'{scheme}://127.0.0.1:{WEB_PORT}/login'
    start = time.monotonic()
    try:
        # The cert names fa-re-srv.ddns.net, not 127.0.0.1, so a verifying client would fail
        # on hostname mismatch and the watchdog would restart a perfectly healthy server
        # forever. Verification is pointless for a loopback liveness ping anyway.
        insecure = ssl._create_unverified_context() if WEB_TLS else None
        with urllib.request.urlopen(url, timeout=timeout, context=insecure) as r:
            r.read(256)             # drain a little so the handler completes
        return time.monotonic() - start
    except Exception:
        return None

def _wlog(msg, level=None):
    """Log helper that tolerates an injected log_fn which may or may not accept level=."""
    try:
        if level is None:
            SRV['log']('WEB', msg)
        else:
            SRV['log']('WEB', msg, level=level)
    except TypeError:
        SRV['log']('WEB', msg)
    except Exception:
        pass

# v322: the watchdog is SILENT while healthy. It used to log a startup ping, a DEBUG line per
# check, an INFO pulse every 10 checks and a "recovered" line - useful while proving the thing
# worked, pure noise now that it has. It now logs ONLY when a failure actually causes a restart.
#
# Nothing diagnostic is lost: the reason for each bad check is BUFFERED and emitted as part of
# the restart line, so a restart still says exactly what went wrong and when, e.g.
#   restarting web server - 2 failed checks: [10:14:03 no response within 10s,
#                                             10:14:33 slow 12.4s > 10s]
# Set WEB_HEALTH_VERBOSE = True to get the old per-check chatter back for debugging.
WEB_HEALTH_VERBOSE = False
# If the health ping can never succeed for an ENVIRONMENTAL reason (a proxy env var, 127.0.0.1
# blocked, port taken by something else) the watchdog would otherwise bounce a perfectly healthy
# web server every 60s forever - and now that healthy checks are silent, the only clue would be
# the restart lines. After this many restarts with no successful check in between, the watchdog
# says so plainly and backs off to WEB_HEALTH_BACKOFF seconds; any successful check resets it.
WEB_HEALTH_MAX_INEFFECTIVE = 3
WEB_HEALTH_BACKOFF = 300.0

def _web_watchdog(interval=30.0, timeout=10.0):
    """Every `interval` seconds, ping the web server; after two consecutive bad checks, restart
    just the web-server portion. Two are required so a single transient blip doesn't bounce a
    working server.

    Logging: silent while healthy (see WEB_HEALTH_VERBOSE). The only lines this produces in
    normal operation are the ones describing a restart and the failures that caused it."""
    consecutive_bad = 0
    reasons = []                 # why each bad check in the current streak failed
    ineffective = 0              # restarts with no successful check since
    delay = interval
    while True:
        time.sleep(delay)
        elapsed = _health_ping(timeout=timeout)
        if elapsed is not None and elapsed <= timeout:
            if WEB_HEALTH_VERBOSE:
                _wlog(f'health check OK ({elapsed:.2f}s)', level='DEBUG')
            # A success clears the streak AND proves the ping works, so the back-off resets.
            if ineffective or delay != interval:
                if ineffective >= WEB_HEALTH_MAX_INEFFECTIVE:
                    _wlog('health check OK again - resuming normal 30s checks')
                ineffective = 0
                delay = interval
            consecutive_bad = 0
            reasons = []
            continue
        # --- bad check -------------------------------------------------------------------
        consecutive_bad += 1
        why = ('no response within %.0fs' % timeout) if elapsed is None \
              else ('slow %.1fs > %.0fs' % (elapsed, timeout))
        reasons.append(time.strftime('%H:%M:%S') + ' ' + why)
        if WEB_HEALTH_VERBOSE:
            _wlog(f'health check {why} [{consecutive_bad}/2]')
        if consecutive_bad < 2:
            continue
        # --- two in a row: restart, and report the whole streak ---------------------------
        _restart_httpd(reason=f'{consecutive_bad} failed checks: [' + '; '.join(reasons) + ']')
        consecutive_bad = 0
        reasons = []
        ineffective += 1
        if ineffective >= WEB_HEALTH_MAX_INEFFECTIVE:
            delay = WEB_HEALTH_BACKOFF
            if ineffective == WEB_HEALTH_MAX_INEFFECTIVE:   # say it ONCE, not on every retry
                _wlog(f'ERROR: {ineffective} restarts with no healthy check in between - the '
                      f'health ping itself may be failing (proxy env var, 127.0.0.1:{WEB_PORT} '
                      f'blocked, or the port taken by another process) rather than the web '
                      f'server being down. Backing off to {WEB_HEALTH_BACKOFF:.0f}s between '
                      f'checks until one succeeds.')

def start_web_server(db_path, get_ticket_fn, gen_ticket_fn, log_fn, settings_read_fn=None,
                     tail_fields=None, get_logs_fn=None, exec_console_fn=None, log_dir=None,
                     date_read_fn=None, scoring_ref_fn=None, player_counts_fn=None,
                     password_read_fn=None, arena_reset_fn=None, craters_defaults_fn=None,
                     server_py=None, version=None, push_lobby_news_fn=None, plane_roster_fn=None,
                     reality_read_fn=None, radar_read_fn=None, tournament_read_fn=None,
                     evs_parse_fn=None, online_players_fn=None, physics_read_fn=None, rotation_read_fn=None,
                     buildings_read_fn=None, fleet_check_fn=None, maprot_read_fn=None, maprot_check_fn=None):
    SRV['maprot_read'] = maprot_read_fn              # v968f13p: (room id) -> where the arena is / what it can rotate to
    SRV['maprot_check'] = maprot_check_fn            # v968f13p: (room id, list text) -> (terrain numbers, errors, notes)
    SRV['fleet_check'] = fleet_check_fn              # v968f13n: (room id, script dict) -> (errors, notes)
    SRV['buildings_read'] = buildings_read_fn        # v968f12e: buildings dial
    SRV['physics_read'] = physics_read_fn            # v968f10i: realism-factor sliders
    SRV['rotation_read'] = rotation_read_fn          # v968f10k: team rotation status
    SRV['online_players'] = online_players_fn        # v968f7a: web_online_players() -> dict (/whosonline)
    SRV['reality_read'] = reality_read_fn   # v948f5: date/time/weather editor defaults
    SRV['radar_read'] = radar_read_fn       # v949f5: radar editor defaults
    SRV['tournament_read'] = tournament_read_fn   # v952f5: tournament editor defaults
    SRV['evs_parse'] = evs_parse_fn               # v958f5e: validate scripts saved to the library
    SRV['plane_roster'] = plane_roster_fn   # v932f5: () -> [(slot, name, default_camp, is_bomber, year)]
    SRV['server_py'] = server_py        # v731f5: where lobby_news.txt / lobby_welcome.txt live
    SRV['version'] = version            # v798f5: shown on the live console
    SRV['push_lobby_news'] = push_lobby_news_fn   # v870f5: (reason) -> n clients pushed
    SRV['db_path'] = db_path
    SRV['get_existing_ticket'] = get_ticket_fn
    SRV['generate_ticket'] = gen_ticket_fn
    SRV['log'] = log_fn
    SRV['settings_read'] = settings_read_fn          # arena_settings_read(blob) -> {key: feet}
    SRV['tail_fields'] = tail_fields or []           # [(key, delta, label), ...]
    SRV['get_logs'] = get_logs_fn                    # get_recent_logs(n, min_level) -> [str]
    SRV['exec_console'] = exec_console_fn            # v317: queue_console_command(line, src)
    SRV['log_dir'] = log_dir                         # v321: for the admin Logs tab
    SRV['date_read'] = date_read_fn                  # v383: extract_date_from_gamedef(blob)->(d,m,y)
    SRV['scoring_ref'] = scoring_ref_fn              # v404f5: web_scoring_reference() -> dict
    SRV['player_counts'] = player_counts_fn          # v418f5: web_player_counts() -> dict
    SRV['password_read'] = password_read_fn          # arena_password_read(blob) -> plaintext pw / ''
    SRV['arena_reset'] = arena_reset_fn              # v640f5: arena_reset(room_id, winner_camp, by)
    SRV['craters_defaults'] = craters_defaults_fn    # v686f5: () -> (minutes, max craters) server defaults

    migrate_web_db()
    _start_httpd_thread()
    SRV['log']('WEB', f'Web interface running on {"https" if WEB_TLS else "http"}://localhost:{WEB_PORT} (threaded)')
    if WEB_TLS:
        _start_http_redirector()
    # Health watchdog: pings the server and restarts the web portion if it stops answering.
    threading.Thread(target=_web_watchdog, name='web-watchdog', daemon=True).start()
    SRV['log']('WEB', 'Web health watchdog started (30s interval, 10s timeout) - '
                      'silent unless a restart is needed')
    # This call previously ran serve_forever() inline and blocked here forever. serving now happens
    # on its own thread (so the watchdog, which shares this thread, can restart it). Block here to
    # preserve the original contract that start_web_server does not return while the server lives.
    while True:
        time.sleep(3600)

if __name__ == '__main__':
    if '--write-pages' in sys.argv:
        print('web_pages:', ', '.join(web_pages_write('--overwrite' in sys.argv)) or 'nothing to write (all there)')
