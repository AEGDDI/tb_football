"""Bring the Word version of the paper up to date with paper/main.tex.

python code/word_sync.py <git revision of main.tex already in the Word file> [input.docx] [output.docx]
(default input and output: the latest paper/tb_football_*.docx)

Paragraphs that changed in main.tex since that revision are replaced or inserted in the Word file, which keeps
its formatting. Tables written by make_tables.py are rebuilt from paper/tables when they changed.
"""
import copy
import difflib
import re
import subprocess
import sys
from pathlib import Path

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[1]
REV = sys.argv[1]
SRC = Path(sys.argv[2]) if len(sys.argv) > 2 else sorted((ROOT / 'paper').glob('tb_football_*.docx'))[-1]
OUT = Path(sys.argv[3]) if len(sys.argv) > 3 else SRC
REF = {'sec:results': '5', 'tab:tests_diff': '3', 'tab:reg_grp': '4', 'tab:reg_susp': '5', 'tab:reg_mbm': '6', 'tab:desc_stats_goals': '1',
       'tab:desc_stats_mbm': '2', 'fig:susp_minute_wc': '2', 'fig:susp_minute_eu': '3', 'fig:gls_dist': '1', 'app:wc_trajectories': 'A.3',
       'app:euro_trajectories': 'A.4', 'tab:robust_susp': 'A1', 'tab:corr_eu': 'A2', 'tab:corr_eu_mbm': 'A3', 'tab:corr_wc': 'A4',
       'tab:corr_wc_mbm': 'A5', 'fig:susp_traj_wc_fifa': 'A1', 'fig:susp_traj_wc_uefa': 'A2', 'fig:susp_traj_eu_uefa': 'A3',
       'fig:susp_traj_eu_fifa': 'A4', 'sec:suspense-criteria': 'A.1'}
CITE = {'csato2023avoid': ('Csató', '2023'), 'csato2026match': ('Csató & Gyimesi', '2026'), 'berker2014tie': ('Berker', '2014'),
        'fifa2022regulations': ('FIFA', '2022b'), 'uefa2003euro96': ('UEFA', '2003'), 'uefa2005regulations': ('UEFA', '2005'),
        'uefa2022regulations': ('UEFA', '2022')}


def cite(m):
    kind, opt, keys = m.group(1), m.group(2), m.group(3).replace(' ', '').split(',')
    a = [CITE[k] for k in keys]
    if kind == 'citet':
        return '; '.join(f'{x} ({y})' for x, y in a)
    out, last = [], None
    for x, y in a:
        out.append(y if x == last else f'{x}, {y}')
        last = x
    pre = 'e.g., ' if opt and 'e.g.' in opt else ''
    return '(' + pre + ', '.join(out) + ')'


def runs(t):
    """LaTeX paragraph -> [(text, italic, bold)]"""
    t = re.sub(r'\\(citet|citep)(\[[^]]*\]\[[^]]*\])?\{([^}]*)\}', cite, t)
    t = re.sub(r'\\ref\{([^}]*)\}', lambda m: REF[m[1]], t)
    t = re.sub(r'\\textbf\{([^}]*)\}', '\x03\\1\x04', t)
    t = re.sub(r'\\(?:textit|emph)\{([^}]*)\}', '\x01\\1\x02', t)
    t = re.sub(r'\\texttt\{([^}]*)\}', r'\1', t)
    t = re.sub(r'\$([^$]*)\$', lambda m: m[1].replace(r'\le', '≤').replace(r'\ ', ' ').replace('\\', '').replace('-', '−'), t)
    t = t.replace(r'\%', '%').replace(r'\_', '_').replace('~', '\xa0').replace('{,}', ',').replace('\\ ', ' ')
    t = t.replace('--', '–').replace("``", '“').replace("''", '”').replace("'", '’')
    assert '\\' not in t and '{' not in t, t
    out, it, bf, cur = [], False, False, ''
    for ch in t:
        if ch in '\x01\x02\x03\x04':
            if cur:
                out.append((cur, it, bf))
            cur = ''
            it = {'\x01': True, '\x02': False}.get(ch, it)
            bf = {'\x03': True, '\x04': False}.get(ch, bf)
        else:
            cur += ch
    if cur:
        out.append((cur, it, bf))
    return out


