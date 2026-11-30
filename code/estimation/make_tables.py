"""Write the estimates of suspense_estimates.py in the LaTeX tables and draw the suspense figures of the paper.

python make_tables.py estimates.pkl   (the file written by suspense_estimates.py)
The regressions come from regression.log (run regression.do first); the tests and correlations from estimates.pkl.
"""
import pickle
import re
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import stata_log
import suspense_estimates as E

T, I = E.ROOT / 'paper/tables', E.ROOT / 'paper/images'
R = pickle.load(open(sys.argv[1], 'rb'))[None]
P, Q, C, D = R['P'], stata_log.regs(), R['C'], E.data()   # regressions: Stata log
NL = {}


def rd(f):
    s = (T / f).read_bytes().decode('utf8')
    NL[f] = '\r\n' if '\r\n' in s else '\n'
    return s.replace('\r\n', '\n')


def wr(f, s):
    (T / f).write_bytes(s.replace('\n', NL[f]).encode('utf8'))


def f3(v):
    t = f'{v:.3f}'
    return '0.000' if t == '-0.000' else t


def cell(x, paren, phantom):
    t = f3(x[1] if paren else x[0])
    if paren:
        return f'$({t})$'
    star = '^{***}' if x[2] < .01 else '^{**}' if x[2] < .05 else '^{*}' if x[2] < .1 else ''
    return '$' + (r'\phantom{-}' if phantom and t[0] != '-' else '') + t + star + '$'


PAT = re.compile(r'\$(?:\\phantom\{-\}|-|\()?[\d.]+\)?(?:\^\{\*+\})?\$')


def put(s, label, vals, phantom=True):
    ls = s.split('\n')
    i = next(k for k, x in enumerate(ls) if x.lstrip().startswith(label))
    for j, par in ((i, 0), (i + 1, 1)):
        pre, _, post = ls[j].partition('&')
        assert len(PAT.findall(post)) == len(vals), ls[j]
        it = iter(vals)
        ls[j] = pre + '&' + PAT.sub(lambda m: cell(next(it), par, phantom), post)
    return '\n'.join(ls)


ROWS = [('Two qual', 'two'), ('Three qual', 'three'), ('2-points', '2pt'), ('3-points', '3pt'), ('Elo common', 'ov')]
s = put(rd('reg_susp.tex'), 'FIFA\\_rule &', [Q[m, k] for m in ('M4', 'M5') for k in ('main', 'year')])
for a, k in ROWS:
    s = put(s, a, [Q['M4', k], Q['M5', k]])
wr('reg_susp.tex', s)
s = put(rd('reg_mbm.tex'), 'FIFA\\_rule &', [Q[m, k] for m in ('A', 'B') for k in ('main', 'year')])
for a, k in ROWS:
    s = put(s, a, [Q['A', k], Q['B', k]])
wr('reg_mbm.tex', s)
s = put(rd('reg_grp.tex'), 'FIFA\\_rule &', [Q[m, k] for m in ('M1', 'M2', 'M3') for k in ('main', 'year')], False)
for a, k in ROWS:
    s = put(s, a, [Q[m, k] for m in ('M1', 'M2', 'M3')], False)
wr('reg_grp.tex', s)

def sgn(v):
    t = f3(v)
    return t if t[0] == '-' else r'\phantom{-}' + t


NAME = {'eu': 'European Championship', 'wc': 'World Cup'}
ROWS3 = (('Suspense, goal level', 'suspense', 'goals'), ('Suspense, minute level', 'suspense', 'mbm'),
         ('Qualification count, goal level', 'qual_count', 'goals'), ('Qualification count, minute level', 'qual_count', 'mbm'))
