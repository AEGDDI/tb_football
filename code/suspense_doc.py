"""Word document that explains the suspense value of every goal row, group by group, under both rules.

python code/suspense_doc.py   writes documents/suspense_by_goal.docx

Sample of the paper: World Cups 1994-2026 and European Championships 1996-2024. For each row (kick-off and every
goal of the final matchday) the document gives the score of both matches, the teams that qualify at that moment,
suspense under overall goal difference (GD) and head-to-head (H2H), and which single goal would change the teams
that qualify. The explanations come from suspense_recheck.py (and wc2026.py for 2026), and the values are checked
against the data files.
"""
import sys
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'code/wiki'))
import suspense_recheck as K   # noqa: E402
import wc2026 as W             # noqa: E402

FIRST = {'wc': 1994, 'eu': 1996}
NAME = {'wc': 'World Cup', 'eu': 'European Championship'}
RULE = {'fifa': 'GD', 'uefa': 'H2H'}
LONG = {'fifa': 'overall goal difference', 'uefa': 'head-to-head'}


def names(s):
    s = sorted(s)
    return s[0] if len(s) == 1 else ', '.join(s[:-1]) + ' and ' + s[-1]


def change(now, new):
    """What one goal does to the possible sets of qualifying teams."""
    if len(now) == 1 and len(new) == 1:
        a, b = set(now[0]), set(new[0])
        inn, out = b - a, a - b
        if inn and out:
            return f'{names(inn)} would replace {names(out)}'
        if inn:
            return f'{names(inn)} would also qualify, among the best third-placed teams'
        return f'{names(out)} would drop out of the best third-placed teams'
    if len(now) == 1:
        return 'the last qualifying place would depend on lots (teams level on every criterion)'
    if len(new) == 1:
        return f'the tie for the last qualifying place would be broken ({names(new[0])} qualify)'
    return 'the teams that could qualify by lots would change'


def explain(now, chg):
    if not chg:
        return 'No single goal by any of the four teams changes the teams that qualify.'
    return ' '.join(f'If {c[0]} scores, {change(now, c[1])}.' for c in chg)


def qualifying(now):
    if len(now) == 1:
        return names(now[0])
    common = set.intersection(*map(set, now))
    return f'{names(common)}, and by lots one of {names(set.union(*map(set, now)) - common)}'


def rows(comp, rule):
    """Goal rows of the sample with the explanation columns."""
    if comp == '2026':
        G, elo = W.load()
        d = W.build(G, elo, rule, details=True)
        d['v'] = d.suspense
    else:
        d, _ = K.run(comp, rule)
        d = d[d.year >= FIRST[comp]]
        assert (d.v.astype(int) == d.suspense.astype(int)).all(), (comp, rule)
    return d.reset_index(drop=True)


def table(doc, q, applied):
    t = doc.add_table(rows=1, cols=7)
    t.style = 'Table Grid'
    head = ['Minute', 'Goal', 'Score', 'Qualifying now', 'GD', 'H2H', 'Explanation']
    for c, h in zip(t.rows[0].cells, head):
        c.text = ''
        c.paragraphs[0].add_run(h).bold = True
    other = 'uefa' if applied == 'fifa' else 'fifa'
    for _, r in q.iterrows():
        cells = t.add_row().cells
        goal = 'kick-off' if r.goal_minute == 0 else str(r.scorer_team)
        txt = explain(r[f'now_{applied}'], r[f'chg_{applied}'])
        if r[f'v_{other}'] != r[f'v_{applied}']:
            txt += f' Under {LONG[other]}: ' + explain(r[f'now_{other}'], r[f'chg_{other}'])
        vals = [str(int(r.goal_minute)), goal, r.score, qualifying(r[f'now_{applied}']),
                str(int(r.v_fifa)), str(int(r.v_uefa)), txt]
        for k, (c, v) in enumerate(zip(cells, vals)):
            c.text = ''
            run = c.paragraphs[0].add_run(v)
            run.bold = (k == 4 and applied == 'fifa') or (k == 5 and applied == 'uefa')
    for row in t.rows:
        for c, w in zip(row.cells, (1.3, 2.4, 5.2, 4.2, 1.0, 1.0, 10.6)):
            c.width = Cm(w)
            for p in c.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(8)


def main():
    data = {}
    for comp in ('wc', 'eu', '2026'):
        both = None
        for rule in ('fifa', 'uefa'):
            d = rows(comp, rule)[['year', 'stage', 'goal_minute', 'scorer_team', 'score', 'v', 'now', 'chg']]
            d = d.rename(columns={c: f'{c}_{rule}' for c in ('v', 'now', 'chg', 'score')})
            if both is None:
                both = d
            else:
                assert (both[['year', 'stage', 'goal_minute']].values == d[['year', 'stage', 'goal_minute']].values).all()
                both = pd.concat([both, d[[c for c in d if c.endswith('_uefa')]]], axis=1)
        both['score'] = both.score_fifa
        data[comp] = both
    data['wc'] = pd.concat([data['wc'], data.pop('2026')], ignore_index=True)

    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = Cm(29.7), Cm(21.0)
    for side in ('left_margin', 'right_margin', 'top_margin', 'bottom_margin'):
        setattr(sec, side, Cm(1.5))
    doc.add_heading('Suspense goal by goal', 0)
    for text in (
        'This document explains the value of the suspense indicator at kick-off and after every goal of the final '
        'matchday, for every group of the sample of the paper: the World Cups from 1994 to 2026 and the European '
        'Championships from 1996 to 2024.',
        'Suspense equals 1 when one more goal by any of the four teams, in either match of the group, would change the '
        'set of teams that qualify. Where third-placed teams can qualify, a goal that changes whether the third is '
        'among the best thirds at that moment also counts (groups already finished enter with their final result, '
        'groups not yet played at 0-0). Teams level on every criterion may each qualify (lots): a goal that creates or '
        'removes such a tie counts as a change.',
        'GD: overall goal difference rule (points, goal difference, goals scored, head-to-head). H2H: head-to-head rule '
        '(points, head-to-head, goal difference, goals scored). The value under the rule the tournament applied is in '
        'bold, and the explanation refers to that rule; when the other rule gives a different value, its explanation '
        'follows. Minutes in stoppage time are added to the base minute (45+2 is minute 47). Generated by '
        'code/suspense_doc.py from the data files.'):
        doc.add_paragraph(text)
    for comp in ('wc', 'eu'):
        doc.add_heading(NAME[comp], 1)
        d = data[comp]
        for year, y in d.groupby('year', sort=True):
            applied = 'uefa' if comp == 'eu' or year == 2026 else 'fifa'
            doc.add_heading(f'{NAME[comp]} {year} ({LONG[applied]})', 2)
            for stage, q in y.groupby('stage', sort=True):
                doc.add_heading(f'{stage}', 3)
                table(doc, q, applied)
    out = ROOT / 'documents/suspense_by_goal.docx'
    doc.save(out)
    n = sum(len(d) for d in data.values())
    print('written', out, '| rows', n, '| groups', sum(d.groupby(['year', 'stage']).ngroups for d in data.values()))


if __name__ == '__main__':
    main()