def text(p):
    return ''.join(x.text or '' for x in p.iter(qn('w:t'), qn('m:t')))


def norm(t):
    return re.sub(r'[^a-z0-9]', '', t.lower())


def fill(p, rs, like=None, heading=False):
    src = like if like is not None else p
    rpr = None
    for r in src.iter(qn('w:r')):
        k = r.find(qn('w:rPr'))
        if k is not None and (heading or (k.find(qn('w:i')) is None and k.find(qn('w:b')) is None)):
            rpr = copy.deepcopy(k)
            break
    for k in list(p):
        if k.tag != qn('w:pPr'):
            p.remove(k)
    for x, it, bf in rs:
        r = OxmlElement('w:r')
        pr = copy.deepcopy(rpr) if rpr is not None else OxmlElement('w:rPr')
        if it:
            pr.append(OxmlElement('w:i'))
        if bf:
            pr.append(OxmlElement('w:b'))
        r.append(pr)
        e = OxmlElement('w:t')
        e.text = x
        e.set(qn('xml:space'), 'preserve')
        r.append(e)
        p.append(r)


def new_par(after, like, rs, heading=False):
    e = copy.deepcopy(like)
    for bm in list(e.iter(qn('w:bookmarkStart'), qn('w:bookmarkEnd'))):
        bm.getparent().remove(bm)
    after.addnext(e)
    fill(e, rs, like, heading)
    return e


def similar(start, heading, d):
    """nearest paragraph before `start` (included) that is a heading 4 or a normal text paragraph"""
    e = start
    while e is not None:
        if e.tag == qn('w:p') and text(e).strip():
            name = Paragraph(e, d).style.name
            ppr = e.find(qn('w:pPr'))
            small = ppr is not None and ppr.find(qn('w:rPr')) is not None and ppr.find(qn('w:rPr')).find(qn('w:sz')) is not None
            if heading and name == 'Heading 4':
                return e
            if not heading and name in ('Body Text', 'First Paragraph') and not small and not text(e).startswith('Note'):
                return e
        e = e.getprevious()
    raise AssertionError('no template paragraph')


# ---------- tables
def cells_of(line):
    out = []
    for c in line.split('&'):
        c = c.strip()
        m = re.fullmatch(r'\\multicolumn\{(\d+)\}\{\w\}\{(.*)\}(.*)', c, re.S)
        span = 1
        if m:
            span, c = int(m[1]), (m[2] + m[3]).strip()
        c = re.sub(r'\\\\(\[\d+pt\])?\s*$', '', c).strip()
        c = c.replace(r'\phantom{-}', '').replace(r'$-$', '−')
        out.append((runs(c) if c else [], span))
    return out


def parse(tex):
    body = tex[tex.index(r'\toprule'):tex.index(r'\bottomrule')]
    rows, rule = [], []
    for line in body.split('\n'):
        line = line.strip()
        if not line or line == r'\toprule':
            continue
        if line.startswith(r'\midrule') or line.startswith(r'\cmidrule'):
            if rows:
                rule[-1] = True
            continue
        rows.append(cells_of(line))
        rule.append(False)
    note = re.search(r'\\item (.*?)\n\\end\{tablenotes\}', tex, re.S)[1].strip()
    cap = re.search(r'\\caption\{(.*)\}', tex)[1]
    return rows, rule, note, cap


