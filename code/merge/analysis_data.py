"""Analysis sample: every tournament with three points for a win, each under the tie-breaking rule it applied.

python analysis_data.py   writes data/out/goals_analysis.xlsx and data/out/mbm_analysis.xlsx

  World Cups 1994-2022           overall goal difference   (goals_merged.xlsx, FIFA rows)
  European Championships 1996-2024  head-to-head            (goals_merged.xlsx, UEFA rows)
  World Cup 2026                 head-to-head              (wc2026.py, 'uefa' files)

Variables added: h2h_rule (1 = head-to-head, 0 = overall goal difference) and wc (1 = World Cup).
fifa_rule and the old h2h column are dropped to avoid confusion with h2h_rule.

Robustness for the 2006 World Cup: the regulations ratified in 2003 put head-to-head first, while the rules applied
at the tournament put overall goal difference first (changed before the tournament). h2h_rule06, suspense06,
qual_changed06 and qual_count06 equal the main variables, except that the 2006 World Cup groups are ranked by
head-to-head (values of the 'uefa' files).
Run after merge.ipynb, suspense_check.py --apply and wc2026.py.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'data/out'
FIRST = 1994   # three points for a win: World Cup from 1994, European Championship from 1996
POS = ('1st', '2nd', '3rd', '4th')


def add_2026(old, new):
    """2026 rows with the Elo columns of the merged files."""
    elo = pd.read_excel(ROOT / 'data/in/elo_wc2026.xlsx').set_index('team').elo_rating
    new = new.copy()
    if 'elo_home' in new and 'elo_favorite' in old:
        new['elo_favorite'] = new[['elo_home', 'elo_away']].max(axis=1)
        new['elo_underdog'] = new[['elo_home', 'elo_away']].min(axis=1)
    for st, q in new.groupby('stage'):
        teams = set(q.iloc[0][list(POS)])
        e = sorted((elo[t] for t in teams), reverse=True)
        for i, c in enumerate(('elo1st', 'elo2nd', 'elo3rd', 'elo4th')):
            new.loc[q.index, c] = e[i]
    new['fifa_rule'] = 1
    return new


def build(level):
    old = pd.read_excel(OUT / f'{level}_merged.xlsx')
    old = old[old.year >= FIRST]
    new = add_2026(old, pd.read_excel(OUT / f'wiki/men/uefa/wc/{level}_wc2026_uefa.xlsx'))
    d = pd.concat([old, new[[c for c in old.columns if c in new]]], ignore_index=True)
    d['wc'] = d.fifa_rule
    d['h2h_rule'] = ((d.fifa_rule == 0) | (d.year == 2026)).astype(int)
    d = d.drop(columns=['fifa_rule', 'h2h'])
    # 2006 World Cup ranked by head-to-head (robustness)
    alt = pd.read_excel(OUT / f'wiki/men/uefa/wc/{level}_wc_uefa.xlsx')
    alt = alt[alt.year == 2006].reset_index(drop=True)
    ix = d.index[(d.wc == 1) & (d.year == 2006)]
    key = ['stage', 'goal_minute'] + (['match_minute'] if level == 'mbm' else [])
    assert (d.loc[ix, key].fillna(-1).values == alt[key].fillna(-1).values).all(), level
    d['h2h_rule06'] = d.h2h_rule
    d.loc[ix, 'h2h_rule06'] = 1
    for v in ('suspense', 'qual_changed', 'qual_count'):
        d[v + '06'] = d[v]
        d.loc[ix, v + '06'] = alt[v].values
    d.to_excel(OUT / f'{level}_analysis.xlsx', index=False)
    g = d.groupby(['year', 'stage', 'wc']).first()
    print(f'{level}: {len(d)} rows, {len(g)} groups '
          f'(head-to-head {int(g.h2h_rule.sum())}, overall goal difference {int((1 - g.h2h_rule).sum())})')
    return d


if __name__ == '__main__':
    build('goals')
    build('mbm')
