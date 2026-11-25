"""Read the FIFA_rule estimates of regression.log (Stata) in the format of suspense_estimates.regs()."""
import re
from pathlib import Path

LOG = Path(__file__).with_name('regression.log')
SAMPLE = {'third_qualify == 0': 'two', 'third_qualify == 1': 'three', 'year <= 1992': '2pt', 'year > 1992': '3pt', 'elo_overlap == 1': 'ov'}


def regs():
    t = re.sub(r'\n> ', '', LOG.read_text(encoding='utf8', errors='replace'))
    out, cmd, n, mbm = {}, None, None, False
    for line in t.split('\n'):
        mbm = mbm or 'mbm_merged' in line
        m = re.match(r'\. (logit|poisson) (\w+) fifa_rule (.*?)(?: if (.*?))?, vce', line)
        if m:
            cmd, n, k = m.groups(), None, 0
        m = re.search(r'Number of obs\s*=\s*([\d,]+)', line)
        if m and cmd and n is None:
            n = int(m[1].replace(',', ''))
        m = re.match(r'\s*fifa_rule \|\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)', line)
        if not m or not cmd:
            continue
        k += 1
        kind, y, x, cond = cmd
        if kind == 'logit' and k == 1:      # coefficient; the marginal effect comes second
            continue
        if kind == 'poisson':
            model = 'M3'
        elif mbm:
            model = {'suspense': 'A', 'qual_changed': 'B'}[y]
        else:
            model = {'qual_changed': ('M1', 'M2'), 'suspense': ('M4', 'M5')}[y]['elo1st' in x]
        key = (model, SAMPLE[cond] if cond else 'year' if 'year_c' in x else 'main')
        assert key not in out, key
        out[key] = (float(m[1]), float(m[2]), float(m[4]), n)
    assert len(out) == 49, len(out)
    return out


if __name__ == '__main__':
    for k, v in regs().items():
        print(k, v)
