"""Recompute the suspense indicator for every row of the goal-level and minute-by-minute data.

suspense = 1 if one more goal by ANY of the four teams (in either match of the group)
changes the set of teams of the group that qualify.

Qualifying teams: the top 2 and, in the six-group tournaments, the third if it is among the best
four thirds at that moment (third_teams files: finished groups at their final result, groups that
have not started their last day at 0-0).
FIFA : points, goal difference, goals scored, head-to-head (points, GD, goals), lots.
UEFA : points, head-to-head (points, GD, goals; re-applied to teams still level),
       goal difference, goals scored, lots.
A goal that makes the cut-off depend on lots counts as a change (paper, Appendix A.1).

susp is this definition. susp_g is the group-only version (top 2, or top 3 when third_qualify == 1),
without the goals that only change whether the third-placed team is among the best four thirds.
suspense_recheck.py recomputes susp independently.

python suspense_check.py          lists the rows that differ, writes nothing
python suspense_check.py --apply  writes the recomputed values in the goals, mbm and merged files
                                  (run after the notebooks; changed cells are highlighted in yellow)
"""
import ast
import itertools
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/out/wiki/men'
BASE = '2e7ec8e'   # last commit with the originally recorded values
POS = ('1st', '2nd', '3rd', '4th')
NAMES = {'Republic of Ireland': 'Ireland', 'CIS': 'Commonwealth of Independent States',
         'FR Yugoslavia': 'Yugoslavia'}
THIRDS = {('fifa', 'wc'): 'third_teams_wc_fifa', ('uefa', 'wc'): 'third_teams_wc_eufa',
          ('fifa', 'eu'): 'third_teams_df_eu_fifa', ('uefa', 'eu'): 'third_teams_df_eu_uefa'}


def fixtures(comp):
    """(year, stage) -> list of (home, away, home goals, away goals)."""
    w = pd.read_excel(ROOT / f'data/in/{comp}_goals_men.xlsx')
    w = w[w.stage.astype(str).str.startswith('Group') & (w.year >= 1984)]
    w[['home_team', 'away_team']] = w[['home_team', 'away_team']].replace(NAMES)
    out = {}
    for r in w[['year', 'stage', 'home_team', 'away_team', 'score']].drop_duplicates().itertuples():
        z = re.match(r'\s*(\d+)\D+(\d+)', str(r.score))
        out.setdefault((r.year, r.stage), []).append((r.home_team, r.away_team, int(z[1]), int(z[2])))
    return out


def last_day(fx, start):
    """Find the two final matches: the other four must reproduce points/GD/GS at kick-off."""
    teams = list(start)
    a = teams[0]
    hits = []
    for b in teams[1:]:
        c, d = [t for t in teams if t not in (a, b)]
        cur = {frozenset((a, b)), frozenset((c, d))}
        prev = [f for f in fx if frozenset(f[:2]) not in cur]
        if len(prev) != 4:
            continue
        gd, gs = dict.fromkeys(teams, 0), dict.fromkeys(teams, 0)
        for h, w, x, y in prev:
            gd[h] += x - y; gd[w] += y - x; gs[h] += x; gs[w] += y
        if all((gd[t], gs[t]) == start[t] for t in teams):
            hits.append((cur, prev))
    return hits


def split(ts, key):
    out = []
    for _, g in itertools.groupby(sorted(ts, key=key, reverse=True), key=key):
        out.append(list(g))
    return out


def mini(ts, res, win):
    m = {t: [0, 0, 0] for t in ts}
    for a, b in itertools.combinations(ts, 2):
        g = res[frozenset((a, b))]
        for t, o in ((a, b), (b, a)):
            m[t][0] += win if g[t] > g[o] else 1 if g[t] == g[o] else 0
            m[t][1] += g[t] - g[o]
            m[t][2] += g[t]
    return m


def h2h(ts, res, win):
    m = mini(ts, res, win)
    parts = split(ts, lambda t: tuple(m[t]))
    if len(parts) == 1:
        return parts
    return [q for p in parts for q in (h2h(p, res, win) if len(p) > 1 else [p])]