BS = '\\\\'   # LaTeX line end
L = [r'\begin{table}[H]', r'\centering', r'\small',
     r'\caption{Differences between UEFA and FIFA tie-breaking rules: mean differences and statistical tests}',
     r'\label{tab:tests_diff}', r'\begin{threeparttable}', r'\begin{tabular}{lcccc}', r'\toprule',
     r' & UEFA $-$ FIFA & 95\% CI & $p$ (t-test) & $p$ (Wilcoxon) ' + BS]
for c in ('eu', 'wc'):
    L += [r'\midrule', r'\multicolumn{5}{l}{\textbf{' + NAME[c] + '} (' + str(P['suspense', 'goals'][c]['n']) + ' groups)} ' + BS]
    for lab, v, l in ROWS3:
        x = P[v, l][c]
        L.append(f"{lab} & ${sgn(x['diff'])}$ & $[{f3(x['lo'])},\\ {f3(x['hi'])}]$ & {f3(x['t'])} & {f3(x['w'])} " + BS)
L += [r'\midrule', r'\multicolumn{5}{l}{\textbf{World Cup vs European Championship} (Welch test on the group differences)} ' + BS]
for lab, v, l in ROWS3:
    L.append(f"{lab} & & & {f3(P[v, l]['welch'])} & " + BS)
L += [r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}[flushleft]', r'\small',
      r'\item \textit{Note:} For each group we compute the mean of the variable over its observations under each rule. Reported values are means of the group differences, UEFA $-$ FIFA, with 95\% confidence intervals. The paired t-test tests whether the mean difference is zero, and the Wilcoxon signed-rank test (zero differences excluded) whether the differences are centred on zero. The Welch test compares the group differences of the two tournaments, without assuming equal variances.',
      r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
NL['tests_diff.tex'] = '\r\n'
wr('tests_diff.tex', '\n'.join(L) + '\n')

B = R['B']
VAR = (('Main specification', 'main'), ('Unplayed groups: first two matches', 'two'),
       ('Unplayed groups: final results', 'final'), ('No third-place ranking', 'group'),
       ('Without six early editions', 'sample'))
L = [r'\begin{table}[H]', r'\centering', r'\small', r'\caption{Robustness of the paired tests of suspense}', r'\label{tab:robust_susp}',
     r'\begin{threeparttable}', r'\begin{tabular}{lcccc}', r'\toprule',
     r' & \multicolumn{2}{c}{World Cup} & \multicolumn{2}{c}{European Championship} ' + BS,
     r'\cmidrule(lr){2-3}\cmidrule(lr){4-5}', r' & Goal level & Minute level & Goal level & Minute level ' + BS, r'\midrule']
for lab, k in VAR:
    a = [B[k][l][c] for c in ('wc', 'eu') for l in ('goals', 'mbm')]
    L.append(lab + ' & ' + ' & '.join(f"${sgn(x['diff'])}$" for x in a) + ' ' + BS)
    L.append(' & ' + ' & '.join(f"$({f3(x['t'])})$" for x in a) + ' ' + BS)
    L.append(' & ' + ' & '.join(f"[{x['n']}, {x['differ']}]" for x in a) + ' ' + BS + '[3pt]')
L[-1] = L[-1][:-5]
L += [r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}[flushleft]', r'\small',
      r'\item \textit{Note:} Mean of the group differences in suspense, UEFA $-$ FIFA, with the $p$-value of the paired t-test in parentheses and, in brackets, the number of groups and the number of groups in which the two rules differ. The main specification counts a goal that changes whether the third-placed team is among the best four thirds, with the final matches of groups not yet played treated as 0--0. Each other row changes one element of the main specification. The six early editions are the 1984, 1988, and 1992 European Championships and the 1986, 1994, and 1998 World Cups.',
      r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
NL['robust_susp.tex'] = '\r\n'
wr('robust_susp.tex', '\n'.join(L) + '\n')

