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
        ('elo_favorite', r'Elo, favourite (\textit{elo\_fav})', 100),
        ('elo_underdog', r'Elo, underdog (\textit{elo\_und})', 100),
        ('elo1st', r'Elo, 1st in group (\textit{elo1st})', 100),
        ('elo2nd', r'Elo, 2nd (\textit{elo2nd})', 100),
        ('elo3rd', r'Elo, 3rd (\textit{elo3rd})', 100),
        ('elo4th', r'Elo, 4th in group (\textit{elo4th})', 100),
        ('year_c', 'Year trend', 1),
        ('_cons', 'Constant', 1))


def regtable(name, label, caption, models, heads, notes):
    """Panel A: every regressor, main and + year trend for each model; Panel B: robustness with year trend."""
    k = len(models)
    cols = 'l ' + ' '.join(['cc'] * k)
    span = ''.join(f'\\cmidrule(lr){{{2 + 2 * i}-{3 + 2 * i}}}' for i in range(k))
    L = [r'\begin{table}[H]', r'\centering', f'\\caption{{{caption}}}', f'\\label{{{label}}}', r'\begin{threeparttable}',
         r'\small' if k < 3 else r'\footnotesize', f'\\begin{{tabular}}{{{cols}}}', r'\toprule']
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
    L += [r'\midrule', f'\\multicolumn{{{2 * k + 1}}}{{l}}{{\\textit{{Panel B: Robustness, head-to-head rule only '
          f'(all specifications include year trend)}}}} {BS}[2pt]',
          ' & ' + ' & '.join(f'\\multicolumn{{2}}{{c}}{{{m if m[0] == "M" else "MBM-" + m}}}' for m in models) + ' ' + BS,
          span]
    for lab, s in ROB:
        a = [est(Q[m, s]) for m in models]
        L.append(f'{lab} & ' + ' & '.join(f'\\multicolumn{{2}}{{c}}{{{x[0]}}}' for x in a) + ' ' + BS)
        L.append(' & ' + ' & '.join(f'\\multicolumn{{2}}{{c}}{{{x[1]}}}' for x in a) + ' ' + BS)
    L += [r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}', r'\footnotesize', r'\item \textit{Notes:} ' + notes + ' ' + STARS,
          r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
    wr(name, L)


COMMON = (f'\\textit{{Head-to-head rule}} equals 1 for groups ranked by {H2H} results ({SAMPLE_H2H}) and 0 for groups '
          f'ranked by {GD} ({SAMPLE_GD}). ')
PANEL_B = ('Panel~B: groups in which two teams qualify or in which the third-placed team qualifies at that moment, groups '
           'whose Elo ratings lie within the range of both rules, the samples without the 2026 and without the 2006 World Cup, '
           'and the 2006 World Cup ranked by head-to-head, as in the regulations ratified in 2003. ')
ELO_NOTE = ('Elo effects are per 100 rating points; \\textit{elo1st} to \\textit{elo4th} are the ratings of the four teams of '
       'the group from the strongest to the weakest; the year trend is in years since 2000. ')
regtable('reg_grp.tex', 'tab:reg_grp', 'Effect of the head-to-head rule on qualification change and count', ('M1', 'M2', 'M3'),
         [('M1: Logit (AME)', 'M2: Logit (AME)', 'M3: Poisson (coef)'),
          (r'\textit{qual\_changed}', r'\textit{qual\_changed}', r'\textit{qual\_count}')],
         COMMON + ELO_NOTE + 'M1 and M2 are logit models of \\textit{qual\\_changed} estimated on the goals of the final matchday; '
         'coefficients are average marginal effects (AME). M3 is a Poisson model of the number of changes in the set of '
         'qualifying teams in a group (\\textit{qual\\_count}), one observation per group; coefficients are log-rate '
         'coefficients, with the constant (average marginal effects have none). M1 controls for the Elo ratings of the stronger (\\textit{elo\\_fav}) and weaker (\\textit{elo\\_und}) '
         'team in the match of the goal; M2 and M3 for the four group-level Elo ranks (\\textit{elo1st}--\\textit{elo4th}). '
         'Standard errors are clustered at the group (year~$\\times$~stage) level for M1--M2 and heteroskedasticity-robust '
         'for M3. ' + PANEL_B)
