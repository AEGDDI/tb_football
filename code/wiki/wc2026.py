"""Goal-level and minute-by-minute data of the last matchday of the 2026 World Cup groups, under both rules.

python wc2026.py    reads data/in/wc2026_goals_men.xlsx and elo_wc2026.xlsx (code/scrape/wc2026.py),
                    writes data/out/wiki/men/{fifa,uefa}/wc/{goals,mbm}_wc2026_{rule}.xlsx and checks them

'uefa' is the head-to-head rule, the one the 2026 World Cup applied; 'fifa' is the overall goal difference rule.
The columns are those of goals_wc_fifa.xlsx and mbm_wc_fifa.xlsx, with the same definitions:
  third_qualify    the third-placed team is among the best eight thirds (level on every criterion: it may qualify)
  qualified_teams  the top two, plus the third if third_qualify
  qual_changed     the set of qualified teams differs from the previous row; qual_count is its running total
  pts_diff, gls_diff  points and goal difference of the first team out minus those of the last team in
  suspense         one more goal by any of the four teams changes the teams of the group that qualify
new_top_teams and h2h are left empty (no analysis uses them).

48 teams in 12 groups: the top two and the eight best of the twelve thirds qualify. Thirds are ranked by points,
goal difference and goals scored. Groups that finished earlier enter with their final result, groups that have
not started their last day with both last matches at 0-0 (no two groups played their last day at the same time).
"""
import ast
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from suspense_recheck import cut, order, table   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/out/wiki/men'
POS = ('1st', '2nd', '3rd', '4th')
SLOTS, WIN = 8, 3


def load():
    d = pd.read_excel(ROOT / 'data/in/wc2026_goals_men.xlsx')
    d['ko'] = pd.to_datetime(d.short_date + ' ' + d.time)
    elo = pd.read_excel(ROOT / 'data/in/elo_wc2026.xlsx').set_index('team').elo_rating
    G = {}
    for st, q in d.groupby('stage'):
        m = q[q.goal_minute == 0].sort_values('ko', kind='stable')
        res = {(r.home_team, r.away_team): (r.goals_home, r.goals_away) for r in m.itertuples()}
        last = m.tail(2)
        assert last.ko.nunique() == 1 and m.ko.iloc[-3] < last.ko.iloc[0], st
        pair = [(r.home_team, r.away_team) for r in last.itertuples()]
        goals = q[(q.goal_minute > 0) & q.set_index(['home_team', 'away_team']).index.isin(pair)]
        G[st] = dict(res=res, pair=pair, ko=last.ko.iloc[0], goals=goals.sort_values(['goal_minute', 'goal_minute_et'], kind='stable'))
    return G, elo


def thirds_of(G, st, rule, unplayed='zero'):
    """(points, goal difference, goals scored) of the third-placed team of every other group.
    unplayed: groups that have not started their last day enter with both last matches at 0-0 ('zero', the main
    convention), with their first two matches only ('two'), or with their final results ('final')."""
    out = []
    for s2, g in G.items():
        if s2 == st:
            continue
        r = dict(g['res'])
        if g['ko'] > G[st]['ko'] and unplayed == 'zero':
            r.update({p: (0, 0) for p in g['pair']})
        elif g['ko'] > G[st]['ko'] and unplayed == 'two':
            for p in g['pair']:
                r.pop(p)
        tiers, full = order(r, rule, WIN)
        third = {tuple(full[t]) for s in cut(tiers, 3) for z in cut(tiers, 2) if z < s for t in s - z}
        assert len(third) == 1, (st, s2)
        out += third
    return out


def outcome(res, rule, thirds):
    """Possible sets of qualified teams of the group (more than one only if teams are level on every criterion)."""
    tiers, full = order(res, rule, WIN)
    sets = set()
    for s2 in cut(tiers, 2):
        for s3 in cut(tiers, 3):
            if s2 < s3:
                (t,) = s3 - s2
                me = tuple(full[t])
                better, level = sum(o > me for o in thirds), sum(o == me for o in thirds)
                if better < SLOTS:
                    sets.add(s3)
                if better + level >= SLOTS:
                    sets.add(s2)
    return sets, tiers, full


