"""NDT7 cross-check for the AINTEC talk slides (not in paper.tex).

Same method as build_app_success_testweighted.py, but on NDT7 fixed-broadband
province-quarters (is_reliable rows): test-weighted pass rate per app, plus
capital vs national test-weighted mean download. Cloud gaming is also given
bandwidth-only (>=44 Mbps) because NDT7 latency is not usable for the 25 ms
check: most NDT7 tests in SEA go to offshore servers.
Capitals use the same province units as build_cross_country_figs_8c.py.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPORTS = ROOT / 'data' / 'exports'
OUT = ROOT / 'outputs' / 'ndt7' / 'cross_country' / 'ndt7_crosscheck.csv'

CAPITALS = {
    'Cambodia': 'Phnom Penh', 'Indonesia': 'Jakarta', 'Laos': 'Vientiane Capital',
    'Malaysia': 'Kuala Lumpur', 'Myanmar': 'Yangon', 'Philippines': 'NCR',
    'Singapore': 'Central Region', 'Thailand': 'Bangkok Metropolis', 'Vietnam': 'HàNội',
}
APPS = {'voice': (0.064, 200), 'video_hd': (5, None), 'video_uhd': (25, None),
        'cloud_gaming': (44, 25), 'cloud_gaming_bw_only': (44, None)}


def load(country):
    f = EXPORTS / f'ndt7_broadband_{country.lower()}_reliable_province_quarterly.csv'
    rows = list(csv.reader(open(f)))[1:]  # header has 'quarter' twice, so index by position
    return [dict(prov=r[0], dl=float(r[4]), lat=float(r[6]), n=float(r[7]))
            for r in rows if r[9] == 'True']


def wmean(rows):
    return sum(r['dl'] * r['n'] for r in rows) / sum(r['n'] for r in rows)


def main():
    out = []
    for country, cap in CAPITALS.items():
        rows = load(country)
        total = sum(r['n'] for r in rows)
        rec = {'country': country, 'tests': int(total)}
        for app, (bw, lat) in APPS.items():
            ok = sum(r['n'] for r in rows if r['dl'] >= bw and (lat is None or r['lat'] <= lat))
            rec[f'pass_{app}'] = round(100 * ok / total, 1)
        caprows = [r for r in rows if r['prov'] == cap]
        assert caprows, f'capital {cap} missing for {country}'
        rec['capital'] = cap
        rec['capital_mean_mbps'] = round(wmean(caprows), 1)
        rec['national_mean_mbps'] = round(wmean(rows), 1)
        out.append(rec)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    for r in out:
        print(r)


if __name__ == '__main__':
    main()