def build_table(template, rows, rule, first_width):
    tbl = copy.deepcopy(template._tbl)
    for tr in tbl.findall(qn('w:tr')):
        tbl.remove(tr)
    n = sum(s for _, s in rows[0])
    grid = tbl.find(qn('w:tblGrid'))
    for g in list(grid):
        grid.remove(g)
    widths = [first_width] + [(5000 - first_width) // (n - 1)] * (n - 1)
    for w in widths:
        g = OxmlElement('w:gridCol')
        g.set(qn('w:w'), str(int(w * 9466 / 5000)))
        grid.append(g)
    ppr = copy.deepcopy(template.rows[2]._tr.find(qn('w:tc')).find(qn('w:p')).find(qn('w:pPr')))
    for k, (row, under) in enumerate(zip(rows, rule)):
        tr = OxmlElement('w:tr')
        col = 0
        for c, span in row:
            tc = OxmlElement('w:tc')
            tcpr = OxmlElement('w:tcPr')
            w = OxmlElement('w:tcW')
            w.set(qn('w:w'), str(sum(widths[col:col + span])))
            w.set(qn('w:type'), 'pct')
            tcpr.append(w)
            if span > 1:
                gs = OxmlElement('w:gridSpan')
                gs.set(qn('w:val'), str(span))
                tcpr.append(gs)
            borders = []
            if k == 0:
                borders.append('top')
            if under or k == len(rows) - 1:
                borders.append('bottom')
            if borders:
                b = OxmlElement('w:tcBorders')
                for side in borders:
                    e = OxmlElement('w:' + side)
                    for a, v in (('val', 'single'), ('sz', '4'), ('space', '0'), ('color', '000000')):
                        e.set(qn('w:' + a), v)
                    b.append(e)
                tcpr.append(b)
            tc.append(tcpr)
            p = OxmlElement('w:p')
            pp = copy.deepcopy(ppr)
            jc = pp.find(qn('w:jc'))
            jc.set(qn('w:val'), 'left' if col == 0 else 'center')
            p.append(pp)
            for x, it, bf in c:
                r = OxmlElement('w:r')
                pr = OxmlElement('w:rPr')
                for tag, on in (('w:b', bf), ('w:i', it)):
                    if on:
                        pr.append(OxmlElement(tag))
                for tag in ('w:sz', 'w:szCs'):
                    e = OxmlElement(tag)
                    e.set(qn('w:val'), '20')
                    pr.append(e)
                r.append(pr)
                e = OxmlElement('w:t')
                e.text = x
                e.set(qn('xml:space'), 'preserve')
                r.append(e)
                p.append(r)
            tc.append(p)
            tr.append(tc)
            col += span
        tbl.append(tr)
    return tbl


def note_runs(note):
    rs = runs(note)
    return [(x.replace('Note:', '').strip() + ' ' if i == 0 and it else x, it, bf) for i, (x, it, bf) in enumerate(rs)]


def put_note(par, note):
    rs = runs(note)
    fill(par, rs)
    for r in par.iter(qn('w:r')):
        pr = r.find(qn('w:rPr'))
        for tag in ('w:sz', 'w:szCs'):
            e = pr.find(qn(tag))
            if e is None:
                e = OxmlElement(tag)
                pr.append(e)
            e.set(qn('w:val'), '18')


def main():
    d = docx.Document(SRC)
    body = d.element.body
    show = lambda f: subprocess.check_output(['git', 'show', f'{REV}:{f}'], cwd=ROOT).decode('utf8').replace('\r\n', '\n')
    try:
        old = show('paper/main.tex')
    except subprocess.CalledProcessError:
        old = show('paper/tb_football/main.tex')
    new = (ROOT / 'paper/main.tex').read_text(encoding='utf8').replace('\r\n', '\n')

    def split(s):
        out = []
        for x in s.split('\n'):
            m = re.match(r'\\paragraph\{([^}]*)\}\s*(.*)', x)
            if m:
                out.append('##' + m[1])
                if m[2]:
                    out.append(m[2])
            else:
                out.append(x)
        return out
    o, n = split(old), split(new)
    pars = [e for e in body if e.tag == qn('w:p')]

    def locate(tex):
        if tex.startswith('##'):
            key = norm(tex[2:])
        else:
            key = norm(''.join(x for x, _, _ in runs(tex)))
        best = max(pars, key=lambda p: difflib.SequenceMatcher(None, norm(text(p))[:1200], key[:1200], autojunk=False).quick_ratio()
                   if abs(len(norm(text(p))) - len(key)) < 150 else 0)
        q = difflib.SequenceMatcher(None, norm(text(best)), key, autojunk=False).ratio()
        assert q > .85, (q, tex[:80], text(best)[:80])
        return best

    log = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, o, n, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        olds = [x for x in o[i1:i2] if x.strip()]
        news = [x for x in n[j1:j2] if x.strip()]
        anchor = None
        k = i1 - 1
        while anchor is None and k >= 0:
            if o[k].strip() and not o[k].startswith('\\'):
                anchor = locate(o[k])
            elif o[k].startswith(r'\input'):
                anchor = 'input:' + o[k]
            k -= 1
        targets = [locate(x) for x in olds if not x.startswith('\\')]
        for x in olds:
            if x.startswith('\\') and not x.startswith(r'\input'):
                raise AssertionError(('command removed', x))
        cur = anchor
        for idx, x in enumerate(news):
            if x.startswith(r'\input'):
                cur = ('insert-table', x, cur)
                log.append(cur)
                continue
            if targets:
                p = targets.pop(0)
                fill(p, runs(x[2:]) if x.startswith('##') else runs(x), heading=x.startswith('##'))
                log.append(('replace', x[:60]))
                cur = p
            else:
                after = cur if not isinstance(cur, tuple) else cur[2]
                assert after is not None and not isinstance(after, str), (x[:60], cur)
                if isinstance(cur, tuple):
                    raise AssertionError('text after a new table is not handled')
                hd = x.startswith('##')
                like = similar(after, hd, d)
                p = new_par(after, like, runs(x[2:]) if hd else runs(x), hd)
                pars.append(p)
                log.append(('insert', x[:60]))
                cur = p
        assert not targets, ('removed paragraphs', [text(t)[:60] for t in targets])

    # ----- tables
    tables = d.tables
    t3 = next(t for t in tables if t._tbl.getprevious() is not None and 'Table 3:' in text(t._tbl.getprevious()))
    rows, rule, note, cap = parse((ROOT / 'paper/tables/tests_diff.tex').read_text(encoding='utf8').replace('\r\n', '\n'))
    nt = build_table(t3, rows, rule, 1900)
    t3._tbl.addnext(nt)
    after = nt.getnext()
    while after.tag != qn('w:p') or not text(after).startswith('Note'):
        after = after.getnext()
    put_note(after, note)
    t3._tbl.getparent().remove(t3._tbl)
    log.append(('table 3 rebuilt',))
    for item in [x for x in log if x[0] == 'insert-table']:
        _, inp, prev = item
        name = re.search(r'\{tables/(.*)\}', inp)[1]
        assert name == 'robust_susp', name
        rows, rule, note, cap = parse((ROOT / f'paper/tables/{name}.tex').read_text(encoding='utf8').replace('\r\n', '\n'))
        cap_like = next(p for p in body.iter(qn('w:p')) if text(p).startswith('Table A1:'))
        note_like = after
        c = new_par(prev, cap_like, [(f'Table {REF["tab:" + name]}: {cap}', False, False)])
        t = build_table(t3 if False else d.tables[0], rows, rule, 1700)
        c.addnext(t)
        np_ = copy.deepcopy(note_like)
        t.addnext(np_)
        put_note(np_, note)
        log.append(('table inserted', name))
    # ----- renumber appendix tables A1-A4 -> A2-A5 (captions and text)
    start = False
    for p in body.iter(qn('w:p')):
        tx = text(p)
        if tx.startswith('A.2 Correlation'):
            start = True
        if tx.startswith('A.3 '):
            break
        if start:
            for e in p.iter(qn('w:t')):
                if e.text and re.search(r'\bA[1-4]\b', e.text):
                    e.text = re.sub(r'\bA([1-4])\b', lambda m: f'A{int(m[1]) + 1}', e.text)
    d.save(OUT)
    for x in log:
        print(*x)


if __name__ == '__main__':
    main()
