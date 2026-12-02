"""Write the tables (paper/tables) and figures (paper/images) of the paper, and print the numbers quoted in the text.

python make_tables.py estimates.pkl   (the file written by suspense_estimates.py)
The regressions come from regression.log (run regression.do first); the tests and correlations from estimates.pkl.

Rules: 'fifa' = overall goal difference (GD), 'uefa' = head-to-head (H2H).
"""
import pickle
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import stata_log
import suspense_estimates as E

T, I = E.ROOT / 'paper/tables', E.ROOT / 'paper/images'
R = pickle.load(open(sys.argv[1], 'rb'))[None]
P, Q, C, B, D = R['P'], stata_log.regs(), R['C'], R['B'], E.data()
BS = '\\\\'
STARS = r'$^{*}p<0.10$, $^{**}p<0.05$, $^{***}p<0.01$.'
GD, H2H = 'overall goal difference', 'head-to-head'
SAMPLE_GD, SAMPLE_H2H = 'World Cups 1994--2022', 'European Championships 1996--2024 and World Cup 2026'


def wr(name, lines):
    (T / name).write_bytes(('\r\n'.join(lines) + '\r\n').encode('utf8'))


def f3(v):
    t = f'{v:.3f}'
    return '0.000' if t == '-0.000' else t


def sgn(v):
    t = f3(v)
    return t if t[0] == '-' else r'\phantom{-}' + t


def est(x):
    star = '^{***}' if x[2] < .01 else '^{**}' if x[2] < .05 else '^{*}' if x[2] < .1 else ''
    return f'${sgn(x[0])}{star}$', f'$({f3(x[1])})$'


def nobs(n):
    return f'{n:,}'.replace(',', '{,}')


ROB = (('Two qualifying teams', 'two'), ('Three qualifying teams', 'three'), ('Elo common support', 'ov'),
       ('Without World Cup 2026', 'no26'), ('Without World Cup 2006', 'no06'), ('World Cup 2006 as head-to-head', 'alt06'))


F = stata_log.full()
# Panel A rows: variable, label, scale (Elo effects per 100 rating points)
VARS = (('h2h_rule', 'Head-to-head rule', 1),
        ('elo_favorite', r'Elo, stronger team in the match (\textit{elo\_fav})', 100),
        ('elo_underdog', r'Elo, weaker team in the match (\textit{elo\_und})', 100),
        ('elo1st', r'Elo, strongest team in the group (\textit{elo1st})', 100),
        ('elo2nd', r'Elo, second (\textit{elo2nd})', 100),
        ('elo3rd', r'Elo, third (\textit{elo3rd})', 100),
        ('elo4th', r'Elo, weakest team in the group (\textit{elo4th})', 100),
        ('year_c', 'Year trend (years since 2000)', 1),
        ('_cons', 'Constant', 1))


def regtable(name, label, caption, models, heads, notes):
    """Panel A: every regressor, main and + year trend for each model; Panel B: robustness with year trend."""
    k = len(models)
    cols = 'l ' + ' '.join(['cc'] * k)
    span = ''.join(f'\\cmidrule(lr){{{2 + 2 * i}-{3 + 2 * i}}}' for i in range(k))
    L = [r'\begin{table}[H]', r'\centering', f'\\caption{{{caption}}}', f'\\label{{{label}}}', r'\begin{threeparttable}',
         r'\small', f'\\begin{{tabular}}{{{cols}}}', r'\toprule']
    for h in heads:
        L.append(' & ' + ' & '.join(f'\\multicolumn{{2}}{{c}}{{{x}}}' for x in h) + ' ' + BS)
    L += [span, ' & ' + ' & '.join(f'({i})' for i in range(1, 2 * k + 1)) + ' ' + BS, r'\midrule',
          f'\\multicolumn{{{2 * k + 1}}}{{l}}{{\\textit{{Panel A: Main specifications}}}} {BS}[2pt]']
    cols_a = [F[m, s] for m in models for s in ('main', 'year')]
    for v, lab, scale in VARS:
        if not any(v in c['vars'] for c in cols_a):
            continue
        a = [est((c['vars'][v][0] * scale, c['vars'][v][1] * scale, c['vars'][v][2])) if v in c['vars'] else ('', '')
             for c in cols_a]
        L.append(f'{lab} & ' + ' & '.join(x[0] for x in a) + ' ' + BS)
        L.append(' & ' + ' & '.join(x[1] for x in a) + ' ' + BS + '[2pt]')
    L.append('Observations & ' + ' & '.join(nobs(c['n']) for c in cols_a) + ' ' + BS)
    L.append(r'Pseudo $R^2$ & ' + ' & '.join(f'{c["r2"]:.3f}' for c in cols_a) + ' ' + BS)
    L += [r'\midrule', f'\\multicolumn{{{2 * k + 1}}}{{l}}{{\\textit{{Panel B: Robustness, head-to-head rule only '
          f'(all specifications include year trend)}}}} {BS}[2pt]',
          ' & ' + ' & '.join(f'\\multicolumn{{2}}{{c}}{{{m if m[0] == "M" else "MBM-" + m}}}' for m in models) + ' ' + BS,
          span]
    for lab, s in ROB:
        a = [est(Q[m, s]) for m in models]
        L.append(f'{lab} & ' + ' & '.join(f'\\multicolumn{{2}}{{c}}{{{x[0]}}}' for x in a) + ' ' + BS)
        L.append(' & ' + ' & '.join(f'\\multicolumn{{2}}{{c}}{{{x[1]}}}' for x in a) + ' ' + BS)
    L += [r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}', r'\small', r'\item \textit{Notes:} ' + notes + ' ' + STARS,
          r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
    wr(name, L)


