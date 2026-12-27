"""Figures for tb_football_slides.tex, from the analysis data (World Cup 1994-2026, Euro 1996-2024).

python make_figures.py
  figures/suspense_rule.pdf      average suspense per minute under the rule each group applied
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'code/estimation'))
import suspense_estimates as E   # noqa: E402

OUT = Path(__file__).parent / 'figures'
BLUE, ORANGE, INK, GRID = '#0B5FA5', '#D9730D', '#333333', '#E3E3E3'
plt.rcParams.update({'font.family': 'Arial', 'font.size': 12, 'axes.edgecolor': '#999999', 'text.color': INK,
                     'axes.labelcolor': INK, 'axes.spines.top': False, 'axes.spines.right': False})
D = E.data()

m = D['mbm'][D['mbm'].match_minute <= 90]
fig, ax = plt.subplots(figsize=(10.5, 4.1))
for k, col, ls, lab in ((0, BLUE, '-', 'Overall goal difference (World Cups 1994-2022, 62 groups)'),
                        (1, ORANGE, (0, (5, 2)), 'Head-to-head (Euros 1996-2024 and World Cup 2026, 50 groups)')):
    z = m[m.h2h_rule == k].groupby('match_minute').suspense.mean()
    ax.plot(z.index, z, color=col, ls=ls, lw=2, label=lab)
ax.set_xlabel('Minute')
ax.set_ylabel('Share of groups with suspense = 1')
ax.set_ylim(0, 1)
ax.set_xlim(0, 90)
ax.set_xticks(range(0, 91, 15))
ax.grid(axis='y', color=GRID)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc='lower left')
fig.tight_layout()
fig.savefig(OUT / 'suspense_rule.pdf')
plt.close(fig)

print('written', OUT / 'suspense_rule.pdf')