def state(res, rule, thirds, pair, group_only=False):
    """One row of standings, qualification and suspense for the results `res`.
    group_only: suspense counts only goals that change the top two (top three if the third qualifies now), not
    those that only change whether the third is among the best eight thirds (robustness of the paper)."""
    now, tiers, full = outcome(res, rule, thirds)
    ranked = [t for b in tiers for t in sorted(b)]
    tq = int(any(len(s) == 3 for s in now))
    qual = ranked[:2 + tq]
    if group_only:
        now = cut(tiers, 2 + tq)
    last = {t: (x, y) for h, a in pair for t, x, y in ((h, *res[h, a]), (a, *res[h, a][::-1]))}
    row = {}
    for p, t in zip(POS, ranked):
        x, y = last[t]
        row.update({p: t, p + '_points': full[t][0], p + '_goals_diff': full[t][1], p + '_goals_scored': full[t][2],
                    p + '_last_game_points': WIN * (x > y) + (x == y), p + '_last_game_goals_diff': x - y})
    a, b = POS[len(qual) - 1], POS[len(qual)] if len(qual) < 4 else None
    chg = []
    for t in ranked:   # one more goal by each team, in its last match
        r2 = {m: (v[0] + (m in pair and m[0] == t), v[1] + (m in pair and m[1] == t)) for m, v in res.items()}
        new = cut(order(r2, rule, WIN)[0], 2 + tq) if group_only else outcome(r2, rule, thirds)[0]
        if new != now:
            chg.append((t, sorted(map(sorted, new))))
    row.update(third_qualify=tq, qualified_teams=str(qual),
               pts_diff=row[b + '_points'] - row[a + '_points'] if b else None,
               gls_diff=row[b + '_goals_diff'] - row[a + '_goals_diff'] if b else None, suspense=int(bool(chg)),
               now=sorted(map(sorted, now)), chg=chg,   # details for the goal-by-goal document
               score='; '.join(f'{h} {res[h, a][0]}–{res[h, a][1]} {a}' for h, a in pair))
    return row


def build(G, elo, rule, unplayed='zero', group_only=False, details=False):
    """details: also return now (possible sets of qualified teams), chg (the goals that change them) and score."""
    rows = []
    for st in sorted(G):
        g = G[st]
        thirds = thirds_of(G, st, rule, unplayed)
        res = dict(g['res'])
        res.update({p: (0, 0) for p in g['pair']})
        base = dict(year=2026, stage=st, date=g['ko'].strftime('%Y-%m-%d'), time=g['ko'].strftime('%H:%M'))
        rows.append(dict(base, goal_minute=0, **state(res, rule, thirds, g['pair'], group_only)))
        for r in g['goals'].itertuples():
            m = (r.home_team, r.away_team)
            x, y = res[m]
            res[m] = (x + (r.scorer_nationality == r.home_team), y + (r.scorer_nationality == r.away_team))
            rows.append(dict(base, goal_minute=r.goal_minute, half_time=r.half_time, home_team=r.home_team,
                             away_team=r.away_team, scorer_team=r.scorer_nationality,
                             elo_home=elo[r.home_team], elo_away=elo[r.away_team],
                             **state(res, rule, thirds, g['pair'], group_only)))
        assert res == g['res'], st
    d = pd.DataFrame(rows)
    # composition of the qualifying teams: the possible sets, several if lots would decide (as in qual_changed.py)
    q = d['now'].map(lambda v: tuple(map(tuple, v)))
    d['qual_changed'] = (q != q.groupby(d.stage).shift()).astype(int) * d.stage.duplicated().astype(int)
    d['qual_count'] = d.groupby('stage').qual_changed.cumsum()
    d['new_top_teams'] = d['h2h'] = None
    cols = list(pd.read_excel(OUT / 'fifa/wc/goals_wc_fifa.xlsx', nrows=0).columns)
    return d[cols + ['now', 'chg', 'score']] if details else d[cols]


def minutes(g):
    """One row per minute from 0 to 90 (or the last goal): the values of the last goal row up to that minute."""
    cols = list(pd.read_excel(OUT / 'fifa/wc/mbm_wc_fifa.xlsx', nrows=0).columns)
    goal_cols = ['goal_minute', 'half_time', 'home_team', 'away_team', 'scorer_team', 'elo_home', 'elo_away']
    out = []
    for st, q in g.groupby('stage', sort=False):
        for k in range(0, max(90, int(q.goal_minute.max())) + 1):
            r = q[q.goal_minute <= k].iloc[-1].to_dict()
            if r['goal_minute'] != k:
                r.update(dict.fromkeys(goal_cols))
            out.append(dict(r, match_minute=k))
    return pd.DataFrame(out)[cols]


def check(goals, rule):
    """Final standings as published, and the best thirds."""
    T = pd.read_excel(ROOT / 'data/in/wc2026_standings.xlsx')
    fin = goals.groupby('stage').tail(1)
    bad = []
    for _, r in fin.iterrows():
        pub = T[T.stage == r.stage].sort_values('pos').team.tolist()
        mine = [r[p] for p in POS]
        if pub != mine:
            bad.append((r.stage, 'published', pub, 'computed', mine))
    print(f'{rule}: {len(goals)} goal rows ({int((goals.goal_minute > 0).sum())} goals), '
          f'final order differs from the published tables in {len(bad)} groups; '
          f'thirds that qualify: {int(fin.third_qualify.sum())}')
    for b in bad:
        print('  ', *b)
    return bad


if __name__ == '__main__':
    G, elo = load()
    for rule in ('uefa', 'fifa'):
        g = build(G, elo, rule)
        m = minutes(g)
        check(g, rule)
        g.to_excel(OUT / rule / 'wc' / f'goals_wc2026_{rule}.xlsx', index=False)
        m.to_excel(OUT / rule / 'wc' / f'mbm_wc2026_{rule}.xlsx', index=False)
        print(f'   mean suspense: goals {g.suspense.mean():.3f}, minutes {m.suspense.mean():.3f} ({len(m)} minute rows)')
