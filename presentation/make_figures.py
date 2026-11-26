"""Figures and extra statistics for tb_football_slides.tex (current data in data/out)."""
from pathlib import Path
import pandas as pd, matplotlib.pyplot as plt
from scipy import stats
R = Path(__file__).resolve().parents[1]; B = R/'data/out/wiki/men'; OUT = Path(__file__).parent/'figures'
BLUE, ORANGE, INK, GRID = '#0B5FA5', '#D9730D', '#333333', '#E3E3E3'
plt.rcParams.update({'font.family': 'Arial', 'font.size': 12, 'axes.edgecolor': '#999999', 'text.color': INK,
                     'axes.labelcolor': INK, 'axes.spines.top': False, 'axes.spines.right': False})
def load(kind, comp, rule): return pd.read_excel(B/rule/comp/f'{kind}_{comp}_{rule}.xlsx')
NAME = {'wc': 'World Cup', 'eu': 'European Championship'}

fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.1), sharey=True)
for ax, c in zip(axs, NAME):
    for r, col, ls in (('fifa', BLUE, '-'), ('uefa', ORANGE, (0, (5, 2)))):
        m = load('mbm', c, r); m = m[m.match_minute <= 90].groupby('match_minute').suspense.mean()
        ax.plot(m.index, m, color=col, ls=ls, lw=2, label=f'{r.upper()} rule')
    ax.set_title(f"{NAME[c]} ({load('mbm', c, 'fifa')[['year','stage']].drop_duplicates().shape[0]} groups)", loc='left', fontsize=13, weight='bold')
    ax.set_xlabel('Minute'); ax.set_ylim(0, 1); ax.set_xlim(0, 90); ax.set_xticks(range(0, 91, 15)); ax.grid(axis='y', color=GRID); ax.set_axisbelow(True)
axs[0].set_ylabel('Share of groups with suspense = 1'); axs[0].legend(frameon=False, loc='lower left')
fig.tight_layout(); fig.savefig(OUT/'suspense_minute.pdf'); plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(10.5, 4.6), gridspec_kw={'width_ratios': (1.6, 1)}); D = {}
for ax, c in zip(axs, NAME):
    g = lambda r: load('goals', c, r).groupby(['year', 'stage']).suspense.mean()
    d = g('fifa') - g('uefa'); D[c] = d; nz = d[d.abs() > 1e-9].sort_values()
    ax.barh([f'{y} {s}' for y, s in nz.index], nz, color=[BLUE if v > 0 else ORANGE for v in nz], height=.62)
    for k, v in enumerate(nz): ax.text(v + (.02 if v > 0 else -.02), k, f'{v:+.2f}', va='center', ha='left' if v > 0 else 'right', fontsize=12)
    ax.axvline(0, color='#777777', lw=1); ax.set_xlim(-.75, .8); ax.tick_params(axis='y', length=0, labelsize=12.5); ax.tick_params(axis='x', labelsize=11); ax.spines['left'].set_visible(False)
    ax.set_title(f"{NAME[c].replace('European Championship', 'Euro')}: {len(nz)} of {len(d)} groups differ", loc='left', fontsize=14, weight='bold'); ax.set_xlabel('Mean suspense, FIFA minus UEFA')
fig.tight_layout(); fig.savefig(OUT/'group_differences.pdf')
print('WC gap vs Euro gap, Welch p =', stats.ttest_ind(D['wc'], D['eu'], equal_var=False).pvalue, D['wc'].mean(), D['eu'].mean())
for c in NAME:
    for r in ('fifa', 'uefa'):
        x = load('goals', c, r); x = x[x.goal_minute > 0]
        print(c, r, len(x), 'changed', round(x.qual_changed.mean(), 3), 'suspense', round(x.suspense.mean(), 3))
