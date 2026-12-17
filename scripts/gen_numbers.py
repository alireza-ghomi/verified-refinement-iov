import re, sys
src, out = sys.argv[1], sys.argv[2]
rows = {}
line_no = 0
for line in open(src, encoding="utf-8"):
    line_no += 1
    if not line.startswith("| s"): continue
    c = [x.strip() for x in line.strip().strip("|").split("|")]
    key = c[0]
    d = ci = None
    # find diff column: first cell matching signed number, then CI cell
    for i, x in enumerate(c):
        if re.fullmatch(r"[+-]\d+\.\d+", x) and i+1 < len(c) and c[i+1].startswith("["):
            d, ci = x, c[i+1]; break
    if d is None or ci is None:
        raise SystemExit("%s:%d: cannot parse table row for macro '%s': %s" % (src, line_no, key, line.rstrip()))
    parts = [s.strip() for s in ci.strip("[]").split(",")]
    if len(parts) != 2:
        raise SystemExit("%s:%d: cannot parse CI '[lo, hi]' for macro '%s': %s" % (src, line_no, key, line.rstrip()))
    lo, hi = parts
    rows[key] = (d, lo, hi)
def tex(s): return s.replace("-", "-")
L = ["\\makeatletter",
     "\\newcommand{\\pt@get}[2]{\\ifcsname pt@#1@#2\\endcsname\\csname pt@#1@#2\\endcsname\\else\\PackageError{numbers}{Unknown result id `#1'}{check the generated numbers files}\\fi}",
     "\\newcommand{\\PD}[1]{$\\pt@get{#1}{d}$}",
     "\\newcommand{\\PCI}[1]{$[\\pt@get{#1}{lo},\\,\\pt@get{#1}{hi}]$}",
     "\\newcommand{\\PDCI}[1]{\\PD{#1}~pp \\PCI{#1}}",
     "\\newcommand{\\PDCIt}[1]{\\PD{#1} \\PCI{#1}}%",
     "\\newcommand{\\PV}[1]{\\pt@get{#1}{v}}%"]
for k,(d,lo,hi) in rows.items():
    for f,v in (("d",d),("lo",lo),("hi",hi)):
        L.append("\\expandafter\\def\\csname pt@%s@%s\\endcsname{%s}" % (k,f,v))
# Step-6b main table (absolute values): method -> (succ, J, E, tmed, tp95) authors | sim
M = {
 "O0":   (("90.65","35.70","1163","0.012","0.014"),("80.24","42.56","1167","0.011","0.012")),
 "O1":   (("90.89","34.07","1174","0.021","0.025"),("81.38","41.82","1176","0.018","0.022")),
 "O2":   (("92.26","33.91","1163","0.047","0.057"),("83.74","41.53","1177","0.042","0.050")),
 "O3":   (("94.52","30.41","1213","0.131","0.152"),("89.30","30.24","1317","0.125","0.139")),
 "B1p":  (("90.65","35.69","1163","0.019","0.023"),("80.27","42.56","1167","0.016","0.019")),
 "B2p":  (("96.13","29.41","1241","0.932","1.119"),("92.01","28.36","1381","0.615","0.790")),
 "B2pc": (("95.43","30.51","1251","0.306","0.366"),("90.90","28.87","1385","0.213","0.272")),
 "B2n":  (("65.42","70.95","1762","0.042","0.057"),("68.34","64.56","1938","0.029","0.039")),
 "M5O3at1": (("95.44","30.10","1210","",""),("90.32","30.07","1316","","")),
}
L.append("\\newcommand{\\PM}[3]{\\pt@get{M@#1@#3}{#2}}")
for m,(a,s) in M.items():
    for tag,vals in (("auth",a),("sim",s)):
        for f,v in zip(("succ","J","E","tmed","tp95"),vals):
            if v: L.append("\\expandafter\\def\\csname pt@M@%s@%s@%s\\endcsname{%s}" % (m,tag,f,v))
L.append("\\makeatother")
open(out,"w",encoding="utf-8").write("\n".join(L)+"\n")
print(len(rows), "result ids")
