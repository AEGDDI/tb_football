"""First-half stoppage time: a goal at 45+x is placed at minute 45, not at minute 45 + x.

python stoppage_fix.py   (run after suspense_check.py --apply; running it again changes nothing)

The scraper stored every goal at its base minute plus the stoppage time, so a goal at 45+2 was at minute 47, after the
start of the second half. Second-half stoppage time keeps base plus stoppage (90+3 is minute 93), since nothing is
played after it. The stoppage minutes stay in goal_minute_et of the raw files.

No goal changes order within its group: the only first-half stoppage goals with another goal at minutes 46 to 45 + x
in the same group are themselves first-half stoppage goals (2002 Group B, 2026 Group C), so the standings, the
qualification columns and suspense of the goal rows stay as they are. Changed:
  data/in/{wc,eu}_goals_men.xlsx                      goal_minute of every first-half stoppage goal (all matchdays)
  data/out/wiki/men/{fifa,uefa}/{wc,eu}/goals_*.xlsx  goal_minute of the final-matchday goals
  data/out/wiki/men/{fifa,uefa}/{wc,eu}/mbm_*.xlsx    the minute rows of the groups concerned, rebuilt from the goal rows
  data/out/goals_merged.xlsx, mbm_merged.xlsx          the same
Cells are edited in place (openpyxl), so the formatting of the files is kept. The 2026 World Cup is handled in
code/scrape/wc2026.py and code/wiki/wc2026.py.
"""
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/out'
REN = {'Republic of Ireland': 'Ireland', 'CIS': 'Commonwealth of Independent States', 'FR Yugoslavia': 'Yugoslavia'}
GOAL_COLS = ['goal_minute', 'scorer_team']   # filled only in the minute of a goal; the other columns carry forward


def same(a, b):
    return a == b or (pd.isna(a) and pd.isna(b))


def write(path, new):
    """Write the cells of `new` that differ from the file, keeping its formatting."""
    old = pd.read_excel(path)
    assert old.shape == new.shape and list(old.columns) == list(new.columns), path
    wb = load_workbook(path)
    ws = wb.active
    n = 0
    for j, c in enumerate(new.columns, 1):
        for i, (a, b) in enumerate(zip(old[c].tolist(), new[c].tolist()), 2):
            if not same(a, b):
                ws.cell(i, j).value = None if pd.isna(b) else b
                n += 1
    if n:
        wb.save(path)
    return n


def stoppage_goals(comp):
    """Number of first-half stoppage goals for each (year, stage, home, away, minute as stored before the fix)."""
    from collections import Counter
    raw = pd.read_excel(ROOT / f'data/in/{comp}_goals_men.xlsx')
    raw = raw[raw.stage.astype(str).str.startswith('Group') & (raw.half_time == 1) & (raw.goal_minute_et > 0)]
    return raw, Counter((r.year, r.stage, REN.get(r.home_team, r.home_team), REN.get(r.away_team, r.away_team),
                         45 + r.goal_minute_et) for r in raw.itertuples())


def fix_goals(g, keys):
    """Goal rows: the first-half stoppage goals move to minute 45. Returns the frame and the groups concerned.
    A key can also match a second-half goal at the same stored minute (Portugal v France, Euro 2021: 45+2 and 47):
    only as many rows as there are stoppage goals are moved, the first ones in the file, which is in time order."""
    g = g.copy()
    hit, left = set(), dict(keys)
    # rows already moved (second run): as many minute-45 goals as the raw files have, in each match
    raw45 = {}
    for comp in ('wc', 'eu'):
        raw = pd.read_excel(ROOT / f'data/in/{comp}_goals_men.xlsx')
        for r in raw[raw.goal_minute == 45].itertuples():
            m = (r.year, r.stage, REN.get(r.home_team, r.home_team), REN.get(r.away_team, r.away_team))
            raw45[m] = raw45.get(m, 0) + 1
    for k in left:
        m = k[:4]
        done = ((g.year == m[0]) & (g.stage == m[1]) & (g.goal_minute == 45)
                & (g.home_team.map(lambda x: REN.get(x, x)) == m[2]) & (g.away_team.map(lambda x: REN.get(x, x)) == m[3])).sum()
        left[k] = min(left[k], raw45.get(m, 0) - done)
    for i, r in g.iterrows():
        k = (r.year, r.stage, REN.get(r.home_team, r.home_team), REN.get(r.away_team, r.away_team), r.goal_minute)
        if r.goal_minute > 45 and left.get(k, 0) > 0:
            g.at[i, 'goal_minute'] = 45
            left[k] -= 1
            hit.add((r.year, r.stage))
    return g, hit


def rebuild_minutes(g, m, groups, by):
    """Minute rows of the groups concerned: the values of the last goal row up to that minute."""
    m = m.copy()
    shared = [c for c in m.columns if c in g.columns and c not in ('year', 'stage', 'date', 'time') + tuple(by)]
    for key in groups:
        sel = lambda d: (d[['year', 'stage'] + by].apply(tuple, axis=1) == key)
        q = g[sel(g)].reset_index(drop=True)
        assert q.goal_minute.is_monotonic_increasing, key
        for i in m.index[sel(m)]:
            k = m.at[i, 'match_minute']
            r = q[q.goal_minute <= k].iloc[-1]
            for c in shared:
                m.at[i, c] = r[c] if (c not in GOAL_COLS or r.goal_minute == k) else None
    return m


def main():
    for comp in ('wc', 'eu'):
        raw, keys = stoppage_goals(comp)
        rp = ROOT / f'data/in/{comp}_goals_men.xlsx'
        full = pd.read_excel(rp)
        ix = full.index.isin(raw.index)
        full.loc[ix, 'goal_minute'] = 45
        print(rp.name, 'cells changed:', write(rp, full))
        for rule in ('fifa', 'uefa'):
            gp, mp = (OUT / f'wiki/men/{rule}/{comp}/{l}_{comp}_{rule}.xlsx' for l in ('goals', 'mbm'))
            g, hit = fix_goals(pd.read_excel(gp), keys)
            m = rebuild_minutes(g, pd.read_excel(mp), {(y, s) for y, s in hit}, [])
            print(gp.name, write(gp, g), '|', mp.name, write(mp, m), '| groups', sorted(hit))
    keys = stoppage_goals('wc')[1] + stoppage_goals('eu')[1]
    g, hit = fix_goals(pd.read_excel(OUT / 'goals_merged.xlsx'), keys)
    groups = {(y, s, f) for y, s in hit for f in g[(g.year == y) & (g.stage == s)].fifa_rule.unique()}
    m = rebuild_minutes(g, pd.read_excel(OUT / 'mbm_merged.xlsx'), groups, ['fifa_rule'])
    print('goals_merged.xlsx', write(OUT / 'goals_merged.xlsx', g), '| mbm_merged.xlsx', write(OUT / 'mbm_merged.xlsx', m))


if __name__ == '__main__':
    main()