regtable('reg_susp.tex', 'tab:reg_susp', 'Effect of the head-to-head rule on suspense, goal-level logit (AME)', ('M4', 'M5'),
         [('M4: Match-level Elo', 'M5: Group-level Elo')],
         COMMON + ELO_NOTE + 'Logit models of the binary \\textit{suspense} indicator estimated on the goals of the final matchday; '
         'coefficients are average marginal effects (AME). Standard errors are clustered at the group '
         '(year~$\\times$~stage) level. ' + PANEL_B)
regtable('reg_mbm.tex', 'tab:reg_mbm', 'Minute-level logit models: effect of the head-to-head rule on suspense and qualification change',
         ('A', 'B'), [(r'MBM-A: \textit{suspense}', r'MBM-B: \textit{qual\_changed}')],
         COMMON + ELO_NOTE + 'Logit models estimated on the minute-by-minute dataset; coefficients are average marginal effects (AME). '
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
    if level == 'mbm':                            # the main outcome, one value per group
        G = R['G']
        cells = []
        for x in (G[G.h2h == 0].main, G[G.h2h == 1].main):
            cells += [f'{x.mean():.1f}', f'{x.std():.1f}', f'{x.min():.0f}', f'{x.max():.0f}']
        L.append(r'Minutes with suspense, per group & ' + ' & '.join(cells) + ' ' + BS)
    groups = [p.groupby(['year', 'stage']).ngroups for p in parts]
    L += [r'\midrule', f'Observations       & \\multicolumn{{4}}{{c}}{{{nobs(len(parts[0]))}}} & '
          f'\\multicolumn{{4}}{{c}}{{{nobs(len(parts[1]))}}} ' + BS,
          f'Groups             & \\multicolumn{{4}}{{c}}{{{groups[0]}}} & \\multicolumn{{4}}{{c}}{{{groups[1]}}} ' + BS,
          r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}', r'\footnotesize',
          r'\item \textit{Notes:} ' + unit + f' Overall goal difference: {SAMPLE_GD}. Head-to-head: {SAMPLE_H2H}. '
          r'\textit{Qual.\ changed} equals~1 when the set of qualifying teams changes with the (last) goal. '
          r'\textit{Qual.\ count} is the cumulative number of such changes within the group. \textit{Suspense} equals~1 '
          r'when one more goal would change the set of qualifying teams. '
          + (r'\textit{Elo (favourite)} and \textit{Elo (underdog)} are the Elo ratings of the stronger and weaker team in the '
             r'match of the goal. ' if level == 'goals' else '')
          + r'\textit{Elo 1st}--\textit{Elo 4th} are the Elo ratings of the four teams of the group, from highest to lowest.'
          + (r' \textit{Minutes with suspense, per group} is the number of minutes, from minute~1 to minute~90 of the final '
             r'matchday, in which \textit{suspense} equals~1; one value per group.' if level == 'mbm' else ''),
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
      r'of the variable over its observations under each rule: its goals at the goal level (groups without a goal on the final '
      r'matchday are left out) and its minutes at the minute level. Reported values are means of the group differences, '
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
      r'$p$-value of the paired t-test in parentheses and, in brackets, the number of groups (at the goal level, groups with at '
      r'least one goal on the final matchday) and the number of groups in '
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


# ---------------------------------------------------------------- main table: minutes with suspense per final matchday
def est2(x):
    """Estimate and standard error with two decimals (minutes)."""
    star = '^{***}' if x[2] < .01 else '^{**}' if x[2] < .05 else '^{*}' if x[2] < .1 else ''
    v = f'{x[0]:.2f}'
    return f'${v if v[0] == "-" else chr(92) + "phantom{-}" + v}{star}$', f'$({x[1]:.2f})$'


def minutes_table():
    """OLS of the minutes 1-90 of a group's final matchday with suspense = 1, under the rule the group applied."""
    from scipy import stats
    G, M = R['G'], R['M']
    gd, hh = G[G.h2h == 0].main, G[G.h2h == 1].main
    raw = (hh.mean() - gd.mean(), stats.ttest_ind(hh, gd, equal_var=False).pvalue)
    L = [r'\begin{table}[H]', r'\centering', r'\caption{Minutes with suspense on the final matchday (OLS)}',
         r'\label{tab:susp_minutes}', r'\begin{threeparttable}', r'\small', r'\begin{tabular}{l cc}', r'\toprule',
         r' & (1) & (2) ' + BS, r'\midrule', r'\multicolumn{3}{l}{\textit{Panel A: Main specifications}} ' + BS + '[2pt]']
    cols = [M['main', False], M['main', True]]
    for v, lab in (('h2h', 'Head-to-head rule'), ('e1', r'Elo, 1st in group (\textit{elo1st})'),
                   ('e2', r'Elo, 2nd (\textit{elo2nd})'), ('e3', r'Elo, 3rd (\textit{elo3rd})'),
                   ('e4', r'Elo, 4th in group (\textit{elo4th})'), ('yc', 'Year trend'),
                   ('Intercept', 'Constant')):
        a = [est2((c['params'][v], c['bse'][v], c['p'][v])) if v in c['params'] else ('', '') for c in cols]
        L.append(f'{lab} & ' + ' & '.join(x[0] for x in a) + ' ' + BS)
        L.append(' & ' + ' & '.join(x[1] for x in a) + ' ' + BS + '[2pt]')
    L.append('Groups & ' + ' & '.join(str(c['n']) for c in cols) + ' ' + BS)
    L.append(r'$R^2$ & ' + ' & '.join(f"{c['r2']:.3f}" for c in cols) + ' ' + BS)
    L += [r'\midrule', r'\multicolumn{3}{l}{\textit{Panel B: Robustness, head-to-head rule only}} ' + BS + '[2pt]',
          r' & Elo controls & $+$Year trend ' + BS]
    for k, lab in (('two', 'Unplayed groups: first two matches only'), ('final', 'Unplayed groups: final results'),
                   ('no26', 'Without World Cup 2026'), ('no06', 'Without World Cup 2006'),
                   ('alt06', 'World Cup 2006 as head-to-head'), ('ov', 'Elo common support')):
        a = [est2((M[k, t]['params']['h2h'], M[k, t]['bse']['h2h'], M[k, t]['p']['h2h'])) for t in (False, True)]
        L.append(f'{lab} & ' + ' & '.join(x[0] for x in a) + ' ' + BS)
        L.append(' & ' + ' & '.join(x[1] for x in a) + ' ' + BS)
    L += [r'\bottomrule', r'\end{tabular}', r'\begin{tablenotes}', r'\footnotesize',
          r'\item \textit{Notes:} The dependent variable is the number of minutes, from minute 1 to minute 90 of the '
          r'final matchday, in which \textit{suspense} equals 1 under the rule the group applied (both matches of a group '
          f'are played at the same time); one observation per group. ' + COMMON + 'On average, groups have '
          f'{gd.mean():.1f} such minutes under {GD} and {hh.mean():.1f} under {H2H} (raw difference '
          f'{raw[0]:+.1f}, Welch test $p = {f3(raw[1])}$). ' + ELO_NOTE +
          'Heteroskedasticity-robust standard errors. Panel~B: groups whose final matchday is still to be played enter '
          'the ranking of third-placed teams with their first two matches only, or with their final results, instead of '
          '0--0; the samples without the 2026 and without the 2006 World Cup; the 2006 World Cup ranked by head-to-head, '
          'as in the regulations ratified in 2003; groups whose Elo ratings lie within the range of both rules. ' + STARS,
          r'\end{tablenotes}', r'\end{threeparttable}', r'\end{table}']
    wr('susp_minutes.tex', L)
    print('minutes means GD', round(gd.mean(), 2), 'H2H', round(hh.mean(), 2), 'raw', round(raw[0], 2), 'p', round(raw[1], 3))
    for k in sorted(M):
        x = M[k]
        print('minutes', k, round(x['params']['h2h'], 2), round(x['bse']['h2h'], 2), round(x['p']['h2h'], 3), x['n'],
              {v: (round(x['params'][v], 2), round(x['p'][v], 3)) for v in x['params'] if v != 'h2h'})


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
for k, b in ((k, b) for k, b in B.items() if not k.startswith('_')):
    print('robust', k, {c: [(round(b[l][c]['diff'], 3), round(b[l][c]['t'], 3)) for l in ('goals', 'mbm')] for c in ('wc', 'eu')})
for k, v in sorted(C.items()):
    print('corr', k, [round(x, 2) for x in (v[0][1], v[0][2], v[1][2])])
for k in sorted(Q):
    print('reg', k, tuple(round(x, 3) for x in Q[k][:3]), Q[k][3])
