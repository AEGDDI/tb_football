"""Every estimate of the paper from the current data (Python version of regression.do plus paired tests).

data(rev) reads the files, from the working tree (rev=None) or from a git commit.
"""
import io
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
BASE = '2e7ec8e'   # last commit with the originally recorded values
KEY = ['year', 'stage']
warnings.filterwarnings('ignore')


def read(f, rev=None):
    p = f'data/out/{f}.xlsx'
    if rev is None:
        return pd.read_excel(ROOT / p)
    return pd.read_excel(io.BytesIO(subprocess.check_output(['git', 'show', f'{rev}:{p}'], cwd=ROOT)))


def data(rev=None):
    D = {(c, r, l): read(f'wiki/men/{r}/{c}/{l}_{c}_{r}', rev) for c in ('wc', 'eu') for r in ('fifa', 'uefa') for l in ('goals', 'mbm')}
    D['goals'], D['mbm'] = read('goals_merged', rev), read('mbm_merged', rev)
    return D


def paired(D, v='suspense', level='goals'):
    out = {}
    for c in ('wc', 'eu'):
        f, u = (D[c, r, level].groupby(KEY)[v].mean() for r in ('fifa', 'uefa'))
        d = u - f
        nz = d[d.abs() > 1e-12].round(10)
        h = stats.t.ppf(.975, len(d) - 1) * d.std(ddof=1) / np.sqrt(len(d))
        out[c] = dict(n=len(d), fifa=f.mean(), uefa=u.mean(), diff=d.mean(), lo=d.mean() - h, hi=d.mean() + h,
                      t=stats.ttest_1samp(d, 0).pvalue,
                      w=stats.wilcoxon(nz).pvalue, differ=len(nz), up=int((nz < 0).sum()), d=d)
    out['welch'] = stats.ttest_ind(out['wc']['d'], out['eu']['d'], equal_var=False).pvalue
    return out


def regs(D):
    res = {}
    ml, gl = 'elo_favorite+elo_underdog', 'elo1st+elo2nd+elo3rd+elo4th'
    for lev, models in (('goals', (('M1', 'qual_changed', ml), ('M2', 'qual_changed', gl), ('M3', 'qual_count', gl),
                                   ('M4', 'suspense', ml), ('M5', 'suspense', gl))),
                        ('mbm', (('A', 'suspense', gl), ('B', 'qual_changed', gl)))):
        d = D[lev].copy()
        d['yc'] = d.year - 2000
        d['gid'] = pd.factorize(d.year.astype(str) + d.stage + d.fifa_rule.astype(str))[0]
        lo, hi = d.groupby('gid').elo4th.transform('first'), d.groupby('gid').elo1st.transform('first')
        d['ov'] = ((lo >= max(d[d.fifa_rule == k].elo4th.min() for k in (0, 1)))
                   & (hi <= min(d[d.fifa_rule == k].elo1st.max() for k in (0, 1)))).astype(int)
        g = d.groupby('gid').agg(dict(qual_count='max', third_qualify='max', ov='max', yc='first', year='first', fifa_rule='first',
                                      elo1st='first', elo2nd='first', elo3rd='first', elo4th='first')).reset_index()
        for n, y, x in models:
            b = g if n == 'M3' else d.dropna(subset=x.split('+'))
            for k, q, e in (('main', slice(None), ''), ('year', slice(None), '+yc'), ('two', b.third_qualify == 0, '+yc'),
                            ('three', b.third_qualify == 1, '+yc'), ('2pt', b.year <= 1992, '+yc'), ('3pt', b.year > 1992, '+yc'),
                            ('ov', b.ov == 1, '+yc')):
                z = b.loc[q]
                if n == 'M3':
                    r = smf.poisson(f'{y}~fifa_rule+{x}{e}', z).fit(disp=0, maxiter=300, cov_type='HC0')
                    c, s = r.params['fifa_rule'], r.bse['fifa_rule']
                    res[n, k] = (c, s, 2 * stats.norm.sf(abs(c / s)), len(z))
                else:
                    r = smf.logit(f'{y}~fifa_rule+{x}{e}', z).fit(disp=0, maxiter=300, cov_type='cluster', cov_kwds={'groups': z.gid})
                    a = r.get_margeff()
                    i = list(r.params.index).index('fifa_rule') - 1
                    res[n, k] = (a.margeff[i], a.margeff_se[i], a.pvalues[i], len(z))
    return res