def rank(T, res, rule, win):
    """Tiers of fully level teams, best first. T: team -> (points, gd, gs)."""
    out = []
    for p in split(T, lambda t: T[t][0]):
        if rule == 'fifa':
            for q in split(p, lambda t: T[t][1:]):
                out += h2h(q, res, win) if len(q) > 1 else [q]
        else:
            for q in (h2h(p, res, win) if len(p) > 1 else [p]):
                out += split(q, lambda t: T[t][1:]) if len(q) > 1 else [q]
    return out


def topk(tiers, k):
    """All top-k sets that are possible (more than one only if the cut-off needs lots)."""
    got = []
    for t in tiers:
        if len(got) + len(t) <= k:
            got += t
        else:
            return {frozenset(got) | frozenset(c) for c in itertools.combinations(t, k - len(got))}
        if len(got) == k:
            break
    return {frozenset(got)}


def third_status(tiers, T, others):
    """Is the third team among the best four? Possible values, level teams count as either."""
    out = set()
    top2 = topk(tiers, 2)
    for s3 in topk(tiers, 3):
        for s2 in top2:
            for t in s3 - s2 if s2 <= s3 else ():
                ahead = sum(o > T[t] for o in others)
                level = sum(o == T[t] for o in others)
                if ahead < 4:
                    out.add(frozenset(s3))
                if ahead + level >= 4:
                    out.add(frozenset(s2))
    return out


class Group:
    def __init__(self, year, stage, d, fx, rule):
        d0 = d.iloc[0]
        self.win = 2 if year <= 1992 else 3
        self.rule = rule
        start = {d0[p]: (d0[p + '_goals_diff'] - d0[p + '_last_game_goals_diff'], None) for p in POS}
        # goals scored before the last day = at the kick-off row
        start = {t: (start[t][0], d0[p + '_goals_scored']) for t, p in zip((d0[p] for p in POS), POS)}
        hits = last_day(fx, start)
        named = {frozenset((NAMES.get(a, a), NAMES.get(b, b)))
                 for a, b in d[['home_team', 'away_team']].dropna().values}
        if len(hits) > 1:
            hits = [h for h in hits if named <= h[0]]
        if len(hits) != 1:
            raise ValueError(f'{year} {stage}: {len(hits)} possible last-day pairings')
        self.cur, prev = hits[0]
        assert named <= self.cur, (year, stage, named, self.cur)
        self.prev = {frozenset((h, a)): {h: x, a: y} for h, a, x, y in prev}
        self.gs0 = {t: v[1] for t, v in start.items()}
        self.opp = {a: b for c in self.cur for a, b in (tuple(c), tuple(c)[::-1])}

    def tiers(self, T, g):
        res = dict(self.prev)
        for c in self.cur:
            res[c] = {t: g[t] for t in c}
        return rank(T, res, self.rule, self.win)

    def evaluate(self, r, others=None):
        T = {r[p]: (r[p + '_points'], r[p + '_goals_diff'], r[p + '_goals_scored']) for p in POS}
        g = {t: T[t][2] - self.gs0[t] for t in T}
        for p in POS:   # consistency of the recorded state
            assert g[r[p]] - g[self.opp[r[p]]] == r[p + '_last_game_goals_diff'], (r.year, r.stage, r.goal_minute)
        k = 2 + int(r.third_qualify)
        pt = lambda x: self.win if x > 0 else 1 if x == 0 else 0
        base_t = self.tiers(T, g)
        base = topk(base_t, k)
        rec = frozenset(r[p] for p in POS[:k])
        xb = third_status(base_t, T, others) if others else None
        why, why_x = [], []
        for t in T:
            o = self.opp[t]
            g2 = dict(g); g2[t] += 1
            T2 = dict(T)
            a, b = g[t] - g[o], g2[t] - g2[o]
            T2[t] = (T[t][0] - pt(a) + pt(b), T[t][1] + 1, T[t][2] + 1)
            T2[o] = (T[o][0] - pt(-a) + pt(-b), T[o][1] - 1, T[o][2])
            ti = self.tiers(T2, g2)
            new = topk(ti, k)
            if new != base:
                lots = len(new) > 1
                alt = next(iter(new - {rec}), rec)
                why.append((t, sorted(rec - alt), sorted(alt - rec), lots,
                            dict(T2)))
            if others:
                xn = third_status(ti, T2, others)
                if xn != xb:
                    t3 = [u for q in ti for u in q][2]
                    why_x.append((t, t3, T2[t3], 1 + sum(v > T2[t3] for v in others), sum(v == T2[t3] for v in others),
                                  sorted(map(sorted, xb)), sorted(map(sorted, xn))))
        return dict(susp=int(bool(why) or bool(why_x)), susp_g=int(bool(why)), why=why, why_x=why_x,
                    bad_set=int(rec not in base), lots_now=int(len(base) > 1))


