"""Readings and analysis for nuclear-lab experiments 6 and 7 (numeric lab readings; no background step)."""
import math

LL = lambda n: [round(0.1 * i, 1) for i in range(1, n + 1)]

# Exp 6 (25 Nov 2026): t = 10 s, d = 2 cm, w = 0.1, gain 1, coarse 16 (old detector)
E6 = {
    730: [1111, 266, 247, 205, 265, 334, 288, 274, 239, 210, 230, 215, 229, 168, 90, 38, 37, 35, 178, 772, 387, 55, 24, 2, 8, 12, 5, 8, 5, 1, 3],
    740: [451, 253, 273, 232, 249, 237, 267, 202, 193, 154, 174, 170, 140, 168, 154, 90, 55, 29, 30, 19, 148, 639, 395, 70, 13, 17, 8, 5, 5, 3],
    750: [289, 283, 252, 229, 201, 186, 231, 214, 239, 210, 211, 175, 177, 154, 155, 182, 154, 98, 54, 42, 21, 19, 90, 426, 604, 208, 28, 13, 14, 9, 7, 4],
}
# Exp 7 (2 Dec 2026): V = 770 V, t = 10 s, d = 2 cm, gain 1, coarse 16, L.L every 0.1 for all windows
E7 = {
    0.1: [919, 917, 270, 273, 195, 186, 186, 181, 211, 198, 182, 159, 183, 142, 113, 119, 121, 133, 131, 130,
          95, 59, 35, 25, 12, 21, 35, 213, 477, 456, 162, 37, 11, 11, 13, 8, 6, 8, 5, 0],
    0.2: [476, 1353, 510, 454, 361, 364, 339, 386, 480, 520, 453, 448, 411, 369, 380, 398, 408, 356, 396, 416,
          309, 166, 98, 69, 63, 46, 129, 688, 1455, 1197, 431, 115, 40, 23, 21, 19, 14, 16, 17, 10],
    0.3: [636, 1617, 742, 718, 610, 558, 544, 590, 713, 672, 679, 638, 586, 620, 540, 554, 573, 546, 597, 599,
          483, 240, 160, 100, 116, 98, 293, 1346, 2864, 1881, 574, 133, 68, 65, 45, 33, 34, 24, 27, 15],
}
UNSURE7 = {}  # Confirmed readings: W0.2 L.L 0.7 = 339, W0.2 L.L 1.9 = 396, W0.3 L.L 0.7 = 544


def analyse(L, C, lo):
    """Same method as tools/a4/e6.py: P.P = highest C/R for L.L >= lo; E1, E2 at P.P/2 by linear interpolation."""
    idx = [k for k in range(len(L)) if L[k] >= lo]
    k = max(idx, key=lambda m: C[m]); pp = C[k]; half = pp / 2
    i = k
    while i > 0 and C[i - 1] > half:
        i -= 1
    j = k
    while j < len(L) - 1 and C[j + 1] > half:
        j += 1
    e1 = L[i - 1] + (half - C[i - 1]) * (L[i] - L[i - 1]) / (C[i] - C[i - 1])
    e2 = L[j] + (C[j] - half) * (L[j + 1] - L[j]) / (C[j] - C[j + 1])
    E1, E2 = round(e1 + 1e-9, 2), round(e2 + 1e-9, 2)
    fw = round(E2 - E1, 2)
    r = dict(PP=pp, Emax=L[k], half=half, E1=E1, E2=E2, FWHM=fw, i=i, j=j, k=k,
             a1=(L[i - 1], C[i - 1], L[i], C[i]), a2=(L[j], C[j], L[j + 1], C[j + 1]))
    r['R'] = fw / L[k] * 100
    r['Area'] = 1.064 * pp * fw
    r['sigma'] = fw / 2.36
    r['Wmax'] = 1 / (r['sigma'] * math.sqrt(2 * math.pi))
    return r


def all_results():
    r6 = {v: analyse(LL(len(c)), c, 1.5) for v, c in E6.items()}
    r7 = {w: analyse(LL(len(c)), c, 2.4) for w, c in E7.items()}
    return r6, r7


if __name__ == '__main__':
    r6, r7 = all_results()
    for v, r in r6.items():
        print('E6', v, {k: (round(x, 4) if isinstance(x, float) else x) for k, x in r.items() if k in ('PP', 'Emax', 'E1', 'E2', 'FWHM', 'R')})
    for w, r in r7.items():
        print('E7', w, {k: (round(x, 4) if isinstance(x, float) else x) for k, x in r.items() if k in ('PP', 'Emax', 'half', 'E1', 'E2', 'FWHM', 'R', 'Area', 'sigma', 'Wmax')})
    for w, c in E7.items():
        print('E7 len', w, len(c))
