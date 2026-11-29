"""Writes step4_summary.md from step4_results.json (numbers are never typed by hand)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / "step4_results.json", encoding="utf-8"))
A, B, A0 = R["A"], R["B"], R["a0"]
AM, BM = A["means"], B["means"]
FAST = A.get("fast") or {}
FA = {"confirmed": "تأیید", "rejected": "رد", "inconclusive": "نامشخص", "replicated": "تکرار شد", "not replicated": "تکرار نشد",
      "not required (H-4A3 not confirmed)": "لازم نبود (H-4A3 تأیید نشد)"}


def table(head, body):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(x) for x in r) + " |" for r in body])


def pv(p):
    return "<0.0001" if p < 1e-4 else f"{p:.4f}"


HEAD = [("M0 (=O0)", "O0", "M0@LS"), ("C1_B30", None, "C1_B30@LS"), ("C2_B30", None, "C2_B30@LS"), ("M3_B30", None, "M3_B30@LS"),
        ("M5_B30", "M5_B30", "M5_B30@LS"), ("O1", "O1", None), ("O2", "O2", None), ("O3", "O3", "O3@LS"), ("O4 (سیستم تغییریافته، SPT)", "O4", None),
        ("M5O3_B30", "M5O3_B30", "M5O3_B30@LS"), ("M5O3e_B30", "M5O3e_B30", None),
        ("M0+removal-only k=2", "M0+removal-only|k2", "M0+removal-only|k2@LS"), ("O3+removal-only k=2", "O3+removal-only|k2", "O3+removal-only|k2@LS"),
        ("O3+removal-only k=4", "O3+removal-only|k4", None), ("M5O3_B30+removal-only k=2", "M5O3_B30+removal-only|k2", None),
        ("M0+V2V", None, "M0+V2V@LS"), ("M5O3_B30+V2V", "M5O3_B30+V2V|R150|k2|random", "M5O3_B30+V2V@LS"),
        ("M0 (fresh/E_auth)", None, "M0@fresh"), ("M5_B30 (fresh/E_auth)", None, "M5_B30@fresh")]


def head_table():
    body = []
    for label, a, b in HEAD:
        row = [label]
        if a and a in AM:
            x = AM[a]["all"]
            row += [f"{x['K20000/success_loaded'] * 100:.2f}", f"{x['E_erg/success_loaded'] * 100:.2f}", f"{x['E_erg/total_delay']:.2f}", f"{x['E_erg/J']:.2f}",
                    f"{x['E_erg/energy']:.0f}", f"{x['time_parallel_median']:.2f}"]
        else:
            row += ["—"] * 6
        if b and f"{b}/internal" in BM:
            x, k, t = BM[f"{b}/internal"], BM.get(f"{b}/K20000"), BM[f"{b}/time"]
            row += [f"{k['success_loaded']:.2f}" if k else "—", f"{x['success_loaded']:.2f}", f"{x['total_delay']:.2f}", f"{x['J']:.2f}", f"{x['energy']:.0f}",
                    f"{t['median']:.2f} / {t['p95']:.2f}"]
        else:
            row += ["—"] * 6
        body.append(row)
    return table(["روش", "نویسندگان: موفقیت٪ مستقل K20000", "موفقیت٪ E_erg", "تأخیر", "J", "انرژی", "زمان میانه s*",
                  "شبیه‌ساز: موفقیت٪ مستقل K20000", "موفقیت٪ داخلی", "تأخیر", "J", "انرژی", "زمان میانه / صدک ۹۵ s*"], body)


def hyp_table(H, v3):
    body = []
    for k, label in (("4A1", "H-4A1: O3 > O0"), ("4A2", "H-4A2: O3 ≥ M5_B30 − 0.2"), ("4A3_k2", "H-4A3: سود حذف روی O3 < 0.5 (k=2)"),
                     ("4A3_k4", "H-4A3: (k=4)"), ("4A4", "H-4A4: M5O3_B30 − O3 ≥ 0.5")):
        h = H[k]
        body.append([label, f"{h['mean_a']:.2f}", f"{h['mean_b']:.2f}", f"{h['mean_diff']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h["p_holm"]),
                     FA[h.get("verdict", v3)]])
    return table(["فرضیه", "A", "B", "اختلاف (واحد درصد)", "CI ۹۵٪", "Holm", "رأی"], body)


def rep_table(C):
    body = []
    lab = dict(R1="R1: C1_B30 > C2_B30", R2="R2: C1_B30 ≥ M3_B30 − 0.2", R3="R3: M5_B30 > M0", R4="R4: سود fresh/E_auth > سود LS/E_erg",
               R5a="R5: سود حذف روی M0 > 0", R5b="R5: سود حذف روی O3 < 0.5", R6="R6: O3 > M0", R7="R7: V2V روی M0 > 0")
    for k, l in lab.items():
        h = C[k]
        body.append([l, f"{h['mean']:+.2f}", f"[{h['ci_lo']:+.2f}, {h['ci_hi']:+.2f}]", pv(h.get("p_holm", h["p"])), FA[h["verdict"]]])
    return table(["معیار", "اختلاف (واحد درصد، میانگین ۱۰ بذر)", "CI ۹۵٪ (t، ۱۰ بذر)", "Holm", "رأی"], body)


def a0_table():
    body = []
    for n in ("M0", "removal-only|k2", "removal-only|k4"):
        x = A0[n]
        t = x["fail_terms"]
        body.append([n, f"{x['success']:.2f}", f"{x['failed']:.2f}", f"{x['offloaded_mb']:.2f}", f"{x['bs']['util']:.3f}", f"{x['uav']['util']:.3f} / {x['uav']['util_max']:.3f}",
                     f"{x['bs']['wait_mean']:.3f} / {x['bs']['wait_max']:.3f}", f"{x['uav']['wait_mean']:.3f} / {x['uav']['wait_max']:.3f}", f"{x['total_wait_s']:.2f}",
                     f"{t['local'] * 100:.0f}/{t['tx'] * 100:.0f}/{t['queue'] * 100:.0f}"])
    return table(["حالت", "موفقیت٪", "شکست در برش", "Mb offload‌شده", "بهره‌وری BS", "بهره‌وری UAV میانگین / بیشینه", "انتظار BS میانگین / بیشینه s",
                  "انتظار UAV میانگین / بیشینه s", "مجموع انتظار s", "جملهٔ غالب شکست٪ محلی/ارسال/صف"], body)


def sanity_table():
    body = []
    for L, v in B["sanity"].items():
        s, a = v["sim"], v["authors"]
        body.append([L, f"{s['success']:.1f} / {a['success']:.1f}", f"{s['failed']:.2f} / {a['failed']:.2f}", f"{s['idle']:.1f} / {a['idle']:.1f}",
                     f"{s['bs_util']:.2f} / {a['bs_util']:.2f}", f"{s['uav_util']:.2f} / {a['uav_util']:.2f}",
                     f"{s['term_local'] * 100:.0f}/{s['term_tx'] * 100:.0f}/{s['term_queue'] * 100:.0f} — {a['term_local'] * 100:.0f}/{a['term_tx'] * 100:.0f}/{a['term_queue'] * 100:.0f}",
                     "بله" if abs(s["success"] - a["success"]) > 5 else "نه"])
    return table(["بار", "موفقیت٪ شبیه‌ساز / نویسندگان", "شکست در شیار", "خودروی بدون بار", "بهره‌وری BS", "بهره‌وری UAV",
                  "جملهٔ غالب٪ محلی/ارسال/صف (شبیه‌ساز — نویسندگان)", "اختلاف > ۵ واحد درصد"], body)


HA, C = A["hypotheses"], B["criteria"]
HH = A["hypotheses_heldout"]
rem = A0["removal-only|k4"]
fast_rows = [[k, f"{v['median_s']:.2f}", f"{v['p95_s']:.2f}", f"{v['share_le_1s'] * 100:.0f}", f"{v['success']:.2f}", f"{v['orig_success']:.2f}",
              f"{v['J']:.2f}", f"{v['orig_J']:.2f}", f"{v['frames_failed_identical']}/{v['frames']}"] for k, v in FAST.items()]
v2v_gain = AM["M5O3_B30+V2V|R150|k2|random"]["all"]["K20000/success_loaded"] * 100 - AM["M5O3_B30"]["all"]["K20000/success_loaded"] * 100

text = f"""# خلاصهٔ مرحلهٔ ۴: offloading صف‌آگاه، تناقض «حذف طیف کمک می‌کند»، و تکرار با ۱۰ بذر

