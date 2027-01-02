#!/usr/bin/env python3
"""Which games start before the usual picks email? (Jan 2 2027, Keith: we missed a noon bowl game)

  python3 routine/early.py [--sent id,id] [--out /tmp/kc/early.json] [--within MIN] [--before HH:MM] [--now ISO] [--repo DIR]

Prints one line: EARLY <n> games, first <time> ...   or   NONE <why>, then one line per game.
  early games = NFL, college football, NBA and NHL games still to start, before the time the usual email helps:
                its due time + 15 minutes (weekday 6:30 PM, Saturday 4:15 PM, Sunday 12:15 PM; with a live time KingCap posted
                for today in data/kclive.json, that time + 75 minutes, but never later than 6:30 PM weekdays / 4:15 PM weekends,
                when our own picks go out without him)
  --before    = only act when the first of them starts before this time (the 9:45 AM weekend run)
  --within N  = instead: every game starting in the next N minutes (the safety net while waiting for his stream)
  --sent      = game ids already covered by an Early games email today (its EARLYGAMES: line); they are left out
  --out       = writes the picks.json for render_picks.py (our picks for these games only)
Schedule from ESPN; a sport it can't read comes from sheet/data/<sport>_upcoming.csv. Times not set yet (midnight) are ignored.
Used by PROCEDURE.md (sections B, C, E), botgate.py and, on Keith's PC, cap_plan.py. Standard library only.
"""
import argparse
import csv
import datetime
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

ET = ZoneInfo('America/New_York')
LEAGUES = {'nfl': 'football/nfl', 'ncaaf': 'football/college-football', 'nba': 'basketball/nba', 'nhl': 'hockey/nhl'}
DUE = {5: (16, 15), 6: (12, 15)}      # Saturday, Sunday; weekdays below
DUE_WEEKDAY = (18, 30)
LATEST = {5: (16, 15), 6: (16, 15)}   # our own picks go out without him by then (weekdays 6:30 PM)
AFTER_LIVE = 75                       # his show plus the time to write it up
GRACE = 15


def hm(t):
    return t.strftime('%I:%M %p').lstrip('0') + ' ET'


def _espn(sp, day):
    url = 'https://site.api.espn.com/apis/site/v2/sports/%s/scoreboard?dates=%s%s' % (
        LEAGUES[sp], day.strftime('%Y%m%d'), '&groups=80' if sp == 'ncaaf' else '')
    d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=20).read())
    out = []
    for e in d.get('events') or []:
        c = (e.get('competitions') or [{}])[0]
        if c.get('timeValid') is False or 'postponed' in str(((e.get('status') or {}).get('type') or {}).get('name', '')).lower():
            continue
        side = {x.get('homeAway'): (x.get('team') or {}) for x in c.get('competitors') or []}
        nm = lambda s: side.get(s, {}).get('displayName') or side.get(s, {}).get('abbreviation') or ''
        out.append((str(e['id']), e['date'], nm('away'), nm('home')))
    return out


def _csv(sp, repo):
    with open(os.path.join(repo, 'sheet', 'data', sp + '_upcoming.csv'), encoding='utf-8') as f:
        return [(r['game_id'], r['date'], r['away'], r['home']) for r in csv.DictReader(f)]


def games(day, repo='.'):
    """every game of the day with a real start time, soonest first"""
    def one(sp):
        try:
            return sp, _espn(sp, day)
        except Exception as ex:
            try:
                rows = _csv(sp, repo)
                print('note: %s schedule from the saved file (%s)' % (sp, type(ex).__name__))
                return sp, rows
            except Exception:
                print('note: %s schedule not read (%s)' % (sp, type(ex).__name__))
                return sp, []
    out = []
    with ThreadPoolExecutor(4) as ex:
        for sp, rows in ex.map(one, LEAGUES):
            for gid, date, away, home in rows:
                t = datetime.datetime.fromisoformat(date.replace('Z', '+00:00')).astimezone(ET)
                if t.date() == day and (t.hour, t.minute) != (0, 0):
                    out.append({'sp': sp, 'id': gid, 't': t, 'away': away, 'home': home})
    return sorted(out, key=lambda g: (g['t'], g['sp'], g['id']))


def due(day, repo='.', now=None):
    """when the usual picks email is expected"""
    at = lambda hm_: datetime.datetime(day.year, day.month, day.day, hm_[0], hm_[1], tzinfo=ET)
    base = t = at(DUE.get(day.weekday(), DUE_WEEKDAY))
    try:
        k = json.load(open(os.path.join(repo, 'data', 'kclive.json'), encoding='utf-8'))
        if k.get('date') == day.isoformat() and k.get('at'):
            a, b = k['at'].split(':')
            t = min(at((int(a), int(b))) + datetime.timedelta(minutes=AFTER_LIVE), at(LATEST.get(day.weekday(), DUE_WEEKDAY)))
            if now and t < now:       # that time has passed without an email: back to the usual one
                t = base
    except Exception:
        pass
    return t


def early_games(G, now, due_at, sent=(), within=None):
    end = now + datetime.timedelta(minutes=within) if within else due_at + datetime.timedelta(minutes=GRACE)
    sent = {str(x) for x in sent}
    return [g for g in G if now + datetime.timedelta(minutes=5) < g['t'] and (g['t'] <= end if within else g['t'] <= end) and g['id'] not in sent]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--now')
    ap.add_argument('--repo', default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument('--sent', default='')
    ap.add_argument('--within', type=int)
    ap.add_argument('--before')
    ap.add_argument('--out')
    a = ap.parse_args()
    now = datetime.datetime.fromisoformat(a.now) if a.now else datetime.datetime.now(ET)
    now = now.replace(tzinfo=ET) if now.tzinfo is None else now.astimezone(ET)
    d = due(now.date(), a.repo, now)
    L = early_games(games(now.date(), a.repo), now, d, [x for x in a.sent.replace(' ', '').split(',') if x], a.within)
    if not L:
        print('NONE: no uncovered game %s' % ('in the next %d minutes' % a.within if a.within else 'before the usual email (due %s)' % hm(d)))
        return
    if a.before and L[0]['t'].strftime('%H:%M') >= a.before:
        print('NONE: the first early game is at %s, the 10:45 run covers it' % hm(L[0]['t']))
        return
    print('EARLY %d games, first %s (usual email due %s)' % (len(L), hm(L[0]['t']), hm(d)))
    for g in L:
        print('  %s %s %s @ %s [%s]' % (hm(g['t']), g['sp'].upper(), g['away'], g['home'], g['id']))
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump({'date': now.date().isoformat(), 'ours_only': True, 'intro': '', 'early_games': [g['id'] for g in L]},
                  open(a.out, 'w', encoding='utf-8'))


if __name__ == '__main__':
    main()