COMMON = (f'\\textit{{Head-to-head rule}} equals 1 for groups ranked by {H2H} results ({SAMPLE_H2H}) and 0 for groups '
          f'ranked by {GD} ({SAMPLE_GD}). ')
PANEL_B = ('Panel~B: groups in which two teams qualify or in which the third-placed team qualifies at that moment, groups '
           'whose Elo ratings lie within the range of both rules, the samples without the 2026 and without the 2006 World Cup, '
           'and the 2006 World Cup ranked by head-to-head, as in the regulations ratified in 2003. ')
ELO = 'Elo effects are per 100 rating points. '
regtable('reg_grp.tex', 'tab:reg_grp', 'Effect of the head-to-head rule on qualification change and count', ('M1', 'M2', 'M3'),
         [('M1: Logit (AME)', 'M2: Logit (AME)', 'M3: Poisson (coef)'),
          (r'\textit{qual\_changed}', r'\textit{qual\_changed}', r'\textit{qual\_count}')],
         COMMON + ELO + 'M1 and M2 are logit models of \\textit{qual\\_changed} estimated on the goals of the final matchday; '
         'coefficients are average marginal effects (AME). M3 is a Poisson model of the number of changes in the set of '
         'qualifying teams in a group (\\textit{qual\\_count}), one observation per group; coefficients are log-rate '
         'coefficients, with the constant (average marginal effects have none). M1 controls for the Elo ratings of the stronger (\\textit{elo\\_fav}) and weaker (\\textit{elo\\_und}) '
         'team in the match of the goal; M2 and M3 for the four group-level Elo ranks (\\textit{elo1st}--\\textit{elo4th}). '
         'Standard errors are clustered at the group (year~$\\times$~stage) level for M1--M2 and heteroskedasticity-robust '
         'for M3. ' + PANEL_B)
regtable('reg_susp.tex', 'tab:reg_susp', 'Effect of the head-to-head rule on suspense, goal-level logit (AME)', ('M4', 'M5'),
         [('M4: Match-level Elo', 'M5: Group-level Elo')],
         COMMON + ELO + 'Logit models of the binary \\textit{suspense} indicator estimated on the goals of the final matchday; '
         'coefficients are average marginal effects (AME). Standard errors are clustered at the group '
         '(year~$\\times$~stage) level. ' + PANEL_B)
regtable('reg_mbm.tex', 'tab:reg_mbm', 'Minute-level logit models: effect of the head-to-head rule on suspense and qualification change',
         ('A', 'B'), [(r'MBM-A: \textit{suspense}', r'MBM-B: \textit{qual\_changed}')],
         COMMON + ELO + 'Logit models estimated on the minute-by-minute dataset; coefficients are average marginal effects (AME). '
         'MBM-A uses the binary \\textit{suspense} indicator; MBM-B uses \\textit{qual\\_changed}, which equals 1 when the '
         'last goal scored up to that minute changed the set of qualifying teams. Standard errors are clustered at the group '
         '(year~$\\times$~stage) level. ' + PANEL_B)


