"""Paper 4 chapter of the thesis (kappa repository), built from paper/main.tex.

python code/thesis_tex.py <kappa repository>

Writes <kappa>/papers/latex/paper4.tex and copies the figures to <kappa>/papers/latex/paper4_media/. The chapter
has the format of the other papers of the thesis: unnumbered headings with the paper's numbers, tables inlined,
citations and cross-references as plain text (from paper/main.bbl and paper/main.aux, so compile the paper first),
and the references as a list before the appendix.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / 'paper'


def labels():
    out = {}
    for m in re.finditer(r'\\newlabel\{([^}]*)\}\{\{([^}]*)\}', (PAPER / 'main.aux').read_text(encoding='utf8')):
        out[m.group(1)] = m.group(2)
    return out


def bibliography():
    bbl = (PAPER / 'main.bbl').read_text(encoding='utf8')
    keys, refs = {}, []
    for m in re.finditer(r'\\bibitem\[(.*?)\]\{([^}]*)\}\s*(.*?)(?=\\bibitem|\\end\{thebibliography\})', bbl, re.S):
        label, key, body = m.groups()
        author, year = label.rsplit(',', 1)
        keys[key] = (author.strip(), year.strip())
        body = re.sub(r'\{\\em\s+([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}', r'\\emph{\1}', body)
        refs.append(' '.join(body.replace('\\newblock', ' ').split()))
    return keys, refs


def cite(cmd, pre, post, ks, keys):
    groups = []                                   # consecutive keys of the same authors share the name
    for k in ks.split(','):
        a, y = keys[k.strip()]
        if groups and groups[-1][0] == a:
            groups[-1][1].append(y)
        else:
            groups.append((a, [y]))
    if cmd == 'citet':
        return '; '.join(f'{a} ({", ".join(y)})' for a, y in groups)
    s = '; '.join(f'{a}, {", ".join(y)}' for a, y in groups)
    return '(' + (pre + ' ' if pre else '') + s + (', ' + post if post else '') + ')'


def table(name, lab):
    t = (PAPER / 'tables' / f'{name}.tex').read_text(encoding='utf8')
    t = re.sub(r'\\caption\{(.*?)\}\n\\label\{([^}]*)\}\n',
               lambda m: f'\\caption*{{Table {lab[m.group(2)]}: {m.group(1)}}}\n\n', t, flags=re.S)
    t = re.sub(r'(\\begin\{threeparttable\}\n)(?:\\small\n)?', r'\1\\footnotesize\\setlength{\\tabcolsep}{4pt}\n', t)
    t = t.replace('\\centering\n', '\\centering\\setstretch{1}\n', 1)   # the thesis line spacing would stretch the rows
    t = t.replace('\\begin{tablenotes}\n\\small', '\\begin{tablenotes}\n\\scriptsize')
    return t.strip()


def main(kappa):
    lab = labels()
    keys, refs = bibliography()
    tex = (PAPER / 'main.tex').read_text(encoding='utf8')
    abstract = re.search(r'\\begin\{abstract\}\s*(.*?)\s*\\end\{abstract\}', tex, re.S).group(1)
    keywords = re.search(r'\\textbf\{Keywords:\}\s*(.*)', tex).group(1).strip()
    body = tex[tex.index('\\section{Introduction}'):tex.index('\\end{document}')]

    body = re.sub(r'\\input\{tables/([^}]*)\}', lambda m: table(m.group(1), lab), body)
    # figures: plain captions with their number, images from the media folder
    def figure(m):
        f = m.group(0)
        n = lab[re.search(r'\\label\{([^}]*)\}', f).group(1)]
        f = re.sub(r'\\caption\{(.*?)\}\s*\\label\{[^}]*\}', lambda c: f'\\caption*{{Figure {n}: {c.group(1)}}}', f, flags=re.S)
        return f.replace('{images/', '{papers/latex/paper4_media/')
    body = re.sub(r'\\begin\{figure\}.*?\\end\{figure\}', figure, body, flags=re.S)

    sec, sub, appendix = 0, 0, False
    out = []
    for line in body.split('\n'):
        if line.startswith('\\appendix'):
            appendix, sub = True, 0
            continue
        if re.match(r'\\(renewcommand|setcounter|clearpage|newpage|bibliographystyle)', line):
            continue
        if line.startswith('\\bibliography{'):
            out += ['\\section*{References}', '', '\\begingroup\\raggedright']
            for r in refs:
                out += [r, '']
            out.append('\\endgroup')
            continue
        m = re.match(r'\\section\{(.*)\}', line)
        if m:
            sec, sub = sec + 1, 0
            out.append(f'\\section*{{{sec}. {m.group(1)}}}')
            continue
        m = re.match(r'\\subsection\{(.*)\}', line)
        if m:
            sub += 1
            out.append(f'\\subsection*{{{"A" if appendix else sec}.{sub} {m.group(1)}}}')
            continue
        if re.match(r'\s*\\label\{[^}]*\}\s*$', line) and not out[-1].lstrip().startswith('\\begin{equation'):
            continue
        out.append(line)
    body = '\n'.join(out)

    body = re.sub(r'\\(citep|citet)(?:\[([^\]]*)\])?(?:\[([^\]]*)\])?\{([^}]*)\}',
                  lambda m: cite(m.group(1), m.group(2) if m.group(3) is not None else '',
                                 m.group(3) if m.group(3) is not None else (m.group(2) or ''), m.group(4), keys), body)
    body = re.sub(r'\\ref\{([^}]*)\}', lambda m: lab[m.group(1)], body)
    body = re.sub(r'\\label\{[^}]*\}', '', body)
    body = re.sub(r'\n{3,}', '\n\n', body)
    assert '\\cite' not in body and '\\ref{' not in body and '\\input' not in body

    head = f'\\subsection*{{Abstract}}\n\n{abstract}\n\n\\noindent\\textbf{{Keywords:}} {keywords}\n\n'
    dest = Path(kappa) / 'papers' / 'latex'
    (dest / 'paper4.tex').write_text(head + body.strip() + '\n', encoding='utf8')
    media = dest / 'paper4_media'
    media.mkdir(exist_ok=True)
    for img in re.findall(r'paper4_media/([^}]*)\}', body):
        shutil.copy(PAPER / 'images' / img, media / img)
    print('written', dest / 'paper4.tex')


if __name__ == '__main__':
    main(sys.argv[1])
