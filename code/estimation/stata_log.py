"""Read the estimates of regression.log (Stata).

regs() returns {(model, spec): (estimate, standard error, p-value, observations)} for h2h_rule:
model M1-M5 (goal level), A and B (minute level); spec main, year, two, three, ov, no26, no06, alt06.
Logit: the average marginal effect of h2h_rule; Poisson (M3): its coefficient.
full() returns {(model, spec): dict(vars={variable: (estimate, se, p)}, n=..., r2=pseudo R2)} with every regressor:
average marginal effects for logit (no constant), coefficients for Poisson (with _cons).
Each estimation follows a line "@@ <outcome> | <controls> | <spec>" written by regression.do.
"""
import re
from pathlib import Path

LOG = Path(__file__).with_name('regression.log')
SPECS = ('main', 'year', 'two', 'three', 'ov', 'no26', 'no06', 'alt06')
ROW = re.compile(r'\s*(\w+) \|\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)')


def full():
    t = re.sub(r'\n> ', '', LOG.read_text(encoding='utf8', errors='replace'))
    out, key, cur, block, mbm = {}, None, None, 0, False
    for line in t.split('\n'):
        if line.startswith('@@ minute-by-minute'):
            mbm = True
            continue
        m = re.match(r'@@ (\w+) \| (.*?) \| (\w+)\s*$', line)
        if m:
            y, x, spec = m.groups()
            if y == 'qual_count':
                model = 'M3'
            elif mbm:
                model = {'suspense': 'A', 'qual_changed': 'B'}[y]
            else:
                model = {'qual_changed': ('M1', 'M2'), 'suspense': ('M4', 'M5')}[y]['elo1st' in x]
            key, block = (model, spec), 0
            assert key not in out, key
            cur = out[key] = dict(vars={}, n=None, r2=None)
            continue
        if cur is None:
            continue
        m = re.search(r'Number of obs\s*=\s*([\d,]+)', line)
        if m and cur['n'] is None:
            cur['n'] = int(m[1].replace(',', ''))
        m = re.search(r'Pseudo R2\s*=\s*([\d.]+)', line)
        if m and cur['r2'] is None:
            cur['r2'] = float(m[1])
        if re.match(r'\s*-+\+-+', line):           # header rule of a coefficient table
            block += 1
            continue
        m = ROW.match(line)
        # logit: block 1 holds the coefficients, block 2 the marginal effects; Poisson: block 1 the coefficients
        wanted = 1 if key[0] == 'M3' else 2
        if m and block == wanted and m[1] != 'Iteration':
            cur['vars'][m[1]] = (float(m[2]), float(m[3]), float(m[5]))
    assert len(out) == 56 and {s for _, s in out} == set(SPECS), len(out)
    assert all('h2h_rule' in v['vars'] for v in out.values())
    return out


def regs():
    return {k: (*v['vars']['h2h_rule'], v['n']) for k, v in full().items()}


if __name__ == '__main__':
    R = regs()
    for mod in ('M1', 'M2', 'M3', 'M4', 'M5', 'A', 'B'):
        print(mod, '  '.join(f'{s} {R[mod, s][0]:+.3f} ({R[mod, s][1]:.3f}) p={R[mod, s][2]:.3f} n={R[mod, s][3]}'
                             for s in SPECS))
    F = full()
    for k in (('M5', 'year'), ('M3', 'main'), ('A', 'main')):
        print(k, F[k])
