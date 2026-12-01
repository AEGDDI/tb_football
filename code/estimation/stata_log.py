"""Read the h2h_rule estimates of regression.log (Stata).

regs() returns {(model, spec): (estimate, standard error, p-value, observations)}:
model M1-M5 (goal level), A and B (minute level); spec main, year, two, three, ov, no26, no06, alt06.
Logit: the average marginal effect of h2h_rule; Poisson (M3): its coefficient.
Each estimation follows a line "@@ <outcome> | <controls> | <spec>" written by regression.do.
"""
import re
from pathlib import Path

LOG = Path(__file__).with_name('regression.log')
SPECS = ('main', 'year', 'two', 'three', 'ov', 'no26', 'no06', 'alt06')


def regs():
    t = re.sub(r'\n> ', '', LOG.read_text(encoding='utf8', errors='replace'))
    out, key, n, k, mbm = {}, None, None, 0, False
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
            key, n, k = (model, spec), None, 0
            continue
        m = re.search(r'Number of obs\s*=\s*([\d,]+)', line)
        if m and key and n is None:
            n = int(m[1].replace(',', ''))
        m = re.match(r'\s*h2h_rule \|\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)', line)
        if not m or not key:
            continue
        k += 1
        if key[0] != 'M3' and k == 1:      # logit: the coefficient comes first, the marginal effect second
            continue
        assert key not in out, key
        out[key] = (float(m[1]), float(m[2]), float(m[4]), n)
        key = None
    assert len(out) == 56 and {s for _, s in out} == set(SPECS), len(out)
    return out


if __name__ == '__main__':
    R = regs()
    for mod in ('M1', 'M2', 'M3', 'M4', 'M5', 'A', 'B'):
        print(mod, '  '.join(f'{s} {R[mod, s][0]:+.3f} ({R[mod, s][1]:.3f}) p={R[mod, s][2]:.3f} n={R[mod, s][3]}'
                             for s in SPECS))
