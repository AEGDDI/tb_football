"""Word version of the paper, built from paper/main.tex with pandoc.

python code/paper_docx.py <output.docx> [reference.docx]

Run after compiling the paper (pdflatex, bibtex, pdflatex x2): the numbers of sections, tables and figures are taken
from paper/main.aux, so they are the same as in the PDF (A.1, Table A1, ...). A copy of main.tex and of the tables
is prepared for pandoc: headings carry their number, every \\ref is replaced by its number, captions start with
"Table 3:" or "Figure A1:", and \\phantom{-} is removed from the table cells. The styles come from the reference
document (default: the latest paper/tb_football_*.docx). Citations use paper/apa.csl.
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / 'paper'
OUT = Path(sys.argv[1]).resolve()
REFDOC = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else sorted(PAPER.glob('tb_football_*.docx'))[-1]


def labels():
    aux = (PAPER / 'main.aux').read_text(encoding='utf8')
    return {k: v for k, v in re.findall(r'\\newlabel\{([^}]+)\}\{\{([^}]*)\}', aux)}


def number_headings(tex):
    """\\section{X} -> \\section*{1. X}; \\subsection{X} -> \\subsection*{1.1 X}, A.1 in the appendix."""
    out, sec, sub, app = [], 0, 0, False
    for line in tex.split('\n'):
        if line.startswith(r'\appendix'):
            app, sub = True, 0
        m = re.match(r'\\(section|subsection)\{(.*)\}(.*)$', line)
        if m:
            if m[1] == 'section':
                sec, sub = sec + 1, 0
                line = f'\\section*{{{sec}. {m[2]}}}{m[3]}'
            else:
                sub += 1
                line = f'\\subsection*{{{"A" if app else sec}.{sub} {m[2]}}}{m[3]}'
        out.append(line)
    return '\n'.join(out)


def captions(tex, L):
    """Caption text starts with its number; the label follows the caption in every float of the paper."""
    def one(m):
        kind = 'Table' if m[3].startswith('tab:') else 'Figure'
        return f'\\caption{{{kind} {L[m[3]]}: {m[1]}}}{m[2]}\\label{{{m[3]}}}'
    return re.sub(r'\\caption\{(.*?)\}(\s*)\\label\{([^}]+)\}', one, tex, flags=re.S)


def plain_cells(tex):
    """Table cells as plain text: no partial rules, checkmarks as text, numbers outside math mode."""
    tex = re.sub(r'\\cmidrule\(lr\)\{\d+-\d+\}', '', tex)
    tex = tex.replace(r'\checkmark', '✓')

    def math(m):
        s = m[1].replace(r'\phantom{-}', '').replace(r'\ ', ' ').replace(r'\le', '≤').replace(r'\times', '×')
        s = re.sub(r'\^\{(\*+)\}', r'\1', s)
        return s.replace('{', '').replace('}', '').replace('-', '−')
    body, sep, notes = tex.partition(r'\begin{tablenotes}')
    return re.sub(r'\$([^$]*)\$', math, body) + sep + notes


def prepare(tex, L, table=False):
    tex = tex.replace(r'\phantom{-}', '')
    if table:
        tex = plain_cells(tex)
    tex = captions(tex, L)
    return re.sub(r'\\ref\{([^}]+)\}', lambda m: L[m[1]], tex)


def main():
    L = labels()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for d in ('tables', 'images'):
            shutil.copytree(PAPER / d, tmp / d)
        for f in (tmp / 'tables').glob('*.tex'):
            f.write_text(prepare(f.read_text(encoding='utf8'), L, table=True), encoding='utf8')
        tex = number_headings((PAPER / 'main.tex').read_text(encoding='utf8'))
        (tmp / 'main.tex').write_text(prepare(tex, L), encoding='utf8')
        subprocess.run(['pandoc', 'main.tex', '-f', 'latex', '-t', 'docx', '--citeproc',
                        f'--bibliography={PAPER / "reference.bib"}', f'--csl={PAPER / "apa.csl"}',
                        f'--reference-doc={REFDOC}', '-o', str(OUT)], cwd=tmp, check=True)
    widen(OUT)
    print('written', OUT)


def widen(path, first=0.34):
    """Tables over the full text width: the first column `first` of it, the other columns equal."""
    import docx
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    d = docx.Document(path)
    full = int((d.sections[0].page_width - d.sections[0].left_margin - d.sections[0].right_margin) / 635)  # twips
    for t in d.tables:
        tbl = t._tbl
        pr = tbl.tblPr
        for tag, attrs in (('w:tblW', {'w:w': str(full), 'w:type': 'dxa'}), ('w:tblLayout', {'w:type': 'fixed'})):
            e = pr.find(qn(tag))
            if e is None:
                e = OxmlElement(tag)
                pr.append(e)
            for k, v in attrs.items():
                e.set(qn(k), v)
        grid = tbl.tblGrid
        cols = grid.findall(qn('w:gridCol'))
        n = len(cols)
        w = [int(full * first)] + [int(full * (1 - first) / (n - 1))] * (n - 1) if n > 1 else [full]
        for c, x in zip(cols, w):
            c.set(qn('w:w'), str(x))
        for tr in tbl.findall(qn('w:tr')):
            i = 0
            for tc in tr.findall(qn('w:tc')):
                tcpr = tc.get_or_add_tcPr()
                span = tcpr.find(qn('w:gridSpan'))
                k = int(span.get(qn('w:val'))) if span is not None else 1
                tw = tcpr.find(qn('w:tcW'))
                if tw is None:
                    tw = OxmlElement('w:tcW')
                    tcpr.insert(0, tw)
                tw.set(qn('w:w'), str(sum(w[i:i + k])))
                tw.set(qn('w:type'), 'dxa')
                i += k
    d.save(path)


if __name__ == '__main__':
    main()
