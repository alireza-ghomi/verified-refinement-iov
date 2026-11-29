"""Writes step3_summary.md. Tables come from step3_results.json, step3_holdout.json, step3_fast.json and step3_audit.json."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / "step3_results.json", encoding="utf-8"))
HO = json.load(open(HERE / "step3_holdout.json", encoding="utf-8"))
FAST = json.load(open(HERE / "step3_fast.json", encoding="utf-8"))
AUD = json.load(open(HERE / "step3_audit.json", encoding="utf-8"))
M, T, H = R["means"], R["timing"], R["hypotheses"]
LOADS = ["30", "35", "40", "45", "50"]
CMP = {(c["a"], c["b"], str(c["scope"]), c["metric"]): c for c in R["comparisons"]}
A_METHODS = ["M0", "M1", "M2", "M3_B10", "M3_B30", "C1_B10", "C1_B30", "C2_B10", "C2_B30", "M5_B10", "M5_B30", "M6_B10", "M6_B30"]
V2V_MAIN = ["M0+V2V|R150|k2|random", "M0+V2V|R150|k4|least-damage", "M5_B30+V2V|R150|k2|random", "M5_B30+V2V|R150|k4|least-damage"]


def table(head, body):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in body])


def pv(p):
    return "<0.0001" if p < 1e-4 else f"{p:.4f}" if p < 0.1 else f"{p:.2f}"


def t_of(name, decision):
    t = T.get(f"{name}@{decision}")
    return f"{t['median']:.3f}" if t else "—"


def top_table(decision):
    body = []
    names = A_METHODS + (["M4"] if decision == "fresh" else []) + V2V_MAIN
    internal = "E_erg" if decision == "LS" else "E_auth"
    for n in names:
        if "|" in n:
            k = f"{n}@{decision}/{internal}"
            a = M[k]["all"]
            body.append([n, "—" if internal != "E_auth" else f"{a['success_loaded'] * 100:.2f}", "—" if internal != "E_erg" else f"{a['success_loaded'] * 100:.2f}", "—",
                         f"{a['success_50'] * 100:.2f}", f"{a['total_delay']:.2f}", f"{a['J']:.2f}", f"{a['energy']:.1f}", t_of(n, decision)])
            continue
        e = {ev: M[f"{n}@{decision}/{ev}"]["all"] for ev in ("E_auth", "E_erg", "E_erg_phys")}
        a = e[internal]
        body.append([n, f"{e['E_auth']['success_loaded'] * 100:.2f}", f"{e['E_erg']['success_loaded'] * 100:.2f}", f"{e['E_erg_phys']['success_loaded'] * 100:.2f}",
                     f"{a['success_50'] * 100:.2f}", f"{a['total_delay']:.2f}", f"{a['J']:.2f}", f"{a['energy']:.1f}", t_of(n, decision)])
    return table(["روش", "موفقیت٪ E_auth", "موفقیت٪ E_erg", "موفقیت٪ E_erg_phys", f"موفقیت٪ ÷۵۰ ({internal})", f"تأخیر ({internal})",
                  f"J ({internal})", f"انرژی ({internal})", "زمان میانه s"], body)


def hyp_rows():
    A, B = H["A"], H["B"]
    fa = {"confirmed": "تأیید", "rejected": "رد", "inconclusive": "نامشخص"}
    rows = []
    for key, label in (("A1", "H-A1: M5_B30 > M0"), ("A2", "H-A2: M1 بهتر از M0 نیست"), ("A3_B10", "H-A3: C1_B10 > C2_B10"), ("A3_B30", "H-A3: C1_B30 > C2_B30")):
        h = A[key]
        rows.append([label, f"{h['mean_a']:.2f}", f"{h['mean_b']:.2f}", f"{h['mean_diff_pp']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]),
                     f"{h['better']}/{h['same']}/{h['worse']}", fa[h["verdict"]]])
    for key, label in (("B1", "H-B1: M0+V2V > M0"), ("B2", "H-B2: M5_B30+V2V > M5_B30")):
        h = B[key]
        rows.append([label, f"{h['mean_a']:.2f}", f"{h['mean_b']:.2f}", f"{h['mean_diff_pp']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]),
                     f"{h['better']}/{h['same']}/{h['worse']}", fa[h["verdict"]]])
    b3 = B["B3"]
    rows.append(["H-B3: G_LS ≥ 0.7·G_fresh", f"{b3['G_LS']:+.2f}", f"{b3['G_fresh']:+.2f}", f"{b3['diff_mean']:+.2f}", f"کران پایین یک‌طرفه {b3['one_sided_lo']:+.2f}", "—",
                 f"نسبت {b3['ratio']:.2f}", fa[b3["verdict"]]])
    return table(["فرضیه", "A", "B", "اختلاف (واحد درصد)", "CI ۹۵٪", "Holm", "بهتر/برابر/بدتر", "رأی"], rows)


def holdout_table():
    body = []
    for n in ["M5_B30", "M0+V2V|R150|k2|random", "M5_B30+V2V|R150|k2|random", "M0+removal-only|k2", "M0+removal-only|k4", "M0+V2V|R150|k2|least-damage",
              "M0+V2V|R150|k4|least-damage", "M5_B30+removal-only|k4", "M5_B30+V2V|R150|k4|least-damage"]:
        e = HO[n]
        body.append([n] + [f"{e[t]['diff_vs_base']:+.2f} [{e[t]['ci_lo']:+.2f}, {e[t]['ci_hi']:+.2f}]" for t in ("sample", "K20000", "E_auth")])
    return table(["روش (مرجع: M0 یا M5_B30)", "همان نمونه‌های K=200", "نمونه‌های مستقل K=20000", "E_auth"], body)


def v2v_grid():
    body = []
    for decision, ev in (("LS", "E_erg"), ("fresh", "E_auth")):
        for base in ("M0+V2V", "M5_B30+V2V"):
            ref = M[f"{'M0' if base == 'M0+V2V' else 'M5_B30'}@{decision}/{ev}"]["all"]
            for Rr in (100, 150):
                for k in (2, 4):
                    for rule in ("random", "least-damage"):
                        n = f"{base}|R{Rr}|k{k}|{rule}"
                        a = M[f"{n}@{decision}/{ev}"]["all"]
                        c = CMP[(f"{n}@{decision}/{ev}", f"{base.replace('+V2V', '')}@{decision}/{ev}", "all", "success_loaded")]
                        body.append([decision, base, Rr, k, rule, f"{a['success_loaded'] * 100:.2f}", f"{(a['success_loaded'] - ref['success_loaded']) * 100:+.2f} [{c['ci_lo'] * 100:+.2f}, {c['ci_hi'] * 100:+.2f}]",
                                     f"{a['n_pairs']:.2f}", f"{a['n_active']:.2f}", f"{a['v2v_used'] * 100:.0f}", f"{a['energy'] - ref['energy']:+.1f}",
                                     f"{a['bn_local']:.2f}/{a['bn_v2i']:.2f}/{a['bn_v2u']:.2f}/{a['bn_v2v']:.2f}", t_of(n, decision)])
    return table(["تصمیم", "شروع", "R", "k", "حذف RB", "موفقیت٪", "سود (CI ۹۵٪)", "جفت ممکن", "جفت فعال", "٪برش‌ها با V2V", "تغییر انرژی",
                  "گلوگاه شکست‌ها محلی/V2I/UAV/V2V", "زمان میانه s"], body)


def per_load():
    body = []
    for n, ref in (("M5_B30@LS/E_erg", "M0@LS/E_erg"), ("M1@LS/E_erg", "M0@LS/E_erg"), ("M0+V2V|R150|k2|random@LS/E_erg", "M0@LS/E_erg"),
                   ("M5_B30+V2V|R150|k2|random@LS/E_erg", "M5_B30@LS/E_erg"), ("M5_B30@fresh/E_auth", "M0@fresh/E_auth")):
        row = [n]
        for s in LOADS + ["all"]:
            c = CMP[(n, ref, s, "success_loaded")]
            row.append(f"{c['mean_diff'] * 100:+.2f} H={pv(c['p_holm'])}")
        body.append(row)
    return table(["روش ← مرجع"] + LOADS + ["همه"], body)


def fresh_vs_ls():
    body = []
    for n in ("M3_B30", "C1_B30", "M5_B30", "M4"):
        row = [n]
        for dec, ev in (("fresh", "E_auth"), ("fresh", "E_erg"), ("LS", "E_erg"), ("LS", "E_auth")):
            k = (f"{n}@{dec}/{ev}", f"M0@{dec}/{ev}", "all", "success_loaded")
            row.append(f"{CMP[k]['mean_diff'] * 100:+.2f} [{CMP[k]['ci_lo'] * 100:+.2f}, {CMP[k]['ci_hi'] * 100:+.2f}]" if k in CMP else "—")
        body.append(row)
    return table(["روش (سود نسبت به M0)", "تصمیم fresh، ارزیابی E_auth", "تصمیم fresh، ارزیابی E_erg", "تصمیم LS، ارزیابی E_erg", "تصمیم LS، ارزیابی E_auth"], body)


def fast_table():
    lab = dict(slow="اصلی (بدون بهینه‌سازی)", warm="بهینه: LP گرم + FIFO برداری + حافظهٔ ظرفیت", warm_early="بهینه + توقف زودهنگام")
    body = []
    for k in ("slow", "warm", "warm_early"):
        v = FAST[k]
        body.append([lab[k], v["frames"], f"{v['median_s']:.2f}", f"{v['p95_s']:.2f}", f"{v['max_s']:.2f}", f"{v['share_le_1s'] * 100:.0f}",
                     f"{v['success']:.2f}", f"{v['orig_success_same_frames']:.2f}", f"{v['J']:.2f}", f"{v['orig_J_same_frames']:.2f}",
                     f"{v['frames_failed_identical']}/{v['frames']}"])
    return table(["نسخه", "برش", "میانه s", "صدک ۹۵ s", "بیشینه s", "٪برش ≤ ۱ s", "موفقیت٪", "موفقیت٪ اصلی", "J", "J اصلی", "برش‌های با تعداد شکست یکسان"], body)


def guarantee_table():
    g = R["guarantee"]["worse_than_M0_on_each_evaluator"]
    body = []
    for m in ("M3", "C1", "M5", "M6"):
        row = [m]
        for dec in ("fresh", "LS"):
            for ev in ("E_auth", "E_erg", "E_erg_phys"):
                x = g[f"{m}@{dec}/{ev}"]
                row.append(f"{x['worse']}/{x['total']}")
        body.append(row)
    return table(["روش", "fresh: E_auth (داخلی)", "fresh: E_erg", "fresh: E_erg_phys", "LS: E_auth", "LS: E_erg (داخلی)", "LS: E_erg_phys"], body)


aud = AUD
idle = aud["idle_by_load"]
idle_rows = table(["بار", "خودروی بدون بار در برش (میانگین، کمینه تا بیشینه)", "هم‌جهت در ۵۰ m", "هم‌جهت در ۱۰۰ m", "هم‌جهت در ۱۵۰ m", "بدون کمک‌کننده در R=150 با بررسی تماس"],
                  [[L, f"{idle[L]['idle_mean']:.1f} ({idle[L]['idle_min']} تا {idle[L]['idle_max']})", f"{idle[L]['same_direction_idle_within']['50']:.2f}",
                    f"{idle[L]['same_direction_idle_within']['100']:.2f}", f"{idle[L]['same_direction_idle_within']['150']:.2f}",
                    f"{idle[L]['loaded_with_no_helper_share']['150'] * 100:.0f}٪"] for L in LOADS])
mc = aud["erg_monte_carlo"]
k2 = M["M5_B30@LS/E_erg_K20000"]["all"]
g = R["guarantee"]
f_w, f_e = FAST["warm"], FAST["warm_early"]

text = f"""# خلاصهٔ مرحلهٔ ۳: اطلاعات واقعی کانال و کمک خودروهای بدون بار (V2V)

