"""Figures for tb_football_slides.tex, from the analysis data (World Cup 1994-2026, Euro 1996-2024).

python make_figures.py
  figures/suspense_rule.pdf      average suspense per minute under the rule each group applied
  figures/group_differences.pdf  same groups under both rules: mean suspense over the goals, head-to-head minus overall goal difference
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

NAME = {'wc': 'World Cup', 'eu': 'Euro'}
fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.6), gridspec_kw={'width_ratios': (1.6, 1)})
for ax, c in zip(axs, NAME):
    g = {r: E.goals_only(D[c, r, 'goals'], 'goals').groupby(['year', 'stage']).suspense.mean() for r in E.RULES}   # over the goals
    d = g['uefa'] - g['fifa']
    nz = d[d.abs() > 1e-9].sort_values()
    ax.barh([f'{y} {s}' for y, s in nz.index], nz, color=[ORANGE if v > 0 else BLUE for v in nz], height=.62)
    for k, v in enumerate(nz):
        ax.text(v + (.02 if v > 0 else -.02), k, f'{v:+.2f}', va='center', ha='left' if v > 0 else 'right', fontsize=12)
    ax.axvline(0, color='#777777', lw=1)
    ax.set_xlim(-.8, .8)
    ax.tick_params(axis='y', length=0, labelsize=12.5)
    ax.tick_params(axis='x', labelsize=11)
    ax.spines['left'].set_visible(False)
    ax.set_title(f'{NAME[c]}: {len(nz)} of {len(d)} groups differ', loc='left', fontsize=14, weight='bold')
    ax.set_xlabel('Mean suspense, H2H minus GD')
fig.tight_layout()
fig.savefig(OUT / 'group_differences.pdf')
plt.close(fig)
print('written', OUT / 'suspense_rule.pdf', OUT / 'group_differences.pdf')
