#!/usr/bin/env python3
"""Rox Locks Picks: our own picks card (Keith, Dec 29 2026).

  python3 routine/ourcard.py --repo . --out /tmp/kc/our [--day YYYY-MM-DD] [--nhl-day YYYY-MM-DD]

Reads the Sharp Sheet lists (sheet/data/<sport>_top10.json), our anytime goals (data/nhl_picks.json, the one goal list)
and the Value finder (sheet/data/value.json). Writes into --out:
  card.html   the "Our picks" email section (inline styles, works in Gmail)
  card.txt    the same as plain text
  card_kc.png       KingCap's picks (with --kc picks.json), the same look
  card_<sport>.png  a 1080x1350 image per sport for X / Instagram (only when Pillow is installed; 8 picks an image)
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


def our_rows(picks):
    """one image row per pick of ours: label, name, sub line, big right text, small right text"""
    out = []
    for p in picks:
        out.append({'label': '%s \u00b7 %s' % (p['sp'].upper(), TIER.get(p.get('tier'), '')), 'name': p.get('name', ''),
                    'sub': '%s \u00b7 %s' % (bet_text(p), p.get('team', '')), 'right': odds_s(p.get('odds')), 'rcol': GOOD,
                    'rsub': ('%d%% chance' % round(100 * p['p'])) if p.get('p') else ''})
    return out


def short_game(g):
    """'Minnesota Timberwolves @ Denver Nuggets' -> 'Timberwolves @ Nuggets' (keeps short names as they are)"""
    if ' @ ' not in g or len(g) <= 26:
        return g
    return ' @ '.join(x.split()[-1] for x in g.split(' @ '))


def best_price(line):
    """'FanDuel +330, DraftKings +295 at 6:11 PM ET' -> ('+330', 'FanDuel'); the price that pays most"""
    import re
    best = None
    for book, o in re.findall(r'(FanDuel|DraftKings|BetMGM|Caesars|ESPN BET|Fanatics|BetRivers)\s+([+-]\d{3,4})', line or ''):
        n = int(o)
        dec = 1 + (n / 100.0 if n > 0 else 100.0 / -n)
        if best is None or dec > best[0]:
            best = (dec, o, book)
    return (best[1], best[2]) if best else ('', '')


def kc_rows(picks):
    """KingCap's firm picks (render_picks.py picks.json 'picks', leans left out), High first"""
    order = {'High': 0, 'Medium': 1, 'Low': 2}
    firm = sorted([p for p in picks if not p.get('lean')], key=lambda p: order.get(p.get('conv'), 1))
    out = []
    for p in firm:
        conv = p.get('conf') or p.get('conv') or 'Medium'
        o, book = best_price(p.get('line', '') or p.get('live_odds', ''))
        cat = p.get('cat') or ''
        sub = ' \u00b7 '.join(x for x in [short_game(p.get('game', '')), p.get('time', '')] if x)
        out.append({'label': '%s \u00b7 %s' % ((p.get('sp') or '').upper(), cat.upper()), 'name': p.get('bet', ''), 'sub': sub,
                    'right': o or CONV_WORD.get(conv, 'MEDIUM'), 'rcol': GOOD if o else CONV_COL.get(conv, MUTED),
                    'rsub': (CONV_WORD.get(conv, '') + (' \u00b7 ' + book if book else '')) if o else '', 'rsubcol': CONV_COL.get(conv, MUTED)})
    return out


def fit(dr, text, f, w):
    """cut text to width w with an ellipsis"""
    if dr.textlength(text, font=f) <= w:
        return text
    while text and dr.textlength(text + '\u2026', font=f) > w:
        text = text[:-1]
    return text.rstrip() + '\u2026'


def draw(path, title, day, rows, recs, empty='No picks tonight: nothing passed our rules.'):
    """the X / Instagram post image, 1080 wide (Arctic); the height fits the rows (up to 10)"""
    try:
        from PIL import Image, ImageDraw
    except Exception:
        return False
    show = rows[:10]
    W, H = 1080, max(760, 200 + 138 * len(show) + 160)
    im = Image.new('RGB', (W, H), BG)
    dr = ImageDraw.Draw(im)
    dt = datetime.date.fromisoformat(day)
    dr.text((60, 50), title, fill=ICE, font=font(34, True))
    dr.text((60, 95), dt.strftime('%A, %b ') + str(dt.day), fill=TEXT, font=font(62, True))
    y, gap, ch = 200, 10, 128
    fr, fs = font(46, True), font(24)
    for r in show:
        dr.rounded_rectangle((50, y, W - 50, y + ch), radius=22, fill=PANEL, outline=LINE, width=2)
        rw = max(dr.textlength(r.get('right', ''), font=fr), dr.textlength(r.get('rsub', ''), font=fs))
        room = W - 80 - rw - 30 - 80
        dr.text((80, y + 10), fit(dr, r.get('label', ''), font(21, True), room), fill=ICE, font=font(21, True))
        dr.text((80, y + 34), fit(dr, r.get('name', ''), font(35, True), room), fill=TEXT, font=font(35, True))
        dr.text((80, y + 76), fit(dr, r.get('sub', ''), fs, room), fill=MUTED, font=fs)
        o = r.get('right', '')
        dr.text((W - 80 - dr.textlength(o, font=fr), y + 18), o, fill=r.get('rcol', GOOD), font=fr)
        c = r.get('rsub', '')
        dr.text((W - 80 - dr.textlength(c, font=fs), y + 76), c, fill=r.get('rsubcol', MUTED), font=fs)
        y += ch + gap
    if not show:
        dr.text((60, 260), empty, fill=MUTED, font=font(36))
    fy = H - 130
    dr.line((60, fy, W - 60, fy), fill=LINE, width=2)
    if recs:
        dr.text((60, fy + 18), fit(dr, 'Record: ' + '  \u00b7  '.join(recs[:3]), font(26), W - 120), fill=TEXT, font=font(26))
    dr.text((60, fy + 62), DISCLAIMER, fill=MUTED, font=font(24))
    im.save(path)
    return True


def draw_all(out, name, title, day, rows, recs):
    """up to 10 rows an image, split evenly: name.png, name_2.png, ... ; returns the file names"""
    made, k = [], max(1, (len(rows) + 9) // 10)
    per = max(1, -(-len(rows) // k))
    for j in range(k):
        fn = name + ('' if j == 0 else '_%d' % (j + 1)) + '.png'
        t = title + ('' if k == 1 else ' (%d/%d)' % (j + 1, k))
        if draw(os.path.join(out, fn), t, day, rows[j * per:(j + 1) * per], recs):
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
    if a.kc:   # KingCap's picks first, drawn the same way (Dec 29, Keith: one look for the whole email)
        kd = load(a.kc, {}) or {}
        kp = kd.get('picks') or []
        if kp:
            made += draw_all(a.out, 'card_kc', "KINGCAP'S PICKS", kd.get('date') or day, kc_rows(kp), [])
    for sp in SPORTS:   # then one image per sport of ours, so each fits a post
        mine = [p for p in picks if p['sp'] == sp]
        if mine:
            made += draw_all(a.out, 'card_%s' % sp, 'ROX LOCKS \u00b7 OUR %s PICKS' % sp.upper(), day, our_rows(mine),
                             [r for r in recs if r.upper().startswith(sp.upper()) or (sp == 'nhl' and r.startswith('Anytime'))])
    json.dump({'day': day, 'picks': picks, 'values': values, 'records': recs, 'png': made},
              open(os.path.join(a.out, 'card.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('picks', len(picks), 'png', made)


if __name__ == '__main__':
    main()