همه چیز روی همان ۱۰۰ برش ذخیره‌شدهٔ نویسندگان است. هیچ LLM یا API صدا زده نشد. کد نویسندگان تغییر نکرد: در پایان ۹۷۲ فایل بررسی شد و ۰ تغییر، ۰ حذف و ۰ افزوده داشت. برنامهٔ ثبت‌شده در `step3_plan.md` است.

## جدول اصلی: روش × ارزیاب (تصمیم LS، یعنی فقط کانال مقیاس‌بزرگ)

موفقیت یعنی سهم خودروهای دارای بار با تأخیر ≤ ۱ ثانیه. ستون‌های تأخیر، J و انرژی با ارزیاب داخلی (E_erg) هستند. زمان، میانهٔ زمان تصمیم در یک پردازش تنها روی ۲۵ برش است. برای ردیف‌های V2V فقط ارزیاب داخلی اجرا شد.

{top_table('LS')}

## همان جدول با تصمیم fresh (فیدینگ همان برش، مثل مرحلهٔ ۲)

{top_table('fresh')}

## رأی فرضیه‌ها (تصمیم LS، ارزیابی E_erg، ۱۰۰ برش)

{hyp_rows()}

- **H-A1 تأیید شد**، ولی عدد ۲٫۰۵ کمی خوش‌بینانه است. راستی‌آزما و ارزیاب نهایی از همان ۲۰۰ نمونهٔ فیدینگ استفاده می‌کنند. با نمونه‌های مستقل (K=20000) سود به {HO['M5_B30']['K20000']['diff_vs_base']:+.2f} و با E_auth به {HO['M5_B30']['E_auth']['diff_vs_base']:+.2f} واحد درصد می‌رسد. هر دو هنوز بالای مرز ۰٫۵ هستند.
- **H-A2 تأیید شد:** لایهٔ LLM نویسندگان (M1) نه‌تنها بهتر نیست، بلکه ۰٫۸۸ واحد درصد بدتر است.
- **H-A3 تأیید شد،** ولی C2 همان پیشنهادهای M3 بدون تأیید است، نه C1 بدون تأیید. باز هم مثل مرحلهٔ ۲، پیشنهاددهندهٔ تصادفی تأییدشده (C1_B30) از M3_B30 بهتر است (سود ۱٫۵۶ در برابر ۰٫۹۸ واحد درصد).
- **H-B1 و H-B2 تأیید شدند و با نمونه‌های مستقل هم پایدارند** ({HO['M0+V2V|R150|k2|random']['K20000']['diff_vs_base']:+.2f} و {HO['M5_B30+V2V|R150|k2|random']['K20000']['diff_vs_base']:+.2f}). سود روی M5 حدود {H['additivity']['ratio'] * 100:.0f}٪ سود روی M0 است، پس دو سود کاملاً جمع نمی‌شوند. چون V2V راستی‌آزمایی می‌شود، بدتر شدن ممکن نیست و p کوچک تا حدی با ساخت به دست می‌آید؛ بزرگی اثر مهم‌تر است.
- **H-B3 تأیید شد** (نسبت {H['B']['B3']['ratio']:.2f}). این انتظار می‌رفت: کمک V2V به فیدینگ سریع تکیه ندارد.