# ---------------------------------------------------------------- descriptive statistics, by the rule applied
def desc(name, level, label, caption, rows, unit):
    d = D[level]
    d = d[d.goal_minute > 0] if level == 'goals' else d
    parts = [d[d.h2h_rule == 0], d[d.h2h_rule == 1]]
    L = [r'\begin{table}[H]', r'\centering', f'\\caption{{{caption}}}', f'\\label{{{label}}}', r'\begin{threeparttable}',
         r'\begin{tabular}{lrrrrrrrr}', r'\toprule',
         r' & \multicolumn{4}{c}{Overall goal difference} & \multicolumn{4}{c}{Head-to-head} ' + BS,
         r'\cmidrule(lr){2-5}\cmidrule(lr){6-9}', r' & Mean & SD & Min & Max & Mean & SD & Min & Max ' + BS, r'\midrule']
    for lab, v, dec in rows:
        cells = []
        for p in parts:
            x = p[v]
            cells += [f'{x.mean():.{dec}f}', f'{x.std():.{dec}f}', f'{x.min():.0f}', f'{x.max():.0f}']
        L.append(f'{lab:<18} & ' + ' & '.join(cells) + ' ' + BS)
    groups = [p.groupby(['year', 'stage']).ngroups for p in parts]
    L += [r'\midrule', f'Observations       & \\multicolumn{{4}}{{c}}{{{nobs(len(parts[0]))}}} & '
          f'\\multicolumn{{4}}{{c}}{{{nobs(len(parts[1]))}}} ' + BS,
          f'Groups             & \\multicolumn{{4}}{{c}}{{{groups[0]}}} & \\multicolumn{{4}}{{c}}{{{groups[1]}}} ' + BS,
          r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}', r'\small',
          r'\item \textit{Notes:} ' + unit + f' Overall goal difference: {SAMPLE_GD}. Head-to-head: {SAMPLE_H2H}. '
          r'\textit{Qual.\ changed} equals~1 when the set of qualifying teams changes with the (last) goal. '
          r'\textit{Qual.\ count} is the cumulative number of such changes within the group. \textit{Suspense} equals~1 '
          r'when one more goal would change the set of qualifying teams. '
          + (r'\textit{Elo (favourite)} and \textit{Elo (underdog)} are the Elo ratings of the stronger and weaker team in the '
             r'match of the goal. ' if level == 'goals' else '')
          + r'\textit{Elo 1st}--\textit{Elo 4th} are the Elo ratings of the four teams of the group, from highest to lowest.',
          r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
    wr(name, L)
    return parts


ELO = [('Elo 1st', 'elo1st', 1), ('Elo 2nd', 'elo2nd', 1), ('Elo 3rd', 'elo3rd', 1), ('Elo 4th', 'elo4th', 1)]
OUTC = [(r'Qual.\ changed', 'qual_changed', 2), (r'Qual.\ count', 'qual_count', 2), ('Suspense', 'suspense', 2)]
DG = desc('goals_desc.tex', 'goals', 'tab:desc_stats_goals', 'Descriptive statistics, goal-level dataset',
          [('Goal minute', 'goal_minute', 2), ('Half time', 'half_time', 2)] + OUTC
          + [('Elo (favourite)', 'elo_favorite', 1), ('Elo (underdog)', 'elo_underdog', 1)] + ELO,
          'Unit of observation: a goal scored on the final matchday of the group stage.')
DM = desc('mbm_desc.tex', 'mbm', 'tab:desc_stats_mbm', 'Descriptive statistics, minute-by-minute dataset', OUTC + ELO,
          'Unit of observation: a group minute on the final matchday, from minute~0 to minute~90 (later if a goal was '
          'scored in stoppage time); each minute takes the values of the last goal scored up to that minute.')

# ---------------------------------------------------------------- appendix: same groups under both rules
NAME = {'eu': 'European Championship 1996--2024', 'wc': 'World Cup 1994--2026'}
ROWS3 = (('Suspense, goal level', 'suspense', 'goals'), ('Suspense, minute level', 'suspense', 'mbm'),
         ('Qualification count, goal level', 'qual_count', 'goals'), ('Qualification count, minute level', 'qual_count', 'mbm'))
L = [r'\begin{table}[H]', r'\centering', r'\small',
     r'\caption{Same groups under both rules: head-to-head minus overall goal difference}',
     r'\label{tab:tests_diff}', r'\begin{threeparttable}', r'\begin{tabular}{lcccc}', r'\toprule',
     r' & H2H $-$ GD & 95\% CI & $p$ (t-test) & $p$ (Wilcoxon) ' + BS]