def evaluate_all(comp, rule, level='goals'):
    """level: 'goals' or 'mbm'. Returns the data with the recomputed columns."""
    g = pd.read_excel(OUT / rule / comp / f'goals_{comp}_{rule}.xlsx')
    d = g if level == 'goals' else pd.read_excel(OUT / rule / comp / f'mbm_{comp}_{rule}.xlsx')
    if (comp, rule) == ('eu', 'uefa'):
        # UEFA file, Euro 2024 Group E: team names sit on other teams' statistics.
        # Use the standings of the FIFA file, which match the results (order is the same).
        f = pd.read_excel(OUT / f'fifa/eu/{level}_eu_fifa.xlsx')
        fg = f if level == 'goals' else pd.read_excel(OUT / 'fifa/eu/goals_eu_fifa.xlsx')
        cols = [c for c in d if c.startswith(POS)]
        for a, b in ((d, f), (g, fg)):
            ia, ib = (x.index[(x.year == 2024) & (x.stage == 'Group E')] for x in (a, b))
            assert len(ia) == len(ib)
            a.loc[ia, cols] = b.loc[ib, cols].values
    fx = fixtures(comp)
    th = pd.read_excel(OUT / rule / comp / f'{THIRDS[rule, comp]}.xlsx')
    th = {k: v.iloc[-1] for k, v in th.groupby(['year', 'stage'])}   # the other groups do not change during the match
    res = {}
    for (y, st), q in g.groupby(['year', 'stage']):
        first = q[q.goal_minute == 0]
        assert len(first) == 1, (y, st, len(first))
        G = Group(y, st, pd.concat([first, q[q.goal_minute > 0]]), fx[y, st], rule)
        for i, r in d[(d.year == y) & (d.stage == st)].iterrows():
            others = None
            t = th.get((y, st))
            if t is not None:
                others = [tuple(ast.literal_eval(t[c])[1:]) for c in t.index
                          if c.startswith('Group ') and c != st]
            res[i] = G.evaluate(r, others)
    return d.join(pd.DataFrame(res).T)


def reason(r, rule):
    """One sentence that explains the recomputed value of a row."""
    if not r.why and r.why_x:
        t, t3, v, pos, lev, a, b = sorted(r.why_x, key=lambda w: (len(w[5]) > 1 or len(w[6]) > 1))[0]
        was = r['3rd']
        team = f'{t3} ({v[0]} pts, {v[1]:+d} gls diff, {v[2]} gls scored)'
        s = f'If {t} scores, the third-placed team is {team}, '
        s += f'level with another third for position {pos}' if lev else f'{("", "first", "second", "third", "fourth", "fifth", "sixth")[pos]} among the thirds'
        out, inn = set(a[0]) - set(b[0]), set(b[0]) - set(a[0])
        if len(a) == 1 and len(b) == 1:
            s += ', so ' + ' and '.join(filter(None, [', '.join(sorted(inn)) and ', '.join(sorted(inn)) + ' qualifies',
                                                      ', '.join(sorted(out)) and ', '.join(sorted(out)) + ' no longer qualifies']))
        else:
            s += ', so qualification changes and could depend on lots' if len(b) > 1 else ', so qualification is no longer decided by lots'
        return s
    if not r.why:
        return 'No single goal by any of the four teams changes the teams that qualify'
    # prefer a goal that gives a clear replacement
    t, out, inn, lots, T = sorted(r.why, key=lambda w: (w[3], not w[1]))[0]
    if not out:
        return f'If {t} scores, the cut-off depends on lots'
    a, b = inn[0], out[0]
    f = lambda u: f'{u} ({T[u][0]} pts, {T[u][1]:+d} gls diff, {T[u][2]} gls scored)'
    s = f'If {t} scores, {f(a)} takes over {f(b)}'
    level = sorted(u for u in T if T[u][0] == T[a][0])
    if T[a][0] == T[b][0]:
        if rule == 'uefa':
            s += f'; {len(level)} teams tied in pts ({", ".join(level)}), decided by the h2h' if len(level) > 2 else '; tied in pts, decided by the h2h'
        elif T[a] == T[b]:
            same = sorted(u for u in T if T[u] == T[a])
            s += f'; {len(same)} teams tied in pts, gls diff and gls scored ({", ".join(same)}), decided by the h2h'
    return s + (' and then, being still tied in every regard, possibly by drawing of lots' if lots else '')