## مهم‌ترین نکته‌ها

1. **سود مرحلهٔ ۲ بیشتر از فیدینگ سریع بود و در حالت واقعی باقی نمی‌ماند.** M5_B30 که با فیدینگ همان برش تصمیم می‌گیرد، زیر E_auth ۲٫۶۳ واحد درصد سود دارد، ولی زیر E_erg فقط ۰٫۵۵ (Holm برابر ۰٫۰۸۵). M4 زیر E_erg دقیقاً همان M0 است. جدول پایین را ببینید.
2. **با اطلاعات مقیاس‌بزرگ هم سود واقعی هست، ولی کمتر:** M5_B30 با تصمیم LS حدود ۱٫۵ واحد درصد سود روی نمونه‌های مستقل دارد. این سود بیشتر از جست‌وجوی توان و تعداد RB با راستی‌آزما می‌آید.
3. **V2V سود کوچک ولی پایدار دارد:** حدود ۱٫۴ واحد درصد روی M0 و ۰٫۷ روی M5_B30، با تغییر حذف تصادفی RB. انرژی هم کم می‌شود، چون با فرمول نویسندگان محاسبه روی CPU کمک‌کننده (۰٫۵ GHz) ارزان‌تر از BS و UAV است. در بار ۳۰ سود V2V معنادار نیست، با وجود اینکه خودروی بدون بار بیشتری هست، چون شکست کمتری برای رفع کردن وجود دارد. در بار ۵۰ هم ۷۶٪ خودروهای دارای بار کمک‌کننده ندارند.
4. **هشدار دربارهٔ «least-damage»:** حذف RB با این قاعده **حتی بدون هیچ کمک‌کننده‌ای** موفقیت M0 را {HO['M0+removal-only|k4']['K20000']['diff_vs_base']:+.2f} واحد درصد (k=4، نمونه‌های مستقل) بالا می‌برد. یعنی دور ریختن طیف «کمک» می‌کند، که از نظر فیزیکی بی‌معناست. علتش این است که LP نویسندگان صف FIFO را نمی‌بیند و جست‌وجوی ۲۱۴ حالتی حذف، LP را به جواب بهتری برای ارزیاب هل می‌دهد. پس بیشتر سود سلول‌های least-damage مال V2V نیست. سهم واقعی V2V در آن سلول‌ها (k=4، نمونه‌های مستقل) روی M0 حدود {HO['M0+V2V|R150|k4|least-damage']['K20000']['diff_vs_base'] - HO['M0+removal-only|k4']['K20000']['diff_vs_base']:.2f} و روی M5_B30 فقط {HO['M5_B30+V2V|R150|k4|least-damage']['K20000']['diff_vs_base'] - HO['M5_B30+removal-only|k4']['K20000']['diff_vs_base']:.2f} واحد درصد است. بهترین روش طبق قاعدهٔ ثبت‌شده (M5_B30+V2V، R=150، k=4، least-damage) به همین دلیل بهترین است.
5. **زمان واقعی:** نسخهٔ اصلی بهترین روش {FAST['slow']['median_s']:.1f} ثانیه در هر برش زمان می‌برد. نسخهٔ بهینه میانهٔ {f_w['median_s']:.2f} و صدک ۹۵ برابر {f_w['p95_s']:.2f} ثانیه دارد ({f_w['share_le_1s'] * 100:.0f}٪ برش‌ها ≤ ۱ ثانیه). با توقف زودهنگام میانه {f_e['median_s']:.2f} و صدک ۹۵ برابر {f_e['p95_s']:.2f} ثانیه است ({f_e['share_le_1s'] * 100:.0f}٪ برش‌ها ≤ ۱ ثانیه). پس هدف ۱ ثانیه فقط با توقف زودهنگام و تقریباً به‌دست می‌آید.