for c in ('wc', 'eu'):
    L += [r'\midrule', r'\multicolumn{5}{l}{\textbf{' + NAME[c] + '} (' + str(P['suspense', 'goals'][c]['n']) + ' groups)} ' + BS]
    for lab, v, l in ROWS3:
        x = P[v, l][c]
        L.append(f"{lab} & ${sgn(x['diff'])}$ & $[{f3(x['lo'])},\\ {f3(x['hi'])}]$ & {f3(x['t'])} & {f3(x['w'])} " + BS)
L += [r'\midrule', r'\multicolumn{5}{l}{\textbf{World Cup vs European Championship} (Welch test on the group differences)} ' + BS]
for lab, v, l in ROWS3:
    L.append(f"{lab} & & & {f3(P[v, l]['welch'])} & " + BS)
L += [r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}[flushleft]', r'\small',
      r'\item \textit{Note:} Every group is ranked under both rules with the same goals. For each group we compute the mean '
      r'of the variable over its observations under each rule. Reported values are means of the group differences, '
      r'head-to-head (H2H) minus overall goal difference (GD), with 95\% confidence intervals. The paired t-test tests whether '
      r'the mean difference is zero, and the Wilcoxon signed-rank test (zero differences excluded) whether the differences '
      r'are centred on zero. The Welch test compares the group differences of the two tournaments, without assuming equal '
      r'variances.', r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
wr('tests_diff.tex', L)

VAR = (('Main specification', 'main'), ('Unplayed groups: first two matches', 'two'),
       ('Unplayed groups: final results', 'final'), ('No ranking of third-placed teams', 'group'),
       ('Without the 1994 and 1998 World Cups', 'sample'))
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
      r'\item \textit{Note:} Mean of the group differences in suspense, head-to-head minus overall goal difference, with the '
      r'$p$-value of the paired t-test in parentheses and, in brackets, the number of groups and the number of groups in '
      r'which the two rules differ. The main specification counts a goal that changes whether the third-placed team is '
      r'among the best thirds, with the final matches of groups not yet played treated as 0--0. Each other row changes one '
      r'element of the main specification. The last row excludes the two World Cups for which we could not consult the '
      r'regulations.', r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
wr('robust_susp.tex', L)

for c, cname in (('eu', 'European Championship'), ('wc', 'World Cup')):
    for l, suf, lname in (('goals', '', 'goal-level'), ('mbm', '_mbm', 'minute-by-minute')):
        L = [r'\begin{table}[H]', r'\centering', r'\small',
             f'\\caption{{Correlation matrices for {lname} aggregation in the {cname}}}', f'\\label{{tab:corr_{c}{suf}}}',
             r'\begin{tabular}{lccc}', r'\toprule', r' & Elo std & Avg. qual. count & Avg. suspense ' + BS]
        for r, rname in (('uefa', 'Head-to-head rule'), ('fifa', 'Overall goal difference rule')):
            L += [r'\midrule', f'\\multicolumn{{4}}{{l}}{{\\textbf{{{rname}}}}} ' + BS]
            for i, lab in enumerate(('Elo std', 'Avg. qual. count', 'Avg. suspense')):
                L.append(f'{lab:<19} & ' + ' & '.join(f3(v) for v in C[c, r, l][i]) + ' ' + BS)
        L += [r'\bottomrule', r'\end{tabular}', r'\end{table}']
        wr(f'corr_{c}{suf}.tex', L)


