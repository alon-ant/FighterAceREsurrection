#!/usr/bin/env python3
"""Fighter Ace server - the game logins of the OLD run logs, read into the table account_ips (2026-12-14, with v968f13d).

Since v968f6l (2026-10-29) the game server writes one line per game login into its run log:
    [22:17:26.584][SYN             ] Ready: account="NAME" 2 pilot(s) from 203.0.113.7:50000 [sid=1, active_sessions=0]
From v968f13d on it also keeps (account, address, first seen, last seen, count) in the database, table account_ips, for the
staff page /admin/ips. This tool fills that table with the history that is still in logs/run_*.log, so the page is of use
on its first day. Logs from before v968f6l carry no address and give nothing.

    python fa_ip_backfill.py                 read logs/ beside this file into fa_server.db beside this file
    python fa_ip_backfill.py --dry           read and report only, write nothing
    python fa_ip_backfill.py --db X --logs Y other places

It is its own process: nothing of it runs inside the game server (the admin page starts it the same way). Safe while the
server runs, and safe to run again: the count from the logs is stored in its own column (log_n) and a second run sets the
same numbers. Logins the server itself has written (from account_ips_meta.live_since on) are left to the server - only
log lines from before that moment are counted, so no login is counted twice.
The time of a line: the run's banner gives the start in UTC, the lines give the time of day; days are counted on.
"""
import calendar, glob, json, os, re, sqlite3, sys, time

DDL = ("CREATE TABLE IF NOT EXISTS account_ips (account TEXT NOT NULL, ip TEXT NOT NULL, first_seen REAL NOT NULL, "
       "last_seen REAL NOT NULL, game_n INTEGER DEFAULT 0, web_n INTEGER DEFAULT 0, reg_at REAL, log_n INTEGER DEFAULT 0, "
       "PRIMARY KEY (account, ip))",
       "CREATE INDEX IF NOT EXISTS idx_account_ips_ip ON account_ips(ip)",
       "CREATE TABLE IF NOT EXISTS account_ips_meta (k TEXT PRIMARY KEY, v TEXT)")
RE_BANNER = re.compile(rb'^\[(\d\d):(\d\d):(\d\d)\.\d+\]\[VERSION\s*\] >>>.*started (\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d) UTC')
RE_READY = re.compile(rb'^\[(\d\d):(\d\d):(\d\d)\.\d+\]\[SYN\s*\] Ready: account="(.*)" \d+ pilot\(s\) from (\S+):\d+ \[sid=')
RE_FNAME = re.compile(r'run_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)')
MARK = b'Ready: account="'


def scan_file(path, out, stats):
    """Add the logins of one run log to out[(account, ip)] = [first, last, n]."""
    base = None; base_tod = 0; day = 0; last_h = -1
    m = RE_FNAME.search(os.path.basename(path))
    if m:                                               # until a banner says it exactly: the file name, in this machine's time
        y, mo, d, h, mi, s = (int(x) for x in m.groups())
        try:
            base = time.mktime((y, mo, d, h, mi, s, 0, 0, -1)); base_tod = h * 3600 + mi * 60 + s
        except Exception:
            base = None
    with open(path, 'rb') as f:
        for line in f:
            if line[:1] != b'[' or line[3:4] != b':':
                continue
            hb = line[1:3]
            if not hb.isdigit():
                continue
            h = int(hb)
            if b'][VERSION' in line[:24]:
                b = RE_BANNER.match(line)
                if b:
                    g = [int(x) for x in b.groups()]
                    base = calendar.timegm((g[3], g[4], g[5], g[6], g[7], g[8], 0, 0, 0))
                    base_tod = g[0] * 3600 + g[1] * 60 + g[2]; day = 0; last_h = h
                    continue
            if last_h >= 0 and last_h - h >= 2:         # the clock went back by hours: midnight passed
                day += 1; last_h = h
            elif h > last_h:
                last_h = h
            if MARK not in line:
                continue
            r = RE_READY.match(line)
            if not r:
                if b' pilot(s) [sid=' in line:
                    stats['no_addr'] += 1               # a login line from before v968f6l
                continue
            if base is None:
                stats['no_time'] += 1
                continue
            tod = int(r.group(1)) * 3600 + int(r.group(2)) * 60 + int(r.group(3))
            ts = base + (tod - base_tod) + day * 86400
            acct = r.group(4).decode('ascii', 'replace')
            ip = r.group(5).decode('ascii', 'replace')
            if ip.lower().startswith('::ffff:'):
                ip = ip[7:]
            stats['lines'] += 1
            e = out.get((acct, ip))
            if e is None:
                out[(acct, ip)] = [ts, ts, 1, [ts]]
            else:
                e[0] = min(e[0], ts); e[1] = max(e[1], ts); e[2] += 1; e[3].append(ts)