## سود با تصمیم fresh در برابر LS (موفقیت، اختلاف با M0 در همان ارزیاب)

{fresh_vs_ls()}

## اختلاف موفقیت برای هر بار (واحد درصد، H = Holm)

{per_load()}

## بررسی بیش‌برازش و حذف RB (افزوده بعد از دیدن نتایج)

تصمیم‌ها روی ۲۰۰ نمونه گرفته شده‌اند و همان حالت نهایی با نمونه‌های مستقل و با E_auth دوباره سنجیده شده است. ردیف «removal-only» یعنی حذف RB با least-damage بدون هیچ کمک‌کننده.

{holdout_table()}

## جدول کامل V2V

{v2v_grid()}

در جدول بالا گلوگاه V2V در خودروهای شکست‌خورده تقریباً هیچ‌وقت تعیین‌کننده نیست؛ بیشترین کاهش در جملهٔ UAV و V2I دیده می‌شود. زمان سلول‌های least-damage شامل جست‌وجوی حذف (حدود ۲۱۴ حل LP) است.

## بخش ج: زمان واقعی

زمان همهٔ روش‌ها در جدول‌های اصلی آمده است: یک پردازش تنها، ۲۵ برش از پیش انتخاب‌شده. روش بهینه‌شده طبق قاعدهٔ ثبت‌شده، روش غیرکنترلی با بیشترین موفقیت زیر LS و E_erg است: M5_B30+V2V، R=150، k=4، least-damage.