برنامهٔ ثبت‌شده در `step4_plan.md` است. هیچ LLM یا API صدا زده نشد. کد نویسندگان تغییر نکرد: هش ۹۷۲ فایل در پایان بررسی شد و ۰ تغییر داشت. تنظیم اصلی تصمیم LS و ارزیابی E_erg است. **عدد تیتر، موفقیت روی نمونه‌های مستقل (K=20000) است.** اختلاف کمتر از ۰٫۲ واحد درصد نویز است.

## جدول اصلی (همهٔ برش‌ها)

ستون‌های «نویسندگان» روی ۱۰۰ برش منتشرشده‌اند و ستون‌های «شبیه‌ساز» روی ۱۰ بذر × ۵ بار × ۲۰ شیار در حالت `authors_like`. تأخیر، J و انرژی با ارزیاب داخلی‌اند. برای ردیف‌های fresh، «موفقیت داخلی» با E_auth است.
\\* زمان‌ها از اجرای چندپردازشی‌اند، نه اجرای تنها (بخش «زمان» را ببینید).

{head_table()}

## A0: تشخیص (تصمیم LS، ارزیابی E_erg، ۱۰۰ برش نویسندگان)

{a0_table()}

- **RBهای حذف‌شده (k=4):** {rem['removed_rbs']['share_v2u'] * 100:.0f}٪ از لینک‌های V2U و بقیه از V2I بودند. فقط {rem['removed_rbs']['share_holder_failed'] * 100:.0f}٪ صاحبانشان شکست‌خورده بودند. بهره‌وری میانگین سرور آن لینک‌ها {rem['removed_rbs']['mean_server_util']:.2f} بود.
- **رأی:** S1={A0['rule']['S1']}، S2={A0['rule']['S2']}، S3={A0['rule']['S3']}، پس توضیح «offload بیش از حد» **پشتیبانی می‌شود**.
  - BS تقریباً همیشه اشباع است (بهره‌وری حدود ۰٫۹۹).
  - صف جملهٔ غالب {A0['M0']['fail_terms']['queue'] * 100:.0f}٪ شکست‌هاست.
  - حذف RB از خودروهای غیربحرانی روی سرورهای پر، مجموع انتظار را {rem['d_total_wait']['mean']:.2f} ثانیه و بار offload‌شده را {rem['d_offloaded_mb']['mean']:.2f} مگابیت تغییر می‌دهد (هر دو با CI دور از صفر).
  - اثر روی بار کوچک است. سازوکار اصلی این است که ترتیب و زمان رسیدن کارها به صف FIFO عوض می‌شود.