for fn, l in (('goals_desc.tex', 'goals'), ('mbm_desc.tex', 'mbm')):
    s = rd(fn)
    for lab, v in (('Suspense', 'suspense'), (r'Qual.\ changed', 'qual_changed'), (r'Qual.\ count', 'qual_count')):
        w = []
        for k in (('wc', 'fifa'), ('eu', 'uefa')):
            d = D[(*k, l)]
            d = d[d.goal_minute > 0] if l == 'goals' else d
            w += [d[v].mean(), d[v].std()]
        line = next(x for x in s.split('\n') if x.startswith(lab) and '&' in x)
        o = line.split('&')
        for j, x in zip((1, 2, 5, 6), w):
            o[j] = o[j].replace(o[j].strip(), f'{x:.2f}')
        s = s.replace(line, '&'.join(o))
    wr(fn, s)

for c in ('eu', 'wc'):
    for l, suf in (('goals', ''), ('mbm', '_mbm')):
        fn = f'corr_{c}{suf}.tex'
        out, r = [], None
        for line in rd(fn).split('\n'):
            m = re.search(r'\\textbf\{(UEFA|FIFA)', line)
            r = m[1].lower() if m else r
            for i, lab in enumerate(('Elo std', 'Avg. qual. count', 'Avg. suspense')):
                if line.startswith(lab):
                    line = f'{lab:<19} & ' + ' & '.join(f3(v) for v in C[c, r, l][i]) + r' \\'
            out.append(line)
        wr(fn, '\n'.join(out))


def fin(f, ax, t, name, leg=None):
    ax.set_title(t)
    ax.set_xlabel('Minute')
    ax.set_ylabel('Average Suspense')
    ax.grid(True, ls='--', lw=.5, color='#cccccc')
    ax.legend(title=leg)
    f.tight_layout()
    f.savefig(I / name, dpi=100)
    plt.close(f)


for c, n in (('wc', 'World Cup'), ('eu', 'European Championship')):
    f, ax = plt.subplots(figsize=(10, 6))
    Z = {}
    for r, col in (('uefa', '#4d4d4d'), ('fifa', '#999999')):
        z = Z[r] = D[c, r, 'mbm'].groupby('match_minute').suspense.mean()
        ax.plot(z.index, z, color=col, lw=2, label=f'{r.upper()} Rules')
    fin(f, ax, f'Suspense Trajectory by minute in the {n}', f'susp_minute_{c}.png')
    g = (Z['fifa'] - Z['uefa']).loc[:90].round(6)
    print(c, 'FIFA minus UEFA', [(a, b, round(g.loc[a:b].mean(), 3)) for a, b in ((0, 30), (31, 60), (61, 90))],
          'min', g.min(), 'max', g.max(), 'positive minutes', [int(i) for i in g.index[g > 0]], 'negative minutes', [int(i) for i in g.index[g < 0]])
    for r in ('uefa', 'fifa'):
        a = D[c, r, 'goals'].groupby(E.KEY).qual_count.mean()
        st = (a <= a.median()).rename('st')
        z = D[c, r, 'mbm'].join(st, on=E.KEY).groupby(['st', 'match_minute']).suspense.mean()
        f, ax = plt.subplots(figsize=(10, 6))
        for k, lab, col in ((True, 'Stable', '#4d4d4d'), (False, 'Volatile', '#999999')):
            ax.plot(z[k].index, z[k], color=col, lw=2, label=lab)
        fin(f, ax, f'Average Suspense by Volatility - {n} ({r.upper()})', f'susp_traj_{c}_{r}.png', 'Group Type')
        print('  ', r, 'volatile minus stable', [(k, round(float(z[False][k] - z[True][k]), 2)) for k in range(0, 91, 10)],
              'stable', int(st.sum()), 'of', len(st))
for c in ('wc', 'eu'):
    for r in ('fifa', 'uefa'):
        x = D[c, r, 'goals']
        x = x[x.goal_minute > 0]
        print(c, r, len(x), 'changed', round(x.qual_changed.mean(), 4), 'suspense', round(x.suspense.mean(), 4))