{fast_table()}

- **نسخهٔ بهینه** همان روش و همان قاعده‌ها را دارد. تغییرها: یک مدل HiGHS زنده برای هر برش که فقط درایه‌های تغییرکرده را عوض می‌کند و از پایهٔ قبلی شروع می‌کند، FIFO بدون حلقه، و حافظهٔ ظرفیت هر خودرو.
- **بررسی برابری:** هدف LP با LP اصلی حداکثر ۲e-9 اختلاف دارد و تأخیر و انرژی با ارزیاب اصلی حداکثر ۴e-16 و ۲e-13.
- **چرا جواب کمی فرق می‌کند:** LP جواب بهینهٔ یکتا ندارد (چند رأس با همان هدف). شروع گرم ممکن است به رأس دیگری برسد که FIFO آن را کمی متفاوت می‌بیند. نسخهٔ گرم در {f_w['frames_failed_identical']} از ۱۰۰ برش همان تعداد شکست را دارد؛ اختلاف میانگین موفقیت {f_w['success'] - f_w['orig_success_same_frames']:+.2f} واحد درصد است. حتی اختلاف ۱e-15 در نرخ‌ها نتیجهٔ نسخهٔ زودهنگام را ۰٫۱۴ واحد درصد جابه‌جا کرد. پس اختلاف‌های کمتر از حدود ۰٫۲ واحد درصد در این مدل نویز عددی‌اند.
- **توقف زودهنگام** عمداً جواب را عوض می‌کند، چون جست‌وجو زودتر می‌ایستد: موفقیت {f_e['success']:.2f}٪ در برابر {f_e['orig_success_same_frames']:.2f}٪.