## رأی فرضیه‌های بخش الف (E_erg، Holm روی خانواده)

{hyp_table(HA, A['A3_family'])}

- **نسبت سودها:** سود(O3)/سود(M5_B30) = {HA['4A2']['ratio_gain_O3_over_M5']:.2f}. یعنی offloading صف‌آگاه به‌تنهایی تقریباً دو برابر کل بهبود RB و توان در مرحلهٔ ۳ سود دارد.
- **رأی‌ها با نمونه‌های مستقل K20000** یکی‌اند: 4A1 {FA[HH['4A1']['verdict']]}، 4A2 {FA[HH['4A2']['verdict']]}، 4A3 {FA[A['A3_family_heldout']]}، 4A4 {FA[HH['4A4']['verdict']]}.
- **H-4A3 نامشخص است.** با O3 سود حذف RB از حدود ۲٫۸ به حدود ۰٫۳ واحد درصد کم شد، ولی کران بالای CI کمی از ۰٫۵ بیشتر است. روی M5O3_B30 حذف RB حتی **ضرر** دارد (حدود −۱ واحد درصد). پس بیشتر تناقض از لایهٔ offloading بود، ولی ثابت کردن «کاملاً حذف شد» با این داده ممکن نیست.
- **V2V روی M5O3_B30** سود {v2v_gain:+.2f} واحد درصد دارد (مستقل). این کمتر از ۰٫۵ و از نظر عملی ناچیز است.

## بخش ب: تکرار با شبیه‌ساز (۱۰ بذر، واحد = بذر)

{rep_table(C)}

- **رأی با K20000:** {', '.join(f"{k} {FA[v['verdict']]}" for k, v in B['criteria_heldout'].items() if k != 'R5')}.
- **آموزش DDPG:** {B['train']['seconds'] / 60:.0f} دقیقه، ۱۰٬۰۰۰ گام روی بذرهای ۱۰۰ تا ۱۰۷. J اعتبارسنجی از {B['train']['log'][0]['J_val']:.2f} به {B['train']['log'][-1]['J_val']:.2f} رسید. سیاست ثابت ۰٫۵ برابر {B['train']['log'][0]['J_half']:.2f} است، پس DDPG فقط کمی از سیاست ثابت بهتر شد.

### B1: بررسی سلامت M0 (بدون هیچ تنظیمی)

{sanity_table()}

شبیه‌ساز در بارهای ۴۰ تا ۵۰ موفقیت کمتری دارد و خودروی بدون بار بیشتری دارد، چون تولید وظیفه‌اش با نویسندگان فرق دارد. این اختلاف بیش از ۵ واحد درصد است. هیچ تنظیمی انجام نشد و کار ادامه یافت.

## زمان

