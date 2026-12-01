"""Second, independent recomputation of suspense for every goal row (shares no ranking code with suspense_check.py).

Each row is rebuilt from the match results in data/in: the four earlier matches and the current scores of the
two last matches. The table is recomputed from zero and, in the six-group tournaments, so are the third-placed
teams of the other five groups: finished groups at their final result, groups that have not started their last
day at 0-0 in both matches. suspense = 1 if one goal by any of the four teams changes the teams that qualify.
If two teams are level on every criterion either can qualify (lots, fair play, coefficient): reaching such a
situation counts as a change.
"""
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REN = {'Republic of Ireland': 'Ireland', 'CIS': 'Commonwealth of Independent States', 'FR Yugoslavia': 'Yugoslavia'}
SIX = {'wc': (1986, 1990, 1994), 'eu': (2016, 2021, 2024)}
POS = ('1st', '2nd', '3rd', '4th')


def matches(comp):
    d = pd.read_excel(ROOT / f'data/in/{comp}_goals_men.xlsx')
    d = d[d.stage.astype(str).str.startswith('Group')]
    M, mins = defaultdict(dict), defaultdict(list)
    for r in d.itertuples():
        h, a = REN.get(r.home_team, r.home_team), REN.get(r.away_team, r.away_team)
        x, y = map(int, re.findall(r'\d+', str(r.score))[:2])
        M[r.year, r.stage][h, a] = (x, y)
        if r.goal_minute > 0:
            mins[r.year, r.stage, frozenset((h, a))].append(int(r.goal_minute))
    return M, mins


def table(res, win, only=None):
    """team -> [pts, gd, gs], counting only matches among `only` if given."""
    t = defaultdict(lambda: [0, 0, 0])
    for (h, a), (x, y) in res.items():
        if only and not (h in only and a in only):
            continue
        for u, p, q in ((h, x, y), (a, y, x)):
            t[u][0] += win * (p > q) + (p == q)
            t[u][1] += p - q
            t[u][2] += p
    return t


def blocks(teams, key):
    d = defaultdict(list)
    for t in teams:
        d[key(t)].append(t)
    return [d[k] for k in sorted(d, reverse=True)]


def order(res, rule, win):
    """List of lists, best first; teams in the same list are level on every criterion."""
    full = table(res, win)

    def refine(ts, steps):
        if len(ts) == 1 or not steps:
            return [ts]
        s = steps[0]
        if s == 'h2h':
            m = table(res, win, set(ts))
            # teams still level after the mini-table restart the head-to-head among themselves
            return [z for p in blocks(ts, lambda t: tuple(m[t]))
                    for z in refine(p, steps if len(p) < len(ts) else steps[1:])]
        return [z for p in blocks(ts, lambda t: full[t][s]) for z in refine(p, steps[1:])]

    return refine(list(full), [0, 1, 2, 'h2h'] if rule == 'fifa' else [0, 'h2h', 1, 2]), full


def cut(tiers, k):
    got = []
    for t in tiers:
        room = k - len(got)
        if room == 0:
            break
        if len(t) > room:
            return {frozenset(got + list(c)) for c in combinations(t, room)}
        got = got + t
    return {frozenset(got)}


def outcome(res, rule, win, thirds):
    """Possible sets of teams of the group that qualify."""
    tiers, full = order(res, rule, win)
    if thirds is None:
        return cut(tiers, 2)
    sets = set()
    for s2 in cut(tiers, 2):
        for s3 in cut(tiers, 3):
            if s2 < s3:
                (t,) = s3 - s2
                me = tuple(full[t])
                better, level = sum(o > me for o in thirds), sum(o == me for o in thirds)
                if better <= 3:
                    sets.add(s3)
                if better + level > 3:
                    sets.add(s2)
    return sets