## بخش ۰: بازرسی داده

- **در هر برش ذخیره شده:** موقعیت خودروها و پهپادها، بار، اتصال، `v2i_abs`، `v2u_pathloss`، فیدینگ سریع، تخصیص و توان.
- **ذخیره نشده:** جهت، سرعت و خط حرکت. جهت از جابه‌جایی بین برش‌ها استخراج شد؛ برای {aud['mobility']['share_unknown_direction'] * 100:.0f}٪ خودروها نامعلوم ماند (پیچ یا خروج از صحنه) و آنها کنار گذاشته شدند. بیشترین گام {aud['mobility']['max_step_m']:.1f} متر است، پس برش‌ها پشت‌سرهم و ۱ ثانیه‌ای هستند.
- **ثابت‌ها:** چرخهٔ CPU برای هر بیت ({aud['fields']['constants']['cycles_per_bit']}) و فرکانس محلی (0.5 GHz) ثابت کدند و برای هر خودرو جدا ذخیره نشده‌اند. بارها فقط ۰، ۰٫۵، ۱ و ۲ مگابیت‌اند.
- **کانال:**
  - `v2u_pathloss` از موقعیت‌ها با خطای {aud['channel_separation']['v2u_pathloss_recompute_max_err_dB']} دسی‌بل بازسازی شد. در کد، V2U سایه ندارد.
  - `v2i_abs` جمع افت مسیر و سایه است. باقی‌ماندهٔ آن بعد از کم کردن افت مسیر بازسازی‌شده میانگین {aud['channel_separation']['v2i_shadow_residual']['mean']:.2f} و انحراف معیار {aud['channel_separation']['v2i_shadow_residual']['std']:.2f} دسی‌بل دارد (نویسندگان: ۸) و همبستگی‌اش بین برش‌ها {aud['channel_separation']['v2i_shadow_frame_to_frame_corr']:.2f} است. پس سایه همان سایهٔ همبستهٔ کد است.
  - نرخ‌های ذخیره‌شده از «بازسازی + فیدینگ ذخیره‌شده» با خطای حداکثر {aud['channel_separation']['saved_rate_reproduction_max_err_Mbps']['v2u']:.0e} مگابیت بر ثانیه بازتولید شدند.

{idle_rows}

## نتیجهٔ assert ضمانت

- **همهٔ assertها گذشتند:** {g['asserts_passed']} در اجرای اصلی (۱۲۹ در هر برش) و ۳۲۲۵ در اجرای زمان‌سنجی.
- **پوشش:** M3، M4، M5، M6، C1 و همهٔ اجراهای V2V. با اصلاح ضمانت، M5 و M6 حالا هرگز زیر ارزیاب داخلی از M0 بدتر نیستند؛ در مرحلهٔ ۲ این در ۸ از ۳۰۰ اجرا نقض شده بود. M5 در حدود ۵٪ برش‌ها خود M0 را برگرداند.
- **ضمانت فقط روی ارزیاب داخلی است.** روی ارزیاب‌های دیگر تعداد برش‌هایی که طبق قاعدهٔ پذیرش بدتر از M0 شدند:

{guarantee_table()}

## انحراف‌ها و فرض‌ها

