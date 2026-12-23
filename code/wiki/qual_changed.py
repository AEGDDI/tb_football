"""qual_changed equals 1 every time the composition of the teams that qualify changes.

python qual_changed.py   (run after stoppage_fix.py; running it again changes nothing)

The composition is the set of possible sets of qualifying teams computed by suspense_recheck.py: one set, or several
when teams are level on every criterion at the cut-off and lots would decide. A goal changes the composition when it
changes the teams that qualify, and also when it creates or removes such a tie (as for the suspense indicator).
Before, the qualifying teams were one list in which level teams had an arbitrary order, so goals that only created or
broke a tie were not counted: Euro 1992 Group 1 (51'), Euro 2008 Group A (34', 87'), World Cup 2022 Group C (67', 90+5').
qual_count is the running total of qual_changed in the group. Changed: the goals and minute files of each competition
under each rule, and the merged files. The 2026 World Cup is computed in the same way in code/wiki/wc2026.py.
"""
from pathlib import Path

import pandas as pd

import stoppage_fix as F
import suspense_recheck as K

OUT = Path(__file__).resolve().parents[2] / 'data/out'


def recompute(comp, rule):
    """Goal rows of one file with qual_changed and qual_count from the composition."""
    d, _ = K.run(comp, rule)
    g = pd.read_excel(OUT / f'wiki/men/{rule}/{comp}/goals_{comp}_{rule}.xlsx')
    assert len(g) == len(d) and (g.index == d.index).all()
    for (y, st), q in d.groupby(['year', 'stage'], sort=False):
        prev, n = None, 0
        for i, r in q.iterrows():
            cur = tuple(map(tuple, r.now))
            ch = int(prev is not None and cur != prev)
            n += ch
            g.at[i, 'qual_changed'], g.at[i, 'qual_count'] = ch, n
            prev = cur
    return g


def main():
    new = {}
    for comp in ('wc', 'eu'):
        for rule in ('fifa', 'uefa'):
            gp, mp = (OUT / f'wiki/men/{rule}/{comp}/{l}_{comp}_{rule}.xlsx' for l in ('goals', 'mbm'))
            old = pd.read_excel(gp)
            g = recompute(comp, rule)
            groups = {(r.year, r.stage) for (i, r) in g.iterrows()
                      if (r.qual_changed, r.qual_count) != (old.at[i, 'qual_changed'], old.at[i, 'qual_count'])}
            m = F.rebuild_minutes(g, pd.read_excel(mp), groups, [])
            print(gp.name, F.write(gp, g), '|', mp.name, F.write(mp, m), '| groups', sorted(groups))
            new[comp, rule] = g
    # merged files: World Cup under the FIFA rule, European Championship under the UEFA rule
    g = pd.read_excel(OUT / 'goals_merged.xlsx')
    src = pd.concat([new['wc', 'fifa'], new['eu', 'uefa']], ignore_index=True)
    assert len(src) == len(g) and (src[['year', 'stage', 'goal_minute']].values == g[['year', 'stage', 'goal_minute']].values).all()
    old = g.copy()
    g[['qual_changed', 'qual_count']] = src[['qual_changed', 'qual_count']].values
    groups = {(r.year, r.stage, r.fifa_rule) for (i, r) in g.iterrows()
              if (r.qual_changed, r.qual_count) != (old.at[i, 'qual_changed'], old.at[i, 'qual_count'])}
    m = F.rebuild_minutes(g, pd.read_excel(OUT / 'mbm_merged.xlsx'), groups, ['fifa_rule'])
    print('goals_merged.xlsx', F.write(OUT / 'goals_merged.xlsx', g), '| mbm_merged.xlsx', F.write(OUT / 'mbm_merged.xlsx', m),
          '| groups', sorted(groups))


if __name__ == '__main__':
    main()