def robustness(D):
    """Paired tests of suspense under other definitions and samples (UEFA minus FIFA, goal and minute level)."""
    sys.path.insert(0, str(ROOT / 'code/wiki'))
    import suspense_check as S
    import suspense_recheck as K

    def minutes(g, m, v):
        out = m[KEY + ['match_minute']].copy()
        out['v'] = 0
        for k, q in g.groupby(KEY):
            ix = m.index[(m.year == k[0]) & (m.stage == k[1])]
            q = q.sort_values('goal_minute', kind='stable')
            out.loc[ix, 'v'] = [q[q.goal_minute <= x][v].iloc[-1] for x in m.match_minute[ix]]
        return out

    def test(V, sample=lambda y: y > 0):
        res = {}
        for lev in ('goals', 'mbm'):
            E = {}
            for c in ('wc', 'eu'):
                for r in ('fifa', 'uefa'):
                    x = V[c, r, lev]
                    E[c, r, lev] = x[sample(x.year)].rename(columns={'v': 'suspense'})
            res[lev] = paired(E, 'suspense', lev)
        return res

    out = {}
    V = {}
    for c in ('wc', 'eu'):
        for r in ('fifa', 'uefa'):
            V[c, r, 'goals'] = D[c, r, 'goals'][KEY + ['goal_minute']].assign(v=D[c, r, 'goals'].suspense.values)
            V[c, r, 'mbm'] = D[c, r, 'mbm'][KEY + ['match_minute']].assign(v=D[c, r, 'mbm'].suspense.values)
    out['main'] = test(V)
    out['sample'] = test(V, lambda y: ~y.isin([1984, 1988, 1992, 1986, 1994, 1998]))
    for name in ('two', 'final'):
        W = {}
        for c in ('wc', 'eu'):
            for r in ('fifa', 'uefa'):
                g, _ = K.run(c, r, unplayed=name)
                g['v'] = g.v.astype(int)
                W[c, r, 'goals'] = g[KEY + ['goal_minute', 'v']]
                W[c, r, 'mbm'] = minutes(g, D[c, r, 'mbm'], 'v')
        out[name] = test(W)
    W = {}
    for c in ('wc', 'eu'):
        for r in ('fifa', 'uefa'):
            g = S.evaluate_all(c, r)
            g['v'] = g.susp_g.astype(int)
            W[c, r, 'goals'] = g[KEY + ['goal_minute', 'v']]
            W[c, r, 'mbm'] = minutes(g, D[c, r, 'mbm'], 'v')
    out['group'] = test(W)
    return out


def corr(D, comp, rule, level):
    """Group level: standard deviation of the four Elo ratings, average qualification count, average suspense."""
    m = D[level]
    e = m[m.fifa_rule == (comp == 'wc')].groupby(KEY)[['elo1st', 'elo2nd', 'elo3rd', 'elo4th']].first().std(axis=1, ddof=0)
    g = D[comp, rule, level].groupby(KEY)[['qual_count', 'suspense']].mean()
    return pd.concat([e.rename('elo'), g], axis=1).corr().values


if __name__ == '__main__':
    import pickle
    out = {}
    for rev in (BASE, None):
        D = data(rev)
        out[rev] = dict(P={(v, l): paired(D, v, l) for v in ('suspense', 'qual_count') for l in ('goals', 'mbm')}, Q=regs(D),
                        C={(c, r, l): corr(D, c, r, l) for c in ('wc', 'eu') for r in ('fifa', 'uefa') for l in ('goals', 'mbm')},
                        B=robustness(D) if rev is None else None)
    pickle.dump(out, open(sys.argv[1], 'wb'))
