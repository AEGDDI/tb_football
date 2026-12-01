* ============================================================
* regression.do
* Head-to-head vs overall goal difference, tournaments with three points
* for a win (World Cup 1994-2026, European Championship 1996-2024), each
* under the rule it applied. Data: code/merge/analysis_data.py
*
* h2h_rule = 1 head-to-head (European Championships, World Cup 2026)
*          = 0 overall goal difference (World Cups 1994-2022)
*
* Every model: main, + year trend, and with year trend: two qualifying
* teams, three qualifying teams, Elo common support, without World Cup 2026,
* without World Cup 2006, World Cup 2006 ranked by head-to-head.
* ============================================================

clear all
set more off

local base "C:/Users/`c(username)'/Documents/GitHub/tb_football"

capture log close _all
log using "`base'/code/estimation/regression.log", replace text name(reg)


* ------------------------------------------------------------
* Common setup: group id, year trend, Elo common support
* (groups whose Elo range lies within the range of both rules)
* ------------------------------------------------------------
capture program drop setup
program define setup
    gen group_id = string(year) + "_" + stage + "_" + string(wc)
    encode group_id, gen(group_num)
    gen year_c = year - 2000
    bysort group_num: gen g_elo_min = elo4th[1]
    bysort group_num: gen g_elo_max = elo1st[1]
    quietly summarize elo4th if h2h_rule == 0
    scalar gd_min = r(min)
    quietly summarize elo1st if h2h_rule == 0
    scalar gd_max = r(max)
    quietly summarize elo4th if h2h_rule == 1
    scalar hh_min = r(min)
    quietly summarize elo1st if h2h_rule == 1
    scalar hh_max = r(max)
    gen elo_overlap = (g_elo_min >= max(gd_min, hh_min)) & (g_elo_max <= min(gd_max, hh_max))
end

* The eight specifications of one model. Before each estimation a line
* "@@ <outcome> | <controls> | <specification>" marks it for stata_log.py.
* Logit: the h2h_rule coefficient, then its AME (margins); Poisson: coefficient.
* alt06: the 2006 World Cup ranked by head-to-head (h2h_rule06 and the *06
* outcomes are swapped in for this estimation only).
capture program drop specs
program define specs
    args cmd y x
    local opt = cond("`cmd'" == "logit", "vce(cluster group_num)", "vce(robust)")
    local keys main year two three ov no26 no06
    local add `" "" "year_c" "year_c if third_qualify == 0" "year_c if third_qualify == 1" "year_c if elo_overlap == 1" "year_c if year < 2026" "year_c if year != 2006" "'
    forvalues i = 1/7 {
        local k : word `i' of `keys'
        local a : word `i' of `add'
        display "@@ `y' | `x' | `k'"
        `cmd' `y' h2h_rule `x' `a', `opt'
        if "`cmd'" == "logit" margins, dydx(*)
    }
    tempvar ys hs
    gen `ys' = `y'
    gen `hs' = h2h_rule
    replace `y' = `y'06
    replace h2h_rule = h2h_rule06
    display "@@ `y' | `x' | alt06"
    `cmd' `y' h2h_rule `x' year_c, `opt'
    if "`cmd'" == "logit" margins, dydx(*)
    replace `y' = `ys'
    replace h2h_rule = `hs'
end


* ============================================================
* GOALS DATASET (one row per goal, plus one kick-off row per group)
* ============================================================

import excel using "`base'/data/out/goals_analysis.xlsx", firstrow clear
setup

* ------------------------------------------------------------
* Model 3 - Poisson for the number of changes, one row per group
* ------------------------------------------------------------
preserve
collapse (max) qual_count qual_count06 third_qualify elo_overlap ///
         (first) elo1st elo2nd elo3rd elo4th year_c h2h_rule h2h_rule06 wc, by(year stage group_num)
specs poisson qual_count "elo1st elo2nd elo3rd elo4th"
restore

* The other goal-level models use the goals only (no kick-off rows)
drop if goal_minute == 0

* Model 1 - qual_changed, match-level Elo
specs logit qual_changed "elo_favorite elo_underdog"

* Model 2 - qual_changed, group-level Elo
specs logit qual_changed "elo1st elo2nd elo3rd elo4th"

* Model 4 - suspense, match-level Elo
specs logit suspense "elo_favorite elo_underdog"

* Model 5 - suspense, group-level Elo
specs logit suspense "elo1st elo2nd elo3rd elo4th"


* ============================================================
* MINUTE-BY-MINUTE DATASET (one row per group and minute)
* ============================================================

import excel using "`base'/data/out/mbm_analysis.xlsx", firstrow clear
setup

display "@@ minute-by-minute dataset"

* MBM-A - suspense
specs logit suspense "elo1st elo2nd elo3rd elo4th"

* MBM-B - qual_changed
specs logit qual_changed "elo1st elo2nd elo3rd elo4th"


log close reg