# ---------------------------------------------------------------- minutes with suspense per final matchday
def minutes_table():
    """Minutes 1-90 of a group's final matchday with suspense = 1: head-to-head minus overall goal difference."""
    import statsmodels.formula.api as smf
    from scipy import stats
    m = D['mbm'][(D['mbm'].match_minute >= 1) & (D['mbm'].match_minute <= 90)]
    g = m.groupby(['year', 'stage', 'wc']).agg(
        susp=('suspense', 'sum'), susp06=('suspense06', 'sum'), n=('suspense', 'size'), h2h=('h2h_rule', 'first'),
        h2h06=('h2h_rule06', 'first'), e1=('elo1st', 'first'), e2=('elo2nd', 'first'), e3=('elo3rd', 'first'),
        e4=('elo4th', 'first'), year_=('year', 'first')).reset_index(drop=True)
    assert (g.n == 90).all()
    g['yc'] = g.year_ - 2000
    a, b = g[g.h2h == 0].susp, g[g.h2h == 1].susp
    rows = [('Raw difference', b.mean() - a.mean(), None, stats.ttest_ind(b, a, equal_var=False).pvalue, len(g))]
    for lab, f, h in (('Elo controls', 'susp ~ h2h + e1 + e2 + e3 + e4', 'h2h'),
                      ('Elo controls and year trend', 'susp ~ h2h + e1 + e2 + e3 + e4 + yc', 'h2h'),
                      ('Elo controls and year trend, 2006 as head-to-head', 'susp06 ~ h2h06 + e1 + e2 + e3 + e4 + yc', 'h2h06')):
        r = smf.ols(f, g).fit(cov_type='HC1')
        rows.append((lab, r.params[h], r.bse[h], r.pvalues[h], len(g)))
    same = []
    for c, lab in (('wc', 'World Cup 1994--2026'), ('eu', 'European Championship 1996--2024')):
        s = {r: D[c, r, 'mbm'].query('1 <= match_minute <= 90').groupby(['year', 'stage']).suspense.sum() for r in E.RULES}
        d = s['uefa'] - s['fifa']
        se = d.std(ddof=1) / len(d) ** .5
        same.append((lab, d.mean(), se, stats.ttest_1samp(d, 0).pvalue, len(d)))
    L = [r'\begin{table}[H]', r'\centering', r'\small',
         r'\caption{Minutes with suspense on the final matchday: head-to-head minus overall goal difference}',
         r'\label{tab:susp_minutes}', r'\begin{threeparttable}', r'\begin{tabular}{lcccc}', r'\toprule',
         r' & Minutes & SE & $p$ & Groups ' + BS, r'\midrule',
         f'\\multicolumn{{5}}{{l}}{{\\textit{{Groups under the rule applied: {GD} {a.mean():.1f}, {H2H} {b.mean():.1f} minutes}}}} ' + BS]
    for part in (rows, same):
        if part is same:
            L += [r'\midrule', r'\multicolumn{5}{l}{\textit{Same groups, both rules (paired)}} ' + BS]
        for lab, v, se, p, n in part:
            L.append(f'{lab} & ${v:+.1f}$ & ' + (f'({se:.1f})' if se is not None else '--') + f' & {f3(p)} & {n} ' + BS)
    L += [r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}[flushleft]', r'\small',
          r'\item \textit{Note:} Number of minutes, from minute 1 to minute 90 of the final matchday, in which '
          r'\textit{suspense} equals 1, per group (both matches of a group are played at the same time). Upper panel: '
          f'groups ranked under the rule they applied ({SAMPLE_GD}: {GD}; {SAMPLE_H2H}: {H2H}); raw difference with a '
          r'Welch test, and OLS of the number of minutes on the head-to-head dummy with the four group-level Elo ratings '
          r'and heteroskedasticity-robust standard errors. Lower panel: every group ranked under both rules with the same '
          r'goals, paired t-test.', r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
    wr('susp_minutes.tex', L)
    print('minutes', 'GD', round(a.mean(), 1), 'H2H', round(b.mean(), 1), [(x[0], round(x[1], 1), x[2] and round(x[2], 1), round(x[3], 3)) for x in rows + same])


minutes_table()

# ---------------------------------------------------------------- figures
def fin(f, ax, t, name, leg=None, ylab='Average suspense'):
    ax.set_title(t)
    ax.set_xlabel('Minute')
    ax.set_ylabel(ylab)
    ax.grid(True, ls='--', lw=.5, color='#cccccc')
    ax.legend(title=leg)
    f.tight_layout()
    f.savefig(I / name, dpi=100)
    plt.close(f)


f, axes = plt.subplots(1, 2, figsize=(16, 5), sharey=True)
for ax, p, t, col in ((axes[0], DG[0], f'Overall goal difference ({SAMPLE_GD.replace("--", "-")})', '#999999'),
                      (axes[1], DG[1], 'Head-to-head (Euros 1996-2024, World Cup 2026)', '#4d4d4d')):
    ax.hist(p.goal_minute, bins=range(0, 105, 5), density=True, color=col, edgecolor='black')
    ax.set_title(t)
    ax.set_xlabel('Minute of goal (5-minute intervals)')
    ax.grid(True)
axes[0].set_ylabel('Density')
f.suptitle('Relative frequency of goals by 5-minute intervals, final matchday', fontsize=15)
f.tight_layout()
f.savefig(I / 'gls_dist.png', dpi=100)
plt.close(f)