def apply():
    import io
    import subprocess
    import data_fixes
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill
    fill = PatternFill('solid', fgColor='FFFF00')
    recorded = lambda f: pd.read_excel(io.BytesIO(subprocess.check_output(['git', 'show', f'{BASE}:data/out/{f}'], cwd=ROOT)))
    cols = ['suspense'] + data_fixes.COLS
    same = lambda a, b: a == b or (pd.isna(a) and pd.isna(b))

    def write(path, new):
        old = recorded(path.relative_to(ROOT / 'data/out').as_posix())
        wb = load_workbook(path); ws = wb.active
        head = [x.value for x in ws[1]]
        assert ws.max_row == len(new) + 1 == len(old) + 1
        n = dict.fromkeys(cols, 0)
        for c in cols:
            k = head.index(c) + 1
            for i, (v, o) in enumerate(zip(new[c].tolist(), old[c].tolist()), 2):
                cell = ws.cell(i, k)
                if not same(cell.value, v):
                    cell.value = v
                cell.fill = PatternFill() if same(v, o) else fill
                n[c] += not same(v, o)
        wb.save(path); print(path.name, 'cells that differ from the recorded values (yellow):', {k: v for k, v in n.items() if v})

    path = lambda l, c, r: OUT / r / c / f'{l}_{c}_{r}.xlsx'
    F = {}
    for c in ('wc', 'eu'):
        for r in ('fifa', 'uefa'):
            g, m = pd.read_excel(path('goals', c, r)), pd.read_excel(path('mbm', c, r))
            data_fixes.fix(g, m, c, r, F.get((c, 'fifa', 'goals')))
            F[c, r, 'goals'], F[c, r, 'mbm'] = g, m
            write(path('goals', c, r), g); write(path('mbm', c, r), m)
    for (c, r, l), d in F.items():
        d['suspense'] = evaluate_all(c, r, l).susp.astype(int).values
        write(path(l, c, r), d)
    for l in ('goals', 'mbm'):
        write(ROOT / f'data/out/{l}_merged.xlsx', pd.concat([F['wc', 'fifa', l], F['eu', 'uefa', l]], ignore_index=True))


if __name__ == '__main__':
    if '--apply' in sys.argv:
        apply(); sys.exit()
    for comp in ('wc', 'eu'):
        for rule in ('fifa', 'uefa'):
            for level in ('goals', 'mbm'):
                d = evaluate_all(comp, rule, level)
                up, dn = ((d.suspense == 0) & (d.susp == 1)), ((d.suspense == 1) & (d.susp == 0))
                print(f'{comp} {rule} {level}: rows {len(d)}  0->1 {up.sum()}  1->0 {dn.sum()}  '
                      f'set differs {d.bad_set.sum()}  lots now {d.lots_now.sum()}  only through thirds {(d.susp > d.susp_g).sum()}')
                if level == 'goals':
                    for _, r in d[up | dn | (d.bad_set == 1)].iterrows():
                        print('  ', r.year, r.stage, r.goal_minute, f'tq{r.third_qualify}', f'{r.suspense}->{r.susp}',
                              'BADSET' if r.bad_set else '', [(w[0], w[1], w[2], 'lots' if w[3] else '') for w in r.why])