def run(comp, rule, unplayed='zero'):
    """unplayed: how groups that have not started their last day enter the third-place ranking:
    'zero' (both last matches 0-0, the main convention), 'two' (first two matches only), 'final' (final results)."""
    g = pd.read_excel(ROOT / f'data/out/wiki/men/{rule}/{comp}/goals_{comp}_{rule}.xlsx')
    # UEFA file, Euro 2024 Group E: team names sit on other teams' statistics, so take them from the FIFA file
    ref = pd.read_excel(ROOT / f'data/out/wiki/men/fifa/{comp}/goals_{comp}_fifa.xlsx')
    M, mins = matches(comp)
    start = g.drop_duplicates(['year', 'stage']).set_index(['year', 'stage'])
    start = pd.to_datetime(start.date.astype(str).str[:10] + ' ' + start.time.astype(str).str[:5])
    last = {}
    for (y, st), q in ref.groupby(['year', 'stage'], sort=False):
        k = q.iloc[0]
        named = {frozenset((REN.get(a, a), REN.get(b, b))) for a, b in q[['home_team', 'away_team']].dropna().values}
        for pair in combinations(M[y, st], 2):
            if set(pair[0]) & set(pair[1]) or not named <= {frozenset(x) for x in pair}:
                continue
            t = table({m: v for m, v in M[y, st].items() if m not in pair}, 2 if y <= 1992 else 3)
            if all(t[k[p]] == [k[p + '_points'] - 1, k[p + '_goals_diff'], k[p + '_goals_scored']] for p in POS):
                last.setdefault((y, st), []).append(pair)
    out, log = {}, []
    for (y, st), q in g.groupby(['year', 'stage'], sort=False):
        if len(last.get((y, st), [])) != 1:
            log.append((y, st, 'last day not unique', last.get((y, st))))
        pair = last[y, st][0]
        win = 2 if y <= 1992 else 3
        thirds, who = None, ''
        if y in SIX[comp]:
            thirds, who = [], []
            for (y2, s2), mm in M.items():
                if y2 != y or s2 == st:
                    continue
                r2 = dict(mm)
                if start[y2, s2] > start[y, st] and unplayed == 'zero':
                    r2.update({p: (0, 0) for p in last[y2, s2][0]})
                elif start[y2, s2] > start[y, st] and unplayed == 'two':
                    for p in last[y2, s2][0]:
                        r2.pop(p)
                elif start[y2, s2] == start[y, st]:
                    log.append((y, st, 'same kick-off as', s2))
                ti, full = order(r2, rule, win)
                third = {tuple(full[t]) for s in cut(ti, 3) for z in cut(ti, 2) if z < s for t in s - z}
                assert len(third) == 1
                thirds += third
                t3 = [t for b in ti for t in b][2]
                who.append((tuple(full[t3]), f"{t3} {full[t3][0]} ({full[t3][1]:+d}, {full[t3][2]})"
                            + (' [0-0 assumed]' if start[y2, s2] > start[y, st] else '')))
            assert len(thirds) == 5
            who = '; '.join(w for _, w in sorted(who, reverse=True))
        prior = {m: v for m, v in M[y, st].items() if m not in pair}
        gs0 = {t: v[2] for t, v in table(prior, win).items()}
        rf = ref[(ref.year == y) & (ref.stage == st)]
        prev = pm = None
        for (i, r), (_, f) in zip(q.iterrows(), rf.iterrows()):
            if (comp, y, st) == ('eu', 2024, 'Group E'):
                r = r.copy()
                cols = [c for c in q if c.startswith(POS)]
                r[cols] = f[cols].values
            score = {r[p]: r[p + '_goals_scored'] - gs0[r[p]] for p in POS}
            res = {**prior, **{(h, a): (score[h], score[a]) for h, a in pair}}
            tiers, full = order(res, rule, win)
            notes = [f'table of {r[p]} differs' for p in POS
                     if full[r[p]] != [r[p + '_points'], r[p + '_goals_diff'], r[p + '_goals_scored']]]
            rec, n = [r[p] for p in POS], 0
            for b in tiers:
                if set(b) != set(rec[n:n + len(b)]):
                    notes.append('recorded order ' + ' > '.join(rec) + ', should be ' + ' > '.join(' = '.join(z) for z in tiers))
                    break
                n += len(b)
            now = outcome(res, rule, win, thirds)
            if thirds:
                z = {len(s) for s in now}
                if len(z) == 1 and z != {2 + int(r.third_qualify)}:
                    notes.append(f'third_qualify recorded {r.third_qualify}, should be {1 - r.third_qualify}')
            if prev is not None:
                inc = {t: score[t] - prev[t] for t in score}
                if sorted(inc.values()) != [0, 0, 0, 1]:
                    notes.append('goals since previous row: ' + ', '.join(f'{t} {v}' for t, v in inc.items() if v))
            prev = score
            chg = []
            for t in rec:
                r2 = {m: (v[0] + (m in pair and m[0] == t), v[1] + (m in pair and m[1] == t)) for m, v in res.items()}
                new = outcome(r2, rule, win, thirds)
                if new != now:
                    ti2, fu2 = order(r2, rule, win)
                    chg.append((t, sorted(map(sorted, new)), [' = '.join(b) for b in ti2], {a: tuple(v) for a, v in fu2.items()}))
            out[i] = dict(v=int(bool(chg)), now=sorted(map(sorted, now)), chg=chg, notes='; '.join(notes), thirds=who,
                          score='; '.join(f'{h} {score[h]}–{score[a]} {a}' for h, a in pair))
        for h, a in pair:
            if (prev[h], prev[a]) != M[y, st][h, a]:
                log.append((y, st, 'final score', h, a, prev[h], prev[a], 'input', M[y, st][h, a]))
        ok = sorted(m for p in pair for m in mins[y, st, frozenset(p)])
        mine = sorted(int(m) for m in q.goal_minute if m > 0)
        if ok != mine:
            log.append((y, st, 'minutes: input', ok, 'rows', mine))
    return g.join(pd.DataFrame(out).T), log


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).parent))
    import suspense_check as S
    for c in ('wc', 'eu'):
        for r in ('fifa', 'uefa'):
            d, log = run(c, r)
            e = S.evaluate_all(c, r)
            bad = e.susp.astype(int) != d.v.astype(int)
            print('=====', c, r, 'rows', len(d), '| file differs', int((d.suspense != d.v).sum()),
                  '| first code differs', int(bad.sum()), '| notes', int((d.notes != '').sum()))
            for x in d[bad].itertuples():
                print('  DIFF', x.year, x.stage, x.goal_minute, 'independent', x.v, 'tq', x.third_qualify, x.now,
                      [z[:2] for z in x.chg], '| first code', [w[:4] for w in e.loc[x.Index, 'why']], e.loc[x.Index, 'why_x'], x.thirds)
            for x in d[d.notes != ''].itertuples():
                print('  NOTE', x.year, x.stage, x.goal_minute, x.notes)
            for z in log:
                print('  LOG', *z)