f, ax = plt.subplots(figsize=(10, 6))
for k, lab, col in ((1, 'Head-to-head', '#4d4d4d'), (0, 'Overall goal difference', '#999999')):
    z = DM[k].groupby('match_minute').suspense.mean().loc[:90]
    ax.plot(z.index, z, color=col, lw=2, label=lab)
    print('rule applied', lab, 'suspense by third of the match',
          [round(z.loc[a:b].mean(), 3) for a, b in ((0, 30), (31, 60), (61, 90))], 'min 0', round(z.loc[0], 3), 'min 90', round(z.loc[90], 3))
fin(f, ax, 'Suspense by minute under the rule applied', 'susp_rule.png', 'Rule')

for c, n in (('wc', 'World Cup'), ('eu', 'European Championship')):
    f, ax = plt.subplots(figsize=(10, 6))
    Z = {}
    for r, lab, col in (('uefa', 'Head-to-head', '#4d4d4d'), ('fifa', 'Overall goal difference', '#999999')):
        z = Z[r] = D[c, r, 'mbm'].groupby('match_minute').suspense.mean()
        ax.plot(z.index, z, color=col, lw=2, label=lab)
    fin(f, ax, f'Suspense by minute, same {n} groups under both rules', f'susp_minute_{c}.png', 'Rule')
    g = (Z['uefa'] - Z['fifa']).loc[:90].round(6)
    print(c, 'H2H minus GD by third', [round(g.loc[a:b].mean(), 3) for a, b in ((0, 30), (31, 60), (61, 90))],
          'min', g.min(), 'max', g.max())
    for r, rlab in (('uefa', 'head-to-head'), ('fifa', 'overall goal difference')):
        a = D[c, r, 'goals'].groupby(E.KEY).qual_count.mean()
        st = (a <= a.median()).rename('st')
        z = D[c, r, 'mbm'].join(st, on=E.KEY).groupby(['st', 'match_minute']).suspense.mean()
        f, ax = plt.subplots(figsize=(10, 6))
        for k, lab, col in ((True, 'Stable', '#4d4d4d'), (False, 'Volatile', '#999999')):
            ax.plot(z[k].index, z[k], color=col, lw=2, label=lab)
        fin(f, ax, f'Suspense by group type, {n} ({rlab} rule)', f'susp_traj_{c}_{"h2h" if r == "uefa" else "gd"}.png', 'Group type')
        print('  ', c, r, 'volatile minus stable', [(k, round(float(z[False][k] - z[True][k]), 2)) for k in (0, 50, 60, 90)],
              'max', max((round(float(z[False][k] - z[True][k]), 2), k) for k in range(0, 91)), 'stable', int(st.sum()), 'of', len(st))

# ---------------------------------------------------------------- numbers quoted in the text
for lab, p in (('GD', DG[0]), ('H2H', DG[1])):
    print('goals', lab, len(p), 'groups', p.groupby(['year', 'stage']).ngroups,
          {v: round(p[v].mean(), 3) for v in ('qual_changed', 'qual_count', 'suspense', 'elo1st')})
for lab, p in (('GD', DM[0]), ('H2H', DM[1])):
    print('minutes', lab, len(p), {v: round(p[v].mean(), 3) for v in ('qual_changed', 'qual_count', 'suspense')})
g = D['goals'][D['goals'].goal_minute > 0]
print('H2H split:', g.groupby(['wc', 'h2h_rule']).agg(n=('suspense', 'size'), susp=('suspense', 'mean'), chg=('qual_changed', 'mean')).round(3).to_dict('index'))
for c in ('wc', 'eu'):
    for r in E.RULES:
        x = D[c, r, 'goals']
        x = x[x.goal_minute > 0]
        print('same groups', c, r, len(x), 'changed', round(x.qual_changed.mean(), 3), 'suspense', round(x.suspense.mean(), 3))
for (v, l), p in P.items():
    print('paired', v, l, {c: {k: (round(p[c][k], 3) if isinstance(p[c][k], float) else p[c][k]) for k in
                                ('n', 'fifa', 'uefa', 'diff', 'lo', 'hi', 't', 'w', 'differ')} for c in ('wc', 'eu')},
          'welch', round(p['welch'], 3))
for k, b in B.items():
    print('robust', k, {c: [(round(b[l][c]['diff'], 3), round(b[l][c]['t'], 3)) for l in ('goals', 'mbm')] for c in ('wc', 'eu')})
for k, v in sorted(C.items()):
    print('corr', k, [round(x, 2) for x in (v[0][1], v[0][2], v[1][2])])
for k in sorted(Q):
    print('reg', k, tuple(round(x, 3) for x in Q[k][:3]), Q[k][3])
