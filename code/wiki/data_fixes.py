"""Corrections of the standings and qualification columns found by suspense_recheck.py.

Run by suspense_check.py --apply, after the notebooks. fix(goals, mbm, comp, rule) changes the two data frames.
"""
POS = ('1st', '2nd', '3rd', '4th')
PART = ('', '_points', '_goals_diff', '_goals_scored', '_last_game_points', '_last_game_goals_diff')
QUAL = ['third_qualify', 'qualified_teams', 'qual_changed', 'qual_count', 'pts_diff', 'gls_diff', 'h2h', 'new_top_teams']
COLS = [p + s for p in POS for s in PART] + QUAL


def rows(d, year, stage):
    return list(d.index[(d.year == year) & (d.stage == stage)])


def put(g, i, **kw):
    for k, v in kw.items():
        g.at[i, k] = v


def carry(g, m, year, stage, cols):
    """Minute rows take the values of the last goal row."""
    q = g.loc[rows(g, year, stage)]
    for i in rows(m, year, stage):
        last = q[q.goal_minute <= m.at[i, 'match_minute']].iloc[-1]
        for c in cols:
            if m.at[i, c] != last[c]:
                m.at[i, c] = last[c]


def fix(g, m, comp, rule, fifa_goals=None):
    if comp == 'wc':
        # 1990 F: third is among the best four from minute 71 (Ireland and Netherlands level on every criterion)
        i = rows(g, 1990, 'Group F')[3]
        assert g.at[i, 'goal_minute'] == 71
        put(g, i, third_qualify=1, qualified_teams="['England', 'Ireland', 'Netherlands']", pts_diff=-1, gls_diff=-1, h2h=0)
        carry(g, m, 1990, 'Group F', QUAL)
    if (comp, rule) == ('wc', 'uefa'):
        # 1994 E: all teams level on head-to-head points and goal difference; goals scored give Mexico, Ireland, Italy, Norway
        i, j, k = rows(g, 1994, 'Group E')
        if g.at[i, '4th'] == 'Ireland':
            old = {p: {s: g.at[i, p + s] for s in PART} for p in POS}
            for new, src in (('2nd', '4th'), ('3rd', '2nd'), ('4th', '3rd')):
                for s in PART:
                    g.at[i, new + s] = old[src][s]
        put(g, i, qualified_teams="['Mexico', 'Ireland', 'Italy']", new_top_teams="['Ireland', 'Italy', 'Mexico']", h2h=0)
        put(g, j, qual_changed=1, qual_count=1)
        put(g, k, qual_changed=1, qual_count=2)
        carry(g, m, 1994, 'Group E', COLS)
    if comp == 'eu':
        # 2021 F: third is among the best four after the second goal of minute 47
        r = rows(g, 2021, 'Group F')
        i = r[4]
        assert g.at[i, 'goal_minute'] == 47 and g.at[i, '1st_points'] == 7
        put(g, i, third_qualify=1, qualified_teams=str([g.at[i, p] for p in POS[:3]]), pts_diff=0, gls_diff=0, h2h=0)
        if rule == 'fifa':   # same three teams at 31, 47, 47 and 60
            for x, (ch, n) in zip(r[4:], ((0, 1), (0, 1), (1, 2), (1, 3), (1, 4))):
                put(g, x, qual_changed=ch, qual_count=n)
        carry(g, m, 2021, 'Group F', QUAL)
    if (comp, rule) == ('eu', 'uefa'):
        # 2024 E: names were attached to other teams' statistics; the order is the same as under FIFA rules
        a, b = rows(g, 2024, 'Group E'), rows(fifa_goals, 2024, 'Group E')
        for x, y in zip(a, b):
            assert [g.at[x, p] for p in POS] == [fifa_goals.at[y, p] for p in POS]
            for c in COLS[:24] + ['pts_diff', 'gls_diff']:
                g.at[x, c] = fifa_goals.at[y, c]
        carry(g, m, 2024, 'Group E', COLS)
