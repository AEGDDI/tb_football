"""Group stage of the 2026 FIFA World Cup: matches, goals, final standings and Elo ratings.

python wc2026.py            scrape Wikipedia and international-football.net, write the files in data/in
python wc2026.py --no-elo   skip the Elo ratings (they need Chrome and Selenium)

Writes
  data/in/wc2026_goals_men.xlsx   one row per match at minute 0 and one per goal, the columns of wc_goals_men.xlsx
  data/in/wc2026_standings.xlsx   final group tables as published, to check the rankings computed from the goals
  data/in/elo_wc2026.xlsx         Elo ratings on the day before the tournament, the columns of elo_wc.xlsx

The 2026 matches were played in three time zones, so `time` and `short_date` are the kick-off in UTC (the
other tournaments were played in one time zone and keep local time). The local time and the offset are kept
in `time_local` and `utc_offset`. Wikipedia omits the offset for some matches: it is then taken from another
match in the same stadium (no host city changed its offset during the tournament).
"""
import datetime as dt
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
URL = 'https://en.wikipedia.org/wiki/2026_FIFA_World_Cup_Group_{}'
HEAD = {'User-Agent': 'tb-football-research-script/1.0'}
GOAL = re.compile(r"(\d+)(?:\+(\d+))?'\s*(\(\s*(pen|o\.g)\.\s*\))?")
KICK = re.compile(r'(\d+):(\d+)\s*([ap])\.m\.(?:\s*UTC\s*([−+-])\s*(\d+))?')


def text(x, sep=' '):
    return x.get_text(sep, strip=True) if x is not None else None


def match(box, stage):
    ev = box.find('table', {'class': 'fevent'})
    day = re.search(r'\d{4}-\d{2}-\d{2}', text(box.find('div', {'class': 'fdate'}))).group()
    k = KICK.match(text(box.find('div', {'class': 'ftime'})).replace('\xa0', ' '))
    hour = int(k[1]) % 12 + 12 * (k[3] == 'p')
    loc = box.find('div', {'itemprop': 'location'})
    links = loc.find_all('a') if loc else []
    right = box.find('div', {'class': 'fright'}).find_all('div')
    ref = right[2] if len(right) > 2 else None
    att = re.sub(r'\D', '', text(right[1]) or '') if len(right) > 1 else ''
    m = dict(stage=stage, year=2026, home_team=text(ev.find('th', {'class': 'fhome'}), ''),
             away_team=text(ev.find('th', {'class': 'faway'}), ''),
             score=re.sub(r'[^\d–]', '', text(ev.find('th', {'class': 'fscore'}), '')),
             stadium_name=text(links[0]) if links else None, stadium_city=text(links[1]) if len(links) > 1 else None,
             stadium_attendance=int(att) if att else None,
             referee_name=text(ref.find('a')) if ref else None,
             referee_nationality=text(ref.find_all('a')[1]) if ref and len(ref.find_all('a')) > 1 else None,
             day=day, hour=hour, minute=int(k[2]),
             utc_offset=(-1 if k[4] in '−-' else 1) * int(k[5]) if k[4] else None)
    goals = []
    for side, team in (('fhgoal', m['home_team']), ('fagoal', m['away_team'])):
        td = ev.find('td', {'class': side})
        # scorers sit in a list, or directly in the cell when a team has one scorer: take the name before the goal
        for sp in (td.find_all('span', {'class': 'fb-goal'}) if td else []):
            a = sp.find_previous('a')
            who = text(a) if a is not None and a.find_parent('td') is td else None
            for base, extra, _, kind in GOAL.findall(text(sp)):
                goals.append(dict(scorer_name=who, scorer_nationality=team, base=int(base), et=int(extra or 0),
                                  own_goal=int(kind == 'o.g'), penalty=int(kind == 'pen')))
    return m, goals


def standings(soup, stage):
    """The published group table: position, team, played, won, drawn, lost, goals for and against, points."""
    for t in soup.find_all('table', {'class': 'wikitable'}):
        head = [text(th) for th in t.find('tr').find_all('th')]
        if head[0] == 'Pos' and head[1].startswith('Team') and 'Pts' in head:
            rows = []
            for tr in t.find_all('tr')[1:]:
                c = [text(x) for x in tr.find_all(['th', 'td'])]
                if c and c[0].isdigit():
                    team = re.sub(r'\s*\([A-Z]+\)$', '', c[1])
                    num = lambda v: int(re.sub(r'\[\w+\]', '', re.sub(r'[\s+]', '', v)).replace('−', '-'))
                    rows.append(dict(stage=stage, pos=int(c[0]), team=team,
                                     **{k: num(c[i]) for i, k in
                                        zip(range(2, 10), ('pld', 'w', 'd', 'l', 'gf', 'ga', 'gd', 'pts'))},
                                     footnote=int(any('[' in v for v in c[2:10])),
                                     note=c[10] if len(c) > 10 else ''))
            return rows
    raise ValueError(f'no group table for {stage}')


