"""Data files for the LaTeX lightning-talk deck (docs/talk/).

Writes pgfplots-ready CSVs from the same province-quarter exports the paper
uses. Ookla pass rates follow build_app_success_testweighted.py; NDT7 numbers
follow ndt7_crosscheck.py (NDT7 cloud gaming = bandwidth only, see there).
All means/pass rates are 12-quarter (Q1 2023-Q4 2025) pooled, test-weighted.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXP = ROOT / 'data' / 'exports'
OUT = ROOT / 'docs' / 'talk' / 'data'

COUNTRIES = ['Singapore', 'Vietnam', 'Thailand', 'Malaysia', 'Philippines',
             'Cambodia', 'Laos', 'Indonesia', 'Myanmar']
SHORT = {'Singapore': 'SG', 'Vietnam': 'VN', 'Thailand': 'TH', 'Malaysia': 'MY',
         'Philippines': 'PH', 'Cambodia': 'KH', 'Laos': 'LA', 'Indonesia': 'ID',
         'Myanmar': 'MM'}
OOKLA_CAP = {'Thailand': 'Bangkok Metropolis', 'Vietnam': 'Hà Nội', 'Philippines': 'NCR',
             'Cambodia': 'Phnom Penh', 'Laos': 'Vientiane Capital', 'Malaysia': 'Kuala Lumpur',
             'Myanmar': 'Yangon', 'Indonesia': 'Jakarta', 'Singapore': 'Central Region'}
NDT_CAP = dict(OOKLA_CAP, Vietnam='HàNội')
GFN_BW = (15, 25, 35, 45)  # GeForce NOW tiers (Mbps), see gfn.csv below
APPS = {'voice': (0.064, 200), 'hd': (5, None), 'uhd': (25, None), 'cg': (44, 25)}


def load(path):
    rows = list(csv.reader(open(path)))[1:]  # header repeats 'quarter'; index by position
    return [dict(prov=r[0], q=r[1], dl=float(r[4]), lat=float(r[6]), n=float(r[7]))
            for r in rows if r[9] == 'True']


def ookla(c):
    f = 'ookla_province_quarterly.csv' if c == 'Thailand' else f'ookla_{c.lower()}_province_quarterly.csv'
    return load(EXP / f)


def ookla_mobile(c):
    f = 'ookla_mobile_province_quarterly.csv' if c == 'Thailand' else f'ookla_mobile_{c.lower()}_province_quarterly.csv'
    return load(EXP / f)


def ndt(c):
    return load(EXP / f'ndt7_broadband_{c.lower()}_reliable_province_quarterly.csv')


def pass_rate(rows, bw, lat):
    tot = sum(r['n'] for r in rows)
    return 100 * sum(r['n'] for r in rows if r['dl'] >= bw and (lat is None or r['lat'] <= lat)) / tot


def wmean(rows, key='dl'):
    return sum(r[key] * r['n'] for r in rows) / sum(r['n'] for r in rows)


def bottleneck(rows, bw=44, lat=25):
    """Test-weighted % of rows that pass, miss bandwidth only, miss latency only, miss both."""
    tot = sum(r['n'] for r in rows)
    k = [0.0] * 4
    for r in rows:
        k[(r['dl'] < bw) + 2 * (r['lat'] > lat)] += r['n']  # 0 pass, 1 bw, 2 lat, 3 both
    out = [round(100 * x / tot, 1) for x in k]
    assert abs(sum(out) - 100) < 0.5 and out[0] == round(pass_rate(rows, bw, lat), 1)
    return out


def write(name, header, rows):
    with open(OUT / name, 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pr, cap, lats, bott = [], [], [], []
    for i, c in enumerate(COUNTRIES):
        o, d = ookla(c), ndt(c)
        row = [i, SHORT[c]]
        for app, (bw, lat) in APPS.items():
            row.append(round(pass_rate(o, bw, lat), 1))
            row.append(round(pass_rate(d, bw, None if app == 'cg' else lat), 1))
        pr.append(row)
        oc = [r for r in o if r['prov'] == OOKLA_CAP[c]]
        dc = [r for r in d if r['prov'] == NDT_CAP[c]]
        assert oc and dc, c
        cap.append([i, SHORT[c], round(wmean(oc)), round(wmean(o)), round(wmean(dc)), round(wmean(d))])
        lats.append([i, SHORT[c], round(wmean(o, 'lat'), 1), round(wmean(d, 'lat'), 1)])
        bott.append([i, SHORT[c]] + bottleneck(o))
    write('passrate.csv', ['i', 'cc'] + [f'{a}_{s}' for a in APPS for s in ('ookla', 'ndt7')], pr)
    # long format for the pgfplots heatmap (matrix plot*: x = app index varies fastest within each country row y)
    write('passrate_long.csv', ['x', 'y', 'ookla', 'ndt7'],
          [[j, r[0], r[2 + 2 * j], r[3 + 2 * j]] for r in pr for j in range(len(APPS))])
    # lo/span columns draw the capital-national connector (dumbbell) in pgfplots
    cap_out = [r + [min(r[2], r[3]), abs(r[2] - r[3]), min(r[4], r[5]), abs(r[4] - r[5])] for r in cap]
    write('capital.csv', ['i', 'cc', 'ookla_cap', 'ookla_nat', 'ndt7_cap', 'ndt7_nat',
                          'ookla_lo', 'ookla_span', 'ndt7_lo', 'ndt7_span'], cap_out)
    # national test-weighted latency (ms), reliable province-quarters, 12 quarters pooled
    write('latency.csv', ['i', 'cc', 'ookla_lat', 'ndt7_lat'], lats)
    # Ookla cloud gaming: share of tests by which requirement a province-quarter misses
    write('bottleneck.csv', ['i', 'cc', 'pass', 'bw_only', 'lat_only', 'both'], bott)
    # deep-dive deck extras -------------------------------------------------
    cov, sens, qrows = [], [], {}
    quarters = sorted({r['q'] for r in ookla('Thailand')})
    for i, c in enumerate(COUNTRIES):
        o, d = ookla(c), ndt(c)
        cov.append([i, SHORT[c], len({r['prov'] for r in o}), len(o), round(sum(r['n'] for r in o) / 1e6, 2),
                    len({r['prov'] for r in d}), len(d), round(sum(r['n'] for r in d) / 1e6, 2)])
        half = [dict(r, lat=r['lat'] / 2) for r in o]
        sens.append([i, SHORT[c], round(pass_rate(o, 44, 25), 1), round(pass_rate(half, 44, 25), 1),
                     round(pass_rate(o, 25, None), 1), round(pass_rate(o, 15, None), 1),
                     round(pass_rate(d, 25, None), 1), round(pass_rate(d, 15, None), 1),
                     round(pass_rate(d, 44, None), 1), round(pass_rate(d, 44, 25), 1)])
        for q in quarters:
            rq = [r for r in o if r['q'] == q]
            qrows.setdefault(q, {})[SHORT[c]] = round(pass_rate(rq, 44, 25), 1) if rq else ''
    # province count / reliable province-quarters / tests (M), fixed broadband, per source
    write('coverage.csv', ['i', 'cc', 'o_prov', 'o_rows', 'o_tests_m', 'n_prov', 'n_rows', 'n_tests_m'], cov)
    # cg_full / cg_half: Ookla cloud gaming with full vs half RTT; uhd25/uhd15: UHD at 25 vs 15 Mbps (Netflix now);
    # n_cg_bw: NDT7 cloud gaming bandwidth only (used), n_cg_lat: NDT7 with the 25 ms check (not used, offshore servers)
    write('sensitivity.csv', ['i', 'cc', 'o_cg_full', 'o_cg_half', 'o_uhd25', 'o_uhd15', 'n_uhd25', 'n_uhd15',
                              'n_cg_bw', 'n_cg_lat'], sens)
    # Ookla cloud-gaming pass rate per quarter (x = quarter index)
    write('cg_quarterly.csv', ['x', 'q'] + [SHORT[c] for c in COUNTRIES],
          [[k, q] + [qrows[q][SHORT[c]] for c in COUNTRIES] for k, q in enumerate(quarters)])
    # GeForce NOW (NVIDIA system requirements page, accessed 2026-11-28): 15 Mbps 720p60, 25 Mbps 1080p60,
    # 35 Mbps Ultimate 1440p120, 45 Mbps Ultimate 4K120; latency < 80 ms required, < 40 ms recommended (RTT to
    # an NVIDIA data centre, so compared with Ookla full RTT as is). NDT7: bandwidth only (offshore servers).
    gfn = []
    for i, c in enumerate(COUNTRIES):
        o, d = ookla(c), ndt(c)
        row = [i, SHORT[c]] + [round(pass_rate(o, bw, lat), 1) for lat in (80, 40) for bw in GFN_BW] \
            + [round(pass_rate(d, bw, None), 1) for bw in GFN_BW]
        o_ = dict(zip([f'o{b}_{l}' for l in (80, 40) for b in GFN_BW], row[2:10]))
        for a, b in zip(GFN_BW, GFN_BW[1:]):
            assert o_[f'o{a}_80'] >= o_[f'o{b}_80'] and o_[f'o{a}_40'] >= o_[f'o{b}_40'], (c, a, b)
        for b in GFN_BW:
            assert o_[f'o{b}_80'] >= o_[f'o{b}_40'], (c, b)
        assert o_['o25_80'] <= round(pass_rate(o, 25, None), 1) and o_['o25_80'] >= round(pass_rate(o, 44, 25), 1), c
        gfn.append(row)
    write('gfn.csv', ['i', 'cc'] + [f'o{b}_{l}' for l in (80, 40) for b in GFN_BW] + [f'n{b}' for b in GFN_BW], gfn)
    # long format for the pgfplots heatmaps (x = tier index fastest within each country row y);
    # m80/m40 = Ookla mobile with the same tiers (latency binds on mobile, not on fixed)
    gl = []
    for r, c in zip(gfn, COUNTRIES):
        m = ookla_mobile(c)
        for j, bw in enumerate(GFN_BW):
            gl.append([j, r[0], r[2 + j], r[6 + j], r[10 + j],
                       round(pass_rate(m, bw, 80), 1), round(pass_rate(m, bw, 40), 1)])
    write('gfn_long.csv', ['x', 'y', 'o80', 'o40', 'n', 'm80', 'm40'], gl)
    # RQ4 peak hour (supplementary): flags from peakhour_flags.py, fixed broadband, weekdays,
    # degr = busy (19-22 h) / off-peak (03-05 h) n-weighted mean of hourly medians
    flags = {r['country']: r for r in csv.DictReader(open(EXP / 'ndt7_peakhour_flags.csv'))
             if r['network_type'] == 'broadband'}
    write('peakhour.csv', ['i', 'cc', 'busy_hour', 'evening_share', 'degr_med', 'rtt_ratio', 'verdict'],
          [[i, SHORT[c], f['busy_hour'], f['evening_share_pct'], f['degr_med'], f['rtt_ratio'], f['verdict']]
           for i, c in enumerate(COUNTRIES) for f in [flags[c.lower()]]])
    mm = ookla('Myanmar')
    write('myanmar_pq.csv', ['dl', 'lat', 'tests', 'yangon'],
          [[round(r['dl'], 2), round(r['lat'], 2), int(r['n']), int(r['prov'] == 'Yangon')] for r in mm])
    # self-check against the paper's published capital/national numbers (Table/§ capital, Ookla)
    paper = {'SG': (361, 395), 'TH': (299, 277), 'MY': (212, 195), 'VN': (161, 160), 'PH': (160, 132),
             'ID': (63, 41), 'KH': (56, 53), 'LA': (56, 51), 'MM': (22, 25)}
    for r in cap:
        assert abs(r[2] - paper[r[1]][0]) <= 1 and abs(r[3] - paper[r[1]][1]) <= 1, (r, paper[r[1]])
    for r in pr:
        print(r)
    for r in cap:
        print(r)


if __name__ == '__main__':
    main()
