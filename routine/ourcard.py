#!/usr/bin/env python3
"""Rox Locks Picks: our own picks card (Keith, Dec 29 2026).

  python3 routine/ourcard.py --repo . --out /tmp/kc/our [--day YYYY-MM-DD] [--nhl-day YYYY-MM-DD]

Reads the Sharp Sheet lists (sheet/data/<sport>_top10.json), our anytime goals (data/nhl_picks.json, the one goal list)
and the Value finder (sheet/data/value.json). Writes into --out:
  card.html   the "Our picks" email section (inline styles, works in Gmail)
  card.txt    the same as plain text
  card_kc.png   KingCap's picks (with --kc picks.json): by sport, his quote under each pick, leans on one card
  card_rl.png   our picks in the same layout, by sport (card_rl_2.png ... when one image would be too tall)
                Images need Pillow; without it there are none and the email still goes out.
  card.json   the picks used, with counts
NFL and college picks are ON TRIAL (Dec 29: 3-15 and 1-5; projection test pending) and are left out until they pass.
Prints 'picks N' (0 = nothing of ours today). Standard library + optional Pillow.
"""
import argparse
import datetime
import html
import json
import os

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo('America/New_York')
except Exception:  # pragma: no cover
    ET = None

SPORTS = ('nhl', 'nba')          # in the email; nfl / ncaaf join after they pass the season test
ON_TRIAL = ('nfl', 'ncaaf')
BOOK = {'draftkings': 'DraftKings', 'fanduel': 'FanDuel', 'betmgm': 'BetMGM', 'williamhill_us': 'Caesars', 'betrivers': 'BetRivers',
        'fanatics': 'Fanatics', 'espnbet': 'ESPN BET', 'betonlineag': 'BetOnline', 'lowvig': 'LowVig', 'pinnacle': 'Pinnacle'}
STAT = {'shots': 'shots on goal', 'pts': 'points', 'reb': 'rebounds', 'ast': 'assists', 'threes': 'made threes',
        'rush': 'rushing yards', 'rec': 'receiving yards', 'td': 'anytime TD'}
TIER = {'likely': 'MOST LIKELY', 'threes': 'THREES', 'value': 'VALUE', 'goal': 'ANYTIME GOAL'}
DISCLAIMER = 'For entertainment. 21+. No guarantee. Gamble responsibly: 1-800-GAMBLER.'
E = html.escape

# Arctic colours (the site's theme)
BG, PANEL, LINE, ICE, TEXT, MUTED, GOOD = '#0b1622', '#12233a', '#24405f', '#7fd3ff', '#eaf4ff', '#8fa8c2', '#5be3a4'


def load(path, default=None):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return default


def today_et():
    return datetime.datetime.now(ET).date().isoformat()


def bet_text(p):
    k, need = p.get('kind'), p.get('need')
    if k == 'goal':
        return 'Anytime goal'
    if k == 'td':
        return 'Anytime TD'
    if isinstance(need, (int, float)):
        return 'Over %s %s' % (('%g' % (need - 0.5)), STAT.get(k, k))
    return STAT.get(k, k)


def reason(p):
    out = []
    r10 = p.get('r10')
    if r10 and r10[1]:
        out.append('%d of last %d' % (r10[0], r10[1]))
    rs = p.get('rs')
    if rs and rs[1]:
        out.append('%d of %d this season' % (rs[0], rs[1]))
    g10 = p.get('g10')
    if g10 and g10[1]:
        out.append('%d goals in last %d' % (g10[0], g10[1]))
    if p.get('xs') and p.get('kind') == 'shots':
        out.append('projected %.1f shots' % p['xs'])
    return ' \u00b7 '.join(out[:2])


def rec_line(label, n, hits, units):
    if not n:
        return None
    return '%s %d-%d, %+.1fu' % (label, hits, n - hits, units)