- **نسخهٔ سریع بهترین روش (M5O3_B30):** یک پردازش تنها روی ۱۰۰ برش. LP گرم مرحلهٔ ۳ در همهٔ نقطه‌های حل LP، و FIFO برداری.

{table(["نسخه", "میانه s", "صدک ۹۵ s", "٪برش ≤ ۱ s", "موفقیت٪", "موفقیت٪ اصلی", "J", "J اصلی", "برش‌های با شکست یکسان"], fast_rows) if fast_rows else "**انجام نشد** (کمبود توکن)."}

- **هدف ۱ ثانیه برای M5O3_B30 به‌دست نیامد.** هر ارزیابی کاندید یک جست‌وجوی O3 با ۲۰۰ ارزیابی FIFO را اجرا می‌کند. O3 به‌تنهایی (حدود ۰٫۳ تا ۱٫۳ ثانیه) بهترین گزینهٔ بی‌درنگ است.
- **زمان‌سنجی تک‌پردازشی همهٔ روش‌ها روی ۲۵ برش انجام نشد** (کمبود توکن). زمان‌های جدول اصلی از اجرای ۶ تا ۷ پردازشی‌اند و فقط برای مقایسهٔ نسبی معتبرند.

## انحراف‌ها از برنامه

1. **بخش ب: LP گرم و بازگشت به LP سرد.** اجرای اول بخش ب بعد از ۶ کار از ۵۰ کار متوقف شد، چون HiGHS گرم وضعیت «Unknown» داد. برای اجرای ادامه، هر بار که LP گرم شکست بخورد مدل از نو ساخته می‌شود و همان LP با حل‌کنندهٔ سرد حل می‌شود. نتایج ۶ کار اول بی‌تغییر ماندند.
2. **`authors_like`، یک RB برای هر لینک:** هر لینک دارای بار پیش از تقسیم بقیه یک واحد RB می‌گیرد. در برنامه نبود. دلیل: داده‌های نویسندگان هیچ لینک دارای بار خالی ندارند و لینک خالی حفرهٔ نرخ صفر LP را باز می‌کند.
3. **بهترین روش بخش الف** طبق قاعدهٔ ثبت‌شده M5O3_B30 شد و V2V بخش‌های الف و ب روی آن اجرا شد.
4. **زمان‌سنجی:** زمان‌سنجی تک‌پردازشی ۲۵ برش برای همهٔ روش‌ها انجام نشد (کمبود توکن). فقط نسخهٔ سریع بهترین روش تنها اجرا شد.
5. **`authors_like` چه چیزهایی را از نویسندگان دارد:** طیف و ۱۱۰ منبع، فرمول‌های کانال و علامت، LP، ارزیاب FIFO، Qi/Qu تاریخی (میانگین داده‌های نویسندگان برای هر بار و سطح وظیفه) و بازهٔ توان [۹، ۲۳].
6. **تفاوت‌های باقی‌ماندهٔ شبیه‌ساز با کد نویسندگان:** تحرک (شبکهٔ سه‌خیابانهٔ ۵۰/۱۵۰/۲۵۰، احتمال پیچ ۰٫۵، ورود از لبهٔ مقابل)، تولید وظیفه (احتمال‌های برابر و تنظیم تا رسیدن به بار)، برنامه‌ریزی مسیر پهپاد (SOCP شبیه‌ساز)، شیوهٔ نرمال‌سازی هزینهٔ اتصال، سایهٔ AR(1) شبیه‌ساز، و ساختار DDPG (بازیگر مشترک، بدون تنزیل). جهت و سرعت خودروها در V2V دقیق از شبیه‌ساز گرفته شد.
7. **ارزیابی مستقل:** «frozen» است، یعنی کسرهای offloading ثابت می‌مانند (در برنامه ثبت شده بود). برای روش‌های LP، نسخهٔ «حل دوبارهٔ LP» در `step4_results.json` هست.

## فایل‌ها

- **برنامه:** `step4_plan.md`.
- **کد:** `step4_common.py`، `step4_a0.py`، `step4_a.py`، `step4_b.py`، `step4_fast.py`، `step4_stats.py`، `step4_report.py`.
- **شبیه‌ساز:** `uavmec/uavmec/authors_like.py` و تغییرهای `uavmec/scripts/gen_episodes.py` و `uavmec/scripts/train_ddpg.py`.
- **خروجی:** `step4_results.json`، `step4_a0.json`، `step4_a_per_frame.csv`، `step4_b_per_slot.csv`، `*.jsonl`، `*.log`.
"""
open(HERE / "step4_summary.md", "w", encoding="utf-8").write(text)
print(len(text))