def run(db, logs, dry=False, say=print):
    t0 = time.time()
    rep = {'at': t0, 'db': os.path.basename(db), 'files': 0, 'lines': 0, 'no_addr': 0, 'no_time': 0, 'pairs': 0, 'accounts': 0,
           'ips': 0, 'from': None, 'to': None, 'cutoff': None, 'kept': 0, 'written': 0, 'dry': bool(dry), 'error': ''}
    files = sorted(glob.glob(os.path.join(logs, 'run_*.log')))
    conn = None
    try:
        if not os.path.isfile(db):
            raise RuntimeError('no database at ' + db)
        conn = sqlite3.connect(db, timeout=30)
        if not dry:
            for d in DDL:
                conn.execute(d)
            conn.execute("INSERT OR REPLACE INTO account_ips_meta (k, v) VALUES ('backfill_running', ?)", (repr(t0),))
            conn.commit()
        try:
            row = conn.execute("SELECT v FROM account_ips_meta WHERE k='live_since'").fetchone()
            cutoff = float(row[0]) if row else None
        except Exception:
            cutoff = None
        rep['cutoff'] = cutoff
        out = {}
        for p in files:
            try:
                scan_file(p, out, rep); rep['files'] += 1
            except Exception as e:
                say(f'  {os.path.basename(p)}: skipped ({e})')
        rows = []
        for (acct, ip), (first, last, n, tss) in out.items():
            if cutoff is not None:                      # the server itself has these from live_since on
                tss = [t for t in tss if t < cutoff]
                if not tss:
                    continue
                first, last, n = min(tss), max(tss), len(tss)
            rows.append((acct, ip, first, last, n))
        rep['pairs'] = len(rows); rep['kept'] = sum(r[4] for r in rows)
        rep['accounts'] = len({r[0] for r in rows}); rep['ips'] = len({r[1] for r in rows})
        if rows:
            rep['from'] = min(r[2] for r in rows); rep['to'] = max(r[3] for r in rows)
        if not dry and rows:
            conn.executemany(
                "INSERT INTO account_ips (account, ip, first_seen, last_seen, log_n) VALUES (?,?,?,?,?) "
                "ON CONFLICT(account, ip) DO UPDATE SET log_n = MAX(COALESCE(log_n, 0), excluded.log_n), "
                "first_seen = MIN(first_seen, excluded.first_seen), last_seen = MAX(last_seen, excluded.last_seen)", rows)
            rep['written'] = len(rows)
    except Exception as e:
        rep['error'] = f'{type(e).__name__}: {e}'
    rep['secs'] = round(time.time() - t0, 1)
    if conn is not None:
        try:
            if not dry:
                conn.execute("INSERT OR REPLACE INTO account_ips_meta (k, v) VALUES ('backfill_report', ?)", (json.dumps(rep),))
                conn.execute("DELETE FROM account_ips_meta WHERE k='backfill_running'")
                conn.commit()
        except Exception as e:
            rep['error'] = (rep['error'] + ' / ' if rep['error'] else '') + f'report not stored: {e}'
        conn.close()
    def day(t):
        return time.strftime('%Y-%m-%d %H:%M', time.gmtime(t)) + ' UTC' if t else '-'
    say(f"{rep['files']} run log(s) read in {rep['secs']} s: {rep['lines']} login line(s) with an address"
        + (f", {rep['no_addr']} older one(s) without" if rep['no_addr'] else ''))
    if rep['cutoff']:
        say(f"the server keeps its own count since {day(rep['cutoff'])} - only lines from before that are taken")
    say(f"{rep['kept']} login(s) of {rep['accounts']} account(s) from {rep['ips']} address(es), {day(rep['from'])} .. {day(rep['to'])}")
    say('nothing written (--dry)' if dry else f"{rep['written']} (account, address) row(s) written to {rep['db']}")
    if rep['error']:
        say('ERROR: ' + rep['error'])
    return rep


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    db = os.path.join(here, 'fa_server.db'); logs = os.path.join(here, 'logs'); dry = False
    a = list(argv)
    while a:
        x = a.pop(0)
        if x == '--dry':
            dry = True
        elif x == '--db' and a:
            db = a.pop(0)
        elif x == '--logs' and a:
            logs = a.pop(0)
        else:
            print(__doc__); return 2
    try:
        os.nice(10)                                     # stay out of the game server's way (not on Windows)
    except Exception:
        pass
    rep = run(db, logs, dry=dry)
    return 1 if rep['error'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