def goal_list(repo, day):
    """our anytime goals (one list since Dec 29): data/nhl_picks.json picks saved for day, and its record since 'from'"""
    d = load(os.path.join(repo, 'data', 'nhl_picks.json'), {}) or {}
    bets = d.get('bets') or []
    out = []
    for b in bets:
        if b.get('date') != day:
            continue
        name = b.get('title', '').replace(' anytime goal', '')
        lg = (b.get('legs') or [{}])[0].get('spec') or {}
        p = b.get('p')
        out.append({'sp': 'nhl', 'kind': 'goal', 'tier': 'goal', 'name': name, 'team': lg.get('team', ''),
                    'odds': b.get('last') or b.get('odds'), 'book': 'draftkings', 'p': p, 'res': b.get('res'),
                    'why': (b.get('note') or '').split(' Last 5: ')[-1].split(' \u00b7 ')[0] if 'Last 5:' in (b.get('note') or '') else ''})
    w = l = 0
    units = 0.0
    for b in bets:
        if b.get('date', '') >= d.get('from', '') and b.get('res') in ('win', 'loss'):
            if b['res'] == 'win':
                w += 1
            else:
                l += 1
            units += (b.get('profit') or 0) / float(b.get('stake') or 10)
    return out, (w, l, units)


def build(repo, day, nhl_day=None):
    picks, recs = [], []
    for sp in SPORTS:
        d = load(os.path.join(repo, 'sheet', 'data', '%s_top10.json' % sp), {}) or {}
        want = nhl_day if (sp == 'nhl' and nhl_day) else day
        src = None
        if d.get('day') == want and d.get('picks'):
            src = d['picks']
        else:
            for n in d.get('nights') or []:
                if n.get('day') == want and n.get('picks'):
                    src = n['picks']
        for p in src or []:
            if p.get('kind') == 'goal':
                continue          # goals come from the one goal list
            picks.append(dict(p, sp=sp))
        t = (d.get('record') or {}).get('tot') or {}
        if sp == 'nhl':
            recs.append(rec_line('NHL shots picks', t.get('pick_shots_n'), t.get('pick_shots_hits', 0), t.get('pick_shots_profit', 0)))
        else:
            recs.append(rec_line(sp.upper() + ' picks', t.get('pick_n'), t.get('pick_hits', 0), t.get('pick_profit', 0)))
    goals, (gw, gl, gu) = goal_list(repo, nhl_day or day)
    picks += goals
    if gw + gl:
        recs.append('Anytime goals %d-%d, %+.1fu' % (gw, gl, gu))
    v = load(os.path.join(repo, 'sheet', 'data', 'value.json'), {}) or {}
    values = []
    if v.get('today') == day:
        for f in sorted((v.get('flags') or []) + (v.get('props') or []), key=lambda f: -(f.get('edge') or 0))[:3]:
            values.append(f)
    order = {'likely': 0, 'threes': 1, 'value': 2, 'goal': 3}
    picks.sort(key=lambda p: (SPORTS.index(p['sp']) if p['sp'] in SPORTS else 9, order.get(p.get('tier'), 5), -(p.get('p') or 0)))
    return picks, values, [r for r in recs if r]


def odds_s(o):
    o = str(o or '')
    return o if o.startswith(('+', '-')) else ('+' + o if o else '')


def value_text(f):
    who = f.get('player') or f.get('team') or f.get('sel') or ''
    bet = f.get('bet') or f.get('label') or f.get('market') or ''
    return ('%s %s' % (who, bet)).strip(), odds_s(f.get('odds') or f.get('price')), BOOK.get(f.get('book'), f.get('book') or ''), f.get('edge')