def scrape():
    matches, goals, tables = [], [], []
    for g in 'ABCDEFGHIJKL':
        soup = BeautifulSoup(requests.get(URL.format(g), headers=HEAD, timeout=30).content, 'html.parser')
        for box in soup.find_all('div', {'class': 'footballbox'}):
            m, gl = match(box, f'Group {g}')
            matches.append(m)
            goals += [dict(m, **x) for x in gl]
        tables += standings(soup, f'Group {g}')
        time.sleep(1)
    M = pd.DataFrame(matches)
    assert len(M) == 72 and M.groupby('stage').size().eq(6).all()
    # kick-off offset: from the match itself, else from another match in the same stadium
    off = M.dropna(subset=['utc_offset']).groupby('stadium_name').utc_offset.agg(set)
    assert off.map(len).eq(1).all(), off
    off = off.map(lambda s: next(iter(s)))
    M['utc_offset'] = M.utc_offset.fillna(M.stadium_name.map(off))
    assert M.utc_offset.notna().all(), M[M.utc_offset.isna()]
    return M, pd.DataFrame(goals), pd.DataFrame(tables)


def rows(M, G):
    """One row per match at minute 0 and one per goal, in the format of wc_goals_men.xlsx."""
    out = []
    for m in M.itertuples():
        local = dt.datetime.fromisoformat(m.day) + dt.timedelta(hours=m.hour, minutes=m.minute)
        utc = local - dt.timedelta(hours=m.utc_offset)
        x, y = map(int, m.score.split('–'))
        base = dict(stage=m.stage, year=2026, home_team=m.home_team, away_team=m.away_team, score=m.score,
                    stadium_name=m.stadium_name, stadium_city=m.stadium_city, stadium_attendance=m.stadium_attendance,
                    referee_name=m.referee_name, referee_nationality=m.referee_nationality,
                    time=utc.strftime('%H:%M'), short_date=utc.strftime('%Y-%m-%d'),
                    long_date=f'{utc.day} {utc:%B %Y}', time_local=local.strftime('%H:%M'),
                    date_local=local.strftime('%Y-%m-%d'), utc_offset=int(m.utc_offset),
                    goals_home=x, goals_away=y, extra_time=0)
        out.append(dict(base, scorer_name=None, scorer_nationality=None, goal_minute=0, goal_minute_et=0,
                        half_time=1, own_goal=0, penalty=0, goal_et=0))
        q = G[(G.stage == m.stage) & (G.home_team == m.home_team) & (G.away_team == m.away_team)]
        assert (q.scorer_nationality == m.home_team).sum() == x and (q.scorer_nationality == m.away_team).sum() == y, m
        for r in q.itertuples():
            # same convention as the other tournaments (code/wiki/stoppage_fix.py): 45+2 is minute 45, 90+3 is minute 93
            out.append(dict(base, scorer_name=r.scorer_name, scorer_nationality=r.scorer_nationality,
                            goal_minute=r.base if r.base <= 45 else r.base + r.et, goal_minute_et=r.et,
                            half_time=1 if r.base <= 45 else 2,
                            own_goal=r.own_goal, penalty=r.penalty, goal_et=int(r.base + r.et > 90)))
    d = pd.DataFrame(out)
    d['_k'] = d.short_date + d.time
    d = d.sort_values(['stage', '_k', 'home_team', 'goal_minute', 'goal_minute_et'], kind='stable').drop(columns='_k')
    return d.reset_index(drop=True)


def elo():
    """Ratings on 10 June 2026, the day before the opening match (same source as elo_wc.xlsx)."""
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    o = webdriver.ChromeOptions()
    o.add_argument('--headless=new')
    d = webdriver.Chrome(options=o)
    try:
        d.get('https://www.international-football.net/elo-ratings-table?year=2026&month=6&day=10&confed=FIFA')
        time.sleep(6)
        out = []
        for tb in d.find_elements(By.TAG_NAME, 'tbody')[1:]:
            for tr in tb.find_elements(By.TAG_NAME, 'tr'):
                c = tr.find_elements(By.TAG_NAME, 'td')
                if len(c) >= 3:
                    out.append(dict(year=2026, month=6, day=10, team=c[1].text.strip(), elo_rating=int(c[2].text.strip())))
    finally:
        d.quit()
    # team names as on Wikipedia
    return pd.DataFrame(out).replace({'team': {'Dem. Rep. of Congo': 'DR Congo'}})


if __name__ == '__main__':
    M, G, T = scrape()
    d = rows(M, G)
    d.to_excel(ROOT / 'data/in/wc2026_goals_men.xlsx', index=False)
    T.to_excel(ROOT / 'data/in/wc2026_standings.xlsx', index=False)
    print(f'{len(M)} matches, {int((d.goal_minute > 0).sum())} goals, {len(T)} table rows')
    if '--no-elo' not in sys.argv:
        e = elo()
        e.to_excel(ROOT / 'data/in/elo_wc2026.xlsx', index=False)
        print(f'{len(e)} Elo ratings')
