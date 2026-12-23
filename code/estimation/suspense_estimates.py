"""Every estimate of the paper from the current data: paired tests, a Python copy of regression.do, robustness of
the paired tests, correlations.

python suspense_estimates.py estimates.pkl

Sample: tournaments with three points for a win, World Cup 1994-2026 and European Championship 1996-2024.
D[comp, rule, level] holds every group of a competition ranked under one rule ('fifa' = overall goal difference,
'uefa' = head-to-head), at goal or minute level; the paired tests compare the two rules on the same groups.
D['goals'] and D['mbm'] are the analysis files: each group under the rule it applied (h2h_rule).
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
KEY = ['year', 'stage']
FIRST = 1994
RULES = ('fifa', 'uefa')
warnings.filterwarnings('ignore')
sys.path.insert(0, str(ROOT / 'code/wiki'))


def read(f):
    return pd.read_excel(ROOT / f'data/out/{f}.xlsx')


def data():
    D = {}
    for c in ('wc', 'eu'):
        for r in RULES:
            for l in ('goals', 'mbm'):
                d = read(f'wiki/men/{r}/{c}/{l}_{c}_{r}')
                d = d[d.year >= FIRST]
                if c == 'wc':
                    d = pd.concat([d, read(f'wiki/men/{r}/wc/{l}_wc2026_{r}')], ignore_index=True)
                D[c, r, l] = d.reset_index(drop=True)
    D['goals'], D['mbm'] = read('goals_analysis'), read('mbm_analysis')
    return D


def goals_only(d, level):
    """Goal level: the goals of the final matchday, without the kick-off row of each group."""
    return d[d.goal_minute > 0] if level == 'goals' else d


def paired(D, v='suspense', level='goals'):
    """Head-to-head minus overall goal difference, group means, same groups. At the goal level the mean is over the
    goals, so groups without a goal on the final matchday are left out."""
    out = {}
    for c in ('wc', 'eu'):
        f, u = (goals_only(D[c, r, level], level).groupby(KEY)[v].mean() for r in RULES)
        d = u - f
        nz = d[d.abs() > 1e-12].round(10)
        h = stats.t.ppf(.975, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d))
        out[c] = dict(n=len(d), fifa=f.mean(), uefa=u.mean(), diff=d.mean(), lo=d.mean() - h, hi=d.mean() + h,
                      t=stats.ttest_1samp(d, 0).pvalue,
                      w=stats.wilcoxon(nz).pvalue if len(nz) else np.nan, differ=len(nz), up=int((nz < 0).sum()), d=d)
    out['welch'] = stats.ttest_ind(out['wc']['d'], out['eu']['d'], equal_var=False).pvalue
    return out


SPECS = (('main', None, ''), ('year', None, '+yc'), ('two', 'third_qualify == 0', '+yc'),
         ('three', 'third_qualify == 1', '+yc'), ('ov', 'ov == 1', '+yc'), ('no26', 'year < 2026', '+yc'),
         ('no06', 'year != 2006', '+yc'), ('alt06', None, '+yc'))   # alt06: 2006 World Cup ranked by head-to-head


def regs(D):
    """Python copy of regression.do (logit AME with group-clustered errors; Poisson with robust errors)."""
    res = {}
    ml, gl = 'elo_favorite+elo_underdog', 'elo1st+elo2nd+elo3rd+elo4th'
    for lev, models in (('goals', (('M1', 'qual_changed', ml), ('M2', 'qual_changed', gl), ('M3', 'qual_count', gl),
                                   ('M4', 'suspense', ml), ('M5', 'suspense', gl))),
                        ('mbm', (('A', 'suspense', gl), ('B', 'qual_changed', gl)))):
        d = D[lev].copy()
        d['yc'] = d.year - 2000
        d['gid'] = pd.factorize(d.year.astype(str) + d.stage + d.wc.astype(str))[0]
        lo, hi = d.groupby('gid').elo4th.transform('first'), d.groupby('gid').elo1st.transform('first')
        d['ov'] = ((lo >= max(d[d.h2h_rule == k].elo4th.min() for k in (0, 1)))
                   & (hi <= min(d[d.h2h_rule == k].elo1st.max() for k in (0, 1)))).astype(int)
        g = d.groupby('gid').agg(dict(qual_count='max', qual_count06='max', third_qualify='max', ov='max', yc='first',
                                      year='first', h2h_rule='first', h2h_rule06='first', elo1st='first',
                                      elo2nd='first', elo3rd='first', elo4th='first')).reset_index()
        if lev == 'goals':
            d = d[d.goal_minute > 0]
        for n, y, x in models:
            b = g if n == 'M3' else d
            for k, cond, e in SPECS:
                z = b.query(cond) if cond else b
                if k == 'alt06':
                    z = z.assign(**{y: z[y + '06'], 'h2h_rule': z.h2h_rule06})
                if n == 'M3':
                    r = smf.poisson(f'{y}~h2h_rule+{x}{e}', z).fit(disp=0, maxiter=300, cov_type='HC1')
                    c, s = r.params['h2h_rule'], r.bse['h2h_rule']
                    res[n, k] = (c, s, 2 * stats.norm.sf(abs(c / s)), len(z))
                else:
                    r = smf.logit(f'{y}~h2h_rule+{x}{e}', z).fit(disp=0, maxiter=300, cov_type='cluster',
                                                                 cov_kwds={'groups': z.gid})
                    a = r.get_margeff()
                    i = list(r.params.index).index('h2h_rule') - 1
                    res[n, k] = (a.margeff[i], a.margeff_se[i], a.pvalues[i], len(z))
    return res


def minutes(g, m, v):
    """Minute rows take the value of the last goal row up to that minute."""
    out = m[KEY + ['match_minute']].copy()
    out['v'] = 0
    for k, q in g.groupby(KEY):
        ix = m.index[(m.year == k[0]) & (m.stage == k[1])]
        q = q.sort_values('goal_minute', kind='stable')
        out.loc[ix, 'v'] = [q[q.goal_minute <= x][v].iloc[-1] for x in m.match_minute[ix]]
    return out


def robustness(D):
    """Paired tests of suspense under other definitions and samples (goal and minute level)."""
    import suspense_check as S
    import suspense_recheck as K
    import wc2026 as W
    G26, elo26 = W.load()

    def test(V, keep=lambda d: d.year > 0):
        res = {}
        for lev in ('goals', 'mbm'):
            E = {(c, r, lev): V[c, r, lev][keep(V[c, r, lev])].rename(columns={'v': 'suspense'})
                 for c in ('wc', 'eu') for r in RULES}
            res[lev] = paired(E, 'suspense', lev)
        return res

    def variant(goals_of):
        """goals_of(comp, rule) -> goal rows (1994-2022 or 1996-2024) with the value in column v."""
        V = {}
        for c in ('wc', 'eu'):
            for r in RULES:
                g = goals_of(c, r)
                g = g[g.year >= FIRST][KEY + ['goal_minute', 'v']]
                if c == 'wc':
                    g26 = goals_of('2026', r)
                    g = pd.concat([g, g26[KEY + ['goal_minute', 'v']]], ignore_index=True)
                V[c, r, 'goals'] = g.reset_index(drop=True)
                V[c, r, 'mbm'] = minutes(V[c, r, 'goals'], D[c, r, 'mbm'], 'v')
        return V

    out = {}
    V = {}
    for c in ('wc', 'eu'):
        for r in RULES:
            for l, col in (('goals', 'goal_minute'), ('mbm', 'match_minute')):
                V[c, r, l] = D[c, r, l][KEY + [col]].assign(v=D[c, r, l].suspense.values)
    out['main'] = test(V)
    out['sample'] = test(V, lambda d: ~d.year.isin([1994, 1998]))
    out['_mbm'] = {}
    for name in ('two', 'final'):
        def goals_of(c, r, name=name):
            if c == '2026':
                return W.build(G26, elo26, r, unplayed=name).rename(columns={'suspense': 'v'})
            g, _ = K.run(c, r, unplayed=name)
            return g.assign(v=g.v.astype(int))
        Vn = variant(goals_of)
        out['_mbm'][name] = {c: Vn[c] for c in Vn if c[2] == 'mbm'}   # minute values, for group_minutes()
        out[name] = test(Vn)

    def goals_group(c, r):
        if c == '2026':
            return W.build(G26, elo26, r, group_only=True).rename(columns={'suspense': 'v'})
        g = S.evaluate_all(c, r)
        return g.assign(v=g.susp_g.astype(int))
    out['group'] = test(variant(goals_group))
    return out


def corr(D, comp, rule, level):
    """Group level: standard deviation of the four Elo ratings, average qualification count, average suspense."""
    m = D[level]
    e = m[m.wc == (comp == 'wc')].groupby(KEY)[['elo1st', 'elo2nd', 'elo3rd', 'elo4th']].first().std(axis=1, ddof=0)
    g = goals_only(D[comp, rule, level], level).groupby(KEY)[['qual_count', 'suspense']].mean()
    return pd.concat([e.rename('elo'), g], axis=1).corr().values


def group_minutes(D, B):
    """One row per group: minutes 1-90 of the final matchday with suspense = 1, under the rule the group applied.
    main: unplayed groups at 0-0; two: unplayed groups with their first two matches only; final: with their final
    results; main06: the 2006 World Cup ranked by head-to-head. With the Elo ratings, the year and the samples."""
    m = D['mbm'][(D['mbm'].match_minute >= 1) & (D['mbm'].match_minute <= 90)]
    g = m.groupby(KEY + ['wc']).agg(
        main=('suspense', 'sum'), main06=('suspense06', 'sum'), n=('suspense', 'size'), h2h=('h2h_rule', 'first'),
        h2h06=('h2h_rule06', 'first'), e1=('elo1st', 'first'), e2=('elo2nd', 'first'), e3=('elo3rd', 'first'),
        e4=('elo4th', 'first'), third=('third_qualify', 'max')).reset_index()
    assert (g.n == 90).all()
    for name, V in B['_mbm'].items():
        parts = []
        for c in ('wc', 'eu'):
            for r in RULES:
                x = V[c, r, 'mbm']
                x = x[(x.match_minute >= 1) & (x.match_minute <= 90)].groupby(KEY).v.sum().rename(name).reset_index()
                x['wc'], x['rule'] = int(c == 'wc'), r
                parts.append(x)
        x = pd.concat(parts)
        applied = lambda d: (d.wc == 0) & (d.rule == 'uefa') | (d.wc == 1) & ((d.year == 2026) == (d.rule == 'uefa'))
        g = g.merge(x[applied(x)].drop(columns='rule'), on=KEY + ['wc'], how='left')
    g['yc'] = g.year - 2000
    lo, hi = (max(g[g.h2h == k].e4.min() for k in (0, 1)), min(g[g.h2h == k].e1.max() for k in (0, 1)))
    g['ov'] = ((g.e4 >= lo) & (g.e1 <= hi)).astype(int)
    assert g[['two', 'final']].notna().all().all()
    return g


MIN_SPECS = (('main', 'main', 'h2h', None), ('two', 'two', 'h2h', None), ('final', 'final', 'h2h', None),
             ('no26', 'main', 'h2h', 'year < 2026'), ('no06', 'main', 'h2h', 'year != 2006'),
             ('alt06', 'main06', 'h2h06', None), ('ov', 'main', 'h2h', 'ov == 1'))


def minutes_regs(g):
    """OLS of the suspense minutes of a group on the rule, with the four Elo ratings (per 100 points) and without or
    with a year trend; heteroskedasticity-robust (HC1) standard errors. {(spec, trend): fitted result}."""
    out = {}
    d = g.assign(**{f'e{i}': g[f'e{i}'] / 100 for i in range(1, 5)})
    for k, y, h, cond in MIN_SPECS:
        z = d.query(cond) if cond else d
        for t in ('', ' + yc'):
            r = smf.ols(f'{y} ~ {h} + e1 + e2 + e3 + e4{t}', z).fit(cov_type='HC1')
            out[k, bool(t)] = dict(params=r.params.rename({h: 'h2h'}).to_dict(), bse=r.bse.rename({h: 'h2h'}).to_dict(),
                                   p=r.pvalues.rename({h: 'h2h'}).to_dict(), n=int(r.nobs), r2=r.rsquared)
    return out


if __name__ == '__main__':
    import pickle
    D = data()
    out = dict(P={(v, l): paired(D, v, l) for v in ('suspense', 'qual_count') for l in ('goals', 'mbm')}, Q=regs(D),
               C={(c, r, l): corr(D, c, r, l) for c in ('wc', 'eu') for r in RULES for l in ('goals', 'mbm')},
               B=robustness(D))
    out['G'] = group_minutes(D, out['B'])
    out['M'] = minutes_regs(out['G'])
    pickle.dump({None: out}, open(sys.argv[1], 'wb'))