def html_section(day, picks, values, recs):
    dt = datetime.date.fromisoformat(day)
    head = ("<div style='background:%s;border-radius:16px;padding:18px 16px;margin:18px 0;font-family:Segoe UI,Helvetica,Arial,sans-serif;color:%s'>"
            "<div style='font-size:12px;letter-spacing:2px;color:%s;font-weight:700'>ROX LOCKS \u00b7 OUR PICKS</div>"
            "<div style='font-size:22px;font-weight:800;margin:2px 0 12px'>%s</div>") % (BG, TEXT, ICE, E(dt.strftime('%A, %b ') + str(dt.day)))
    rows = []
    for p in picks:
        chance = '%d%%' % round(100 * p['p']) if p.get('p') else ''
        rows.append(
            "<div style='background:%s;border:1px solid %s;border-radius:12px;padding:10px 12px;margin:0 0 8px'>"
            "<div style='font-size:11px;font-weight:700;letter-spacing:1px;color:%s'>%s \u00b7 %s</div>"
            "<table role='presentation' width='100%%' style='border-collapse:collapse'><tr>"
            "<td style='font-size:17px;font-weight:700;color:%s;padding:2px 0'>%s <span style='color:%s;font-weight:400;font-size:13px'>%s</span></td>"
            "<td align='right' style='font-size:17px;font-weight:800;color:%s;white-space:nowrap'>%s</td></tr>"
            "<tr><td style='font-size:14px;color:%s'>%s</td><td align='right' style='font-size:12px;color:%s;white-space:nowrap'>%s</td></tr></table>"
            "<div style='font-size:12px;color:%s;margin-top:3px'>Our chance <b style='color:%s'>%s</b>%s</div></div>"
            % (PANEL, LINE, ICE, E(p['sp'].upper()), E(TIER.get(p.get('tier'), '')), TEXT, E(p.get('name', '')), MUTED,
               E(p.get('team', '') + (' vs ' + p['opp'] if p.get('opp') else '')), GOOD, E(odds_s(p.get('odds'))),
               TEXT, E(bet_text(p)), MUTED, E(BOOK.get(p.get('book'), p.get('book') or '')), MUTED, GOOD, chance,
               (' \u00b7 ' + E(p.get('why') or reason(p))) if (p.get('why') or reason(p)) else ''))
    if not rows:
        rows.append("<div style='color:%s;font-size:14px'>No picks of ours tonight: nothing passed our rules.</div>" % MUTED)
    val = ''
    if values:
        val = "<div style='font-size:12px;letter-spacing:2px;color:%s;font-weight:700;margin:14px 0 6px'>VALUE FINDER</div>" % ICE
        for f in values:
            t, o, b, e = value_text(f)
            val += ("<div style='font-size:14px;color:%s;margin:0 0 4px'>%s <b style='color:%s'>%s</b> %s%s</div>"
                    % (TEXT, E(t), GOOD, E(o), E(b), (' \u00b7 %+.1f%% vs fair' % (100 * e)) if e else ''))
    foot = ("<div style='border-top:1px solid %s;margin-top:12px;padding-top:8px;font-size:12px;color:%s'>%s%s</div></div>"
            % (LINE, MUTED, ('Record: ' + E(' \u00b7 '.join(recs)) + '<br>') if recs else '', E(DISCLAIMER)))
    return head + ''.join(rows) + val + foot


def text_section(day, picks, values, recs):
    L = ['OUR PICKS (Rox Locks)']
    for p in picks:
        L.append('[%s] %s: %s %s (%s %s), our chance %s%s' % (
            p['sp'].upper(), TIER.get(p.get('tier'), ''), p.get('name', ''), bet_text(p), odds_s(p.get('odds')),
            BOOK.get(p.get('book'), p.get('book') or ''), '%d%%' % round(100 * p['p']) if p.get('p') else '?',
            ('; ' + (p.get('why') or reason(p))) if (p.get('why') or reason(p)) else ''))
    if not picks:
        L.append('No picks of ours tonight: nothing passed our rules.')
    for f in values:
        t, o, b, e = value_text(f)
        L.append('Value finder: %s %s %s' % (t, o, b))
    if recs:
        L.append('Record: ' + ' | '.join(recs))
    L.append(DISCLAIMER)
    return '\n'.join(L)


def font(size, bold=False):
    from PIL import ImageFont
    names = (['segoeuib.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf'] if bold else ['segoeui.ttf', 'arial.ttf', 'DejaVuSans.ttf'])
    for n in names:
        for d in ('', 'C:/Windows/Fonts/', '/usr/share/fonts/truetype/dejavu/'):
            try:
                return ImageFont.truetype(d + n, size)
            except Exception:
                pass
    return ImageFont.load_default()