1. **نمونه‌های فیدینگ در E_erg:** یک مجموعهٔ ۲۰۰ تایی برای همهٔ خودروها و RBها مشترک است (در برنامه ثبت شده بود). با K=200 و علامت نویسندگان، خطای مونت‌کارلو در SNR پایین تا {mc['rayleigh_authors_sign']['max_rel_err'] * 100:.0f}٪ است (میانگین {mc['rayleigh_authors_sign']['mean_rel_err'] * 100:.1f}٪)، چون `1/|h|²` دم سنگین دارد. K تغییر نکرد.
2. **ارزیاب K=20000 (افزوده):** بعد از بازرسی بخش ۰ و پیش از اجرای اصلی اضافه شد، فقط برای M0، M1 و M5_B30. M5_B30 زیر آن {k2['success_loaded'] * 100:.2f}٪ است.
3. **بررسی نمونه‌های مستقل و «removal-only» (پس از دیدن نتایج):** اضافه شدند چون سود M5_B30 زیر K=20000 کمتر بود و least-damage با k=4 از k=2 بهتر درآمد. رأی فرضیه‌ها با قواعد ثبت‌شده و روی داده‌های اصلی داده شده و این بررسی‌ها آن را عوض نکرده‌اند.
4. **M6 افزوده:** M6 اجرا شد چون اصلاح ضمانت نامش را آورده بود، ولی در فرضیه‌ها نیست. زیر LS تقریباً برابر M5 است.
5. **M5 زیر LS:** گام M4 ندارد، چون انتخاب RB بدون فیدینگ بی‌معناست.
6. **آمار:** توابع آمار از `step2_stats.py` import نشدند، چون آن فایل هنگام import خروجی‌های مرحلهٔ ۲ را بازنویسی می‌کند. همان تعریف‌ها در `step3_stats.py` تکرار شدند. ارزیاب و روش‌ها از `step2_run.py` import شدند و `compute_rates` آن فقط در حافظه به یک توزیع‌کننده وصل شد.
7. **جهت و تماس:** برای برش ۰ از جابه‌جایی به برش ۱ استفاده شد، که اطلاعات آینده است. تماس با فرض سرعت ثابت بررسی شد و پیچ در طول برش مدل نشد. فاصله اقلیدسی است، پس خیابان موازی در شعاع R هم حساب می‌شود.
8. **سایدلینک:**
   - هر RB سایدلینک یک RB فرکانسی در هر دو شیار است. عدد نویز ۹ دسی‌بل.
   - توان بین RBها تقسیم نمی‌شود، مثل قرارداد نویسندگان.
   - زیر E_auth یک نمونهٔ فیدینگ Rayleigh با بذر ثابت برای هر برش ساخته شد، چون داده‌ها فیدینگ V2V ندارند.
9. **least-damage:** فقط با LP (بدون M2) و بدون کمک‌کننده رتبه‌بندی شد. این در برنامه بود؛ اثر جانبی‌اش در نکتهٔ ۴ آمده است.
10. **زمان‌سنجی:** روی ۲۵ برش از پیش انتخاب‌شده انجام شد، نه ۱۰۰، چون اجرای کامل تک‌پردازشی چند ساعت می‌گرفت. نسخهٔ بهینه روی همهٔ ۱۰۰ برش زمان‌سنجی شد. ستون `time_s` در `step3_per_frame.csv` از اجرای ۶‌پردازشی است و فقط کنترلی است.
11. **شروع گرم:** HiGHS از طریق `highspy` استفاده شد که در محیط بود. شروع گرم یعنی مدل زنده و پایهٔ حفظ‌شده، نه انتقال صریح پایه. حافظهٔ ظرفیت هر خودرو بعد از پروفایل اضافه شد. هیچ‌کدام پارامتری از روش را تغییر نمی‌دهند.
12. **ستون frozen:** (کسرهای offloading از تصمیم، نرخ از ارزیاب) در `step3_per_frame.csv` هست، ولی رأی‌ها بر اساس ارزیابی اصلی با حل دوبارهٔ LP است، مثل مرحلهٔ ۲.

## فایل‌ها

- **برنامه:** `step3_plan.md`.
- **کد:** `step3_common.py`، `step3_audit.py`، `step3_run.py`، `step3_stats.py`، `step3_holdout.py`، `step3_fast.py`، `step3_report.py`.
- **خروجی:** `step3_audit.json`، `step3_rows.jsonl`، `step3_per_frame.csv`، `step3_results.json`، `step3_holdout.json`، `step3_timing.jsonl`، `step3_fast*.json`.
- **لاگ‌ها:** `*.log`.
"""
with open(HERE / "step3_summary.md", "w", encoding="utf-8") as fh:
    fh.write(text)
print(len(text))