CONV_COL = {'High': GOOD, 'Medium': '#ffd166', 'Low': MUTED}
CONV_WORD = {'High': 'HIGH', 'Medium': 'MEDIUM', 'Low': 'LOW'}
GOLD = '#ffc21a'
# one colour per sport, used for its section bar and every label in it
SP_COL = {'NFL': '#5b8cff', 'NCAAF': '#d9a066', 'NHL': '#53d8f0', 'NBA': '#ff8a3d', 'MLB': '#b07cff', 'NCAAB': '#f06292'}
SP_NAME = {'NFL': 'NFL', 'NCAAF': 'COLLEGE FOOTBALL', 'NHL': 'NHL', 'NBA': 'NBA', 'MLB': 'MLB', 'NCAAB': 'COLLEGE BASKETBALL'}
SP_ORDER = ['NFL', 'NCAAF', 'NBA', 'NHL', 'NCAAB', 'MLB']
BOOKS = ('FanDuel', 'DraftKings', 'BetMGM', 'Caesars', 'ESPN BET', 'Fanatics', 'BetRivers')


def brand_font(size):
    """the eye-catching wordmark font: a heavy condensed face (Impact, then Segoe UI Black, then bold)"""
    from PIL import ImageFont
    for n in ('impact.ttf', 'Impact.ttf', 'seguibl.ttf', 'Anton-Regular.ttf', 'DejaVuSansCondensed-Bold.ttf'):
        for d in ('', 'C:/Windows/Fonts/', '/usr/share/fonts/truetype/msttcorefonts/', '/usr/share/fonts/truetype/dejavu/',
                  os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts') + '/'):
            try:
                return ImageFont.truetype(d + n, size)
            except Exception:
                pass
    return font(size, True)


def short_game(g):
    """'Minnesota Timberwolves @ Denver Nuggets' -> 'Timberwolves @ Nuggets' (keeps short names as they are)"""
    if ' @ ' not in g or len(g) <= 26:
        return g
    return ' @ '.join(x.split()[-1] for x in g.split(' @ '))


def best_price(line):
    """'FanDuel +330, DraftKings +295 at 6:11 PM ET' -> ('+330', 'FanDuel'); the price that pays most"""
    import re
    best = None
    for book, o in re.findall(r'(%s)\s+([+-]\d{3,4})' % '|'.join(BOOKS), line or ''):
        n = int(o)
        dec = 1 + (n / 100.0 if n > 0 else 100.0 / -n)
        if best is None or dec > best[0]:
            best = (dec, o, book)
    return (best[1], best[2]) if best else ('', '')


def clean_quote(q):
    import re
    q = re.sub(r'\s*\[[\d:\-\u2013 ]+\]', '', q or '').strip()
    return ('KingCap: ' + q) if q else ''


def clean_ts(x):
    import re
    return re.sub(r'\s*\[[\d:\-\u2013 ]+\]', '', x or '').strip()


def kc_sections(picks):
    """KingCap's firm picks grouped by sport, High first inside each sport; a line or two of what he said under each"""
    order = {'High': 0, 'Medium': 1, 'Low': 2}
    groups = {}
    for p in picks:
        if p.get('lean'):
            continue
        conv = p.get('conf') or p.get('conv') or 'Medium'
        o, book = best_price(p.get('line', '') or p.get('live_odds', ''))
        sp = (p.get('sp') or '').upper()
        notes = [x for x in [clean_quote(p.get('quote'))] if x]
        if p.get('shown'):
            notes.append('Shown on his bet slip.')
        groups.setdefault(sp, []).append((order.get(conv, 1), {
            'label': (p.get('cat') or '').upper(), 'name': p.get('bet', ''),
            'sub': ' \u00b7 '.join(x for x in [short_game(p.get('game', '')), p.get('time', '')] if x),
            'notes': notes, 'right': o or 'No price', 'rcol': GOOD if o else MUTED, 'tag': CONV_WORD.get(conv, 'MEDIUM'),
            'tagcol': CONV_COL.get(conv, MUTED), 'rsub': book or 'no line given', 'rsubcol': MUTED}))
    return [{'sp': sp, 'rows': [r for _, r in sorted(groups[sp], key=lambda x: x[0])]}
            for sp in sorted(groups, key=lambda k: SP_ORDER.index(k) if k in SP_ORDER else 99)]


def our_sections(picks):
    out = {}
    for p in picks:
        sp = p['sp'].upper()
        n1 = p.get('why') or reason(p)
        if p.get('kind') == 'goal' and n1:
            n1 = 'Last 5 games: ' + n1
        elif n1:
            n1 = 'Hit ' + n1
        n2 = ''
        if p.get('p') and not p.get('price') and p.get('odds'):
            try:
                o = int(str(p['odds']).replace('+', ''))
                p = dict(p, price=(100.0 / (o + 100) if o > 0 else -o / (100.0 - o)))
            except ValueError:
                pass
        if p.get('p') and p.get('price'):
            n2 = 'Our chance %d%% vs %d%% in the price' % (round(100 * p['p']), round(100 * p['price']))
        elif p.get('p'):
            n2 = 'Our chance %d%%' % round(100 * p['p'])
        opp = ((' @ ' if p.get('home') is False else ' vs ') + p['opp']) if p.get('opp') else ''
        out.setdefault(sp, []).append({'label': TIER.get(p.get('tier'), ''), 'name': p.get('name', ''),
                                       'sub': '%s \u00b7 %s%s' % (bet_text(p), p.get('team', ''), opp), 'notes': [x for x in (n1, n2) if x],
                                       'right': odds_s(p.get('odds')), 'rcol': GOOD, 'rsub': BOOK.get(p.get('book'), p.get('book') or ''), 'rsubcol': MUTED,
                                       'tag': ('%d%% CHANCE' % round(100 * p['p'])) if p.get('p') else '', 'tagcol': ICE})
    return [{'sp': sp, 'rows': out[sp]} for sp in sorted(out, key=lambda k: SP_ORDER.index(k) if k in SP_ORDER else 99)]


def fit(dr, text, f, w):
    """cut text to width w with an ellipsis"""
    if dr.textlength(text, font=f) <= w:
        return text
    while text and dr.textlength(text + '\u2026', font=f) > w:
        text = text[:-1]
    return text.rstrip() + '\u2026'


def wrap(dr, text, f, w, most=2):
    words, lines, cur = (text or '').split(), [], ''
    for wd in words:
        t = (cur + ' ' + wd).strip()
        if dr.textlength(t, font=f) <= w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    if len(lines) > most:
        lines = lines[:most]
        lines[-1] = fit(dr, lines[-1] + ' \u2026', f, w)
    return lines


# --- one layout for every card: 1080 wide, 50 px margins, the same header, section bars, rows and footer ---
W, M, PAD, RIGHT_W = 1080, 50, 30, 250
ROW_BASE, NOTE_H, BAR_H, GAP = 122, 30, 56, 12


def _row_h(dr, r):
    n = sum(len(wrap(dr, x, font(23), W - 2 * M - 2 * PAD - 10)) for x in r.get('notes', [])[:2])
    return ROW_BASE + (NOTE_H * min(n, 2) + 10 if n else 0)


def _header(dr, im, brand, sub, day):
    """KINGCAP (gold) or ROX LOCKS (ice) in the heavy wordmark, the card name beside it, the date under it, an accent line"""
    bf = brand_font(96)
    col = GOLD if brand == 'KINGCAP' else ICE
    dr.text((M, 34), brand, fill=col, font=bf)
    x = M + dr.textlength(brand, font=bf) + 22
    dr.text((x, 74), sub, fill=TEXT, font=font(44, True))
    dt = datetime.date.fromisoformat(day)
    dr.text((M, 152), dt.strftime('%A, %B ') + str(dt.day), fill=MUTED, font=font(32))
    dr.rectangle((M, 204, M + 140, 210), fill=col)
    dr.rectangle((M + 140, 207, W - M, 208), fill=LINE)
    return 236


def _section_bar(dr, y, sp):
    c = SP_COL.get(sp, ICE)
    dr.rounded_rectangle((M, y, W - M, y + BAR_H - 10), radius=12, fill=PANEL)
    dr.rounded_rectangle((M, y, M + 12, y + BAR_H - 10), radius=6, fill=c)
    dr.text((M + 30, y + 7), SP_NAME.get(sp, sp), fill=c, font=font(30, True))
    return y + BAR_H


def _row(dr, y, r, sp):
    h = _row_h(dr, r)
    c = SP_COL.get(sp, ICE)
    dr.rounded_rectangle((M, y, W - M, y + h), radius=18, fill=PANEL, outline=LINE, width=2)
    dr.rectangle((M + 2, y + 18, M + 6, y + h - 18), fill=c)
    L = M + PAD
    room = W - M - PAD - RIGHT_W - L
    dr.text((L, y + 14), fit(dr, r.get('label', ''), font(21, True), room), fill=c, font=font(21, True))
    dr.text((L, y + 38), fit(dr, r.get('name', ''), font(36, True), room), fill=TEXT, font=font(36, True))
    dr.text((L, y + 84), fit(dr, r.get('sub', ''), font(24), room), fill=MUTED, font=font(24))
    # right column, the same on every row: a small tag (his confidence / our chance), the price, the book
    R = W - M - PAD
    tg = r.get('tag', '')
    if tg:
        ft = font(19, True)
        tw = dr.textlength(tg, font=ft)
        dr.rounded_rectangle((R - tw - 20, y + 12, R, y + 38), radius=13, outline=r.get('tagcol', MUTED), width=2)
        dr.text((R - tw - 10, y + 13), tg, fill=r.get('tagcol', MUTED), font=ft)
    o, rs = r.get('right', ''), r.get('rsub', '')
    fr = font(44, True) if o.startswith(('+', '-')) else font(30, True)
    dr.text((R - dr.textlength(o, font=fr), y + (40 if o.startswith(('+', '-')) else 48)), o, fill=r.get('rcol', GOOD), font=fr)
    fs = font(22)
    dr.text((R - dr.textlength(rs, font=fs), y + 88), rs, fill=r.get('rsubcol', MUTED), font=fs)
    ny, nl = y + 124, 0
    if r.get('notes'):
        dr.line((L, ny - 4, W - M - PAD, ny - 4), fill=LINE, width=1)
    for note in r.get('notes', []):
        for ln in wrap(dr, note, font(23), W - 2 * M - 2 * PAD - 10):
            if nl >= 2:
                break
            dr.text((L, ny + 2 + NOTE_H * nl), ln, fill='#b9cbe0', font=font(23))
            nl += 1
    return y + h + GAP


def _list_card(dr, y, title, items, col):
    """leans / mentions: one card, one bullet a line (wrapped)"""
    f = font(24)
    lines = []
    for it in items:
        for i, ln in enumerate(wrap(dr, it, f, W - 2 * M - 2 * PAD - 30, 3)):
            lines.append((i == 0, ln))
    h = 64 + 32 * len(lines) + 16
    dr.rounded_rectangle((M, y, W - M, y + h), radius=18, fill=PANEL, outline=LINE, width=2)
    dr.text((M + PAD, y + 16), title, fill=col, font=font(26, True))
    yy = y + 64
    for first, ln in lines:
        if first:
            dr.ellipse((M + PAD + 2, yy + 12, M + PAD + 12, yy + 22), fill=col)
        dr.text((M + PAD + 28, yy), ln, fill='#cfdcec', font=f)
        yy += 32
    return y + h + GAP


def dr0():
    from PIL import Image, ImageDraw
    return ImageDraw.Draw(Image.new('RGB', (10, 10)))


def _measure(sections, lists):
    from PIL import Image, ImageDraw
    dr = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    h = 236
    for s in sections:
        h += BAR_H + sum(_row_h(dr, r) + GAP for r in s['rows'])
    for title, items in lists:
        n = sum(len(wrap(dr, it, font(24), W - 2 * M - 2 * PAD - 30, 3)) for it in items)
        h += 64 + 32 * n + 16 + GAP
    return h + 150


def draw_card(path, brand, sub, day, sections, lists, recs, empty='No picks today.'):
    lists = [(t, [clean_ts(x) for x in items]) for t, items in lists]
    """one card image: header, sport sections, optional list cards (leans), footer. Height fits the content."""
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return False
    H = max(600, _measure(sections, lists) - 40 + (40 * len(recs and wrap(dr0(), 'Record: ' + '  \u00b7  '.join(recs), font(26), W - 2 * M) or [])))
    im = Image.new('RGB', (W, H), BG)
    dr = ImageDraw.Draw(im)
    y = _header(dr, im, brand, sub, day)
    for s in sections:
        y = _section_bar(dr, y, s['sp'])
        for r in s['rows']:
            y = _row(dr, y, r, s['sp'])
    for title, items in lists:
        y = _list_card(dr, y, title, items, GOLD if brand == 'KINGCAP' else ICE)
    if not sections and not lists:
        dr.text((M, y + 20), empty, fill=MUTED, font=font(34))
    rl = wrap(dr, 'Record: ' + '  \u00b7  '.join(recs), font(26), W - 2 * M) if recs else []
    fy = H - 80 - 40 * len(rl)
    dr.line((M, fy, W - M, fy), fill=LINE, width=2)
    for i, ln in enumerate(rl):
        dr.text((M, fy + 16 + 38 * i), ln, fill=TEXT, font=font(26))
    dr.text((M, fy + 22 + 40 * len(rl)), DISCLAIMER, fill=MUTED, font=font(23))
    im.save(path)
    return True


def draw_paged(out, name, brand, sub, day, sections, lists, recs, most=2300):
    """splits by sport section when one image would pass `most` px tall: name.png, name_2.png ..."""
    pages, cur = [], []
    for s in sections:
        if cur and _measure(cur + [s], []) > most:
            pages.append(cur)
            cur = []
        cur.append(s)
    pages.append(cur)
    made = []
    for i, pg in enumerate(pages):
        last = i == len(pages) - 1
        fn = name + ('' if i == 0 else '_%d' % (i + 1)) + '.png'
        if draw_card(os.path.join(out, fn), brand, sub + ('' if len(pages) == 1 else ' %d/%d' % (i + 1, len(pages))), day, pg,
                     lists if last else [], recs if last else []):
            made.append(fn)
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.')
    ap.add_argument('--out', required=True)
    ap.add_argument('--day')
    ap.add_argument('--kc', help="KingCap's picks.json (render_picks.py format): drawn first as card_kc.png")
    ap.add_argument('--nhl-day', help='tests only: take the NHL picks and goals from this day')
    a = ap.parse_args()
    day = a.day or today_et()
    os.makedirs(a.out, exist_ok=True)
    picks, values, recs = build(a.repo, day, a.nhl_day)
    open(os.path.join(a.out, 'card.html'), 'w', encoding='utf-8').write(html_section(day, picks, values, recs))
    open(os.path.join(a.out, 'card.txt'), 'w', encoding='utf-8').write(text_section(day, picks, values, recs))
    made = []
    if a.kc:   # KingCap's picks first, the same layout (Dec 29, Keith: one organised look for the whole email)
        kd = load(a.kc, {}) or {}
        secs = kc_sections(kd.get('picks') or [])
        lists = [("LEANS & MENTIONS (no firm pick)", kd['leans'])] if kd.get('leans') else []
        if secs or lists:
            made += draw_paged(a.out, 'card_kc', 'KINGCAP', 'PICKS', kd.get('date') or day, secs, lists, [])
    secs = our_sections(picks)
    if secs:
        made += draw_paged(a.out, 'card_rl', 'ROX LOCKS', 'OUR PICKS', day, secs, [], recs)
    json.dump({'day': day, 'picks': picks, 'values': values, 'records': recs, 'png': made},
              open(os.path.join(a.out, 'card.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('picks', len(picks), 'png', made)


if __name__ == '__main__':
    main()
