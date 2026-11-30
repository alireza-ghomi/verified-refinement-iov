# Comparison figures of the paper. Every number below is copied
# from paper_tables_v5.md, numbers.tex (main table) or numbers_extra.tex; the source
# is named next to each block. Nothing is estimated.
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
plt.rcParams.update({"font.family":"serif","font.serif":["DejaVu Serif"],"mathtext.fontset":"dejavuserif",
    "font.size":8.5,"axes.labelsize":8.5,"xtick.labelsize":8,"ytick.labelsize":8,"legend.fontsize":7.5,
    "axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":"#52514e","axes.linewidth":0.6,
    "xtick.color":"#52514e","ytick.color":"#52514e","axes.labelcolor":"#0b0b0b",
    "grid.color":"#e4e3df","grid.linewidth":0.5,"pdf.fonttype":42})
BLUE,ORANGE,AQUA,YELLOW,GRAY="#2a78d6","#eb6834","#1baf7a","#eda100","#8a8984"
INK,INK2="#0b0b0b","#52514e"
out="figures/"
W=3.45
def save(fig,name):
    fig.savefig(out+name+".pdf"); fig.savefig(out+name+".png",dpi=200); plt.close(fig)
def mk(ax,x,y,c,m="o",s=5):
    ax.plot([x],[y],ls="none",marker=m,ms=s,color=c,mec="white",mew=0.8,zorder=3)

# fig_pareto: success vs decision time (published frames, K20000)
# main table (numbers.tex, \PM): succ, tmed ; step5b (numbers_extra): C1 94.79, M3 94.91, L1, L0
P=[("O0",0.012,90.65,"lp",(-4,-9),"right"),("B1$'$",0.019,90.65,"lp",(2,-9),"left"),("O1",0.021,90.89,"lp",(4,3),"left"),
   ("O2",0.047,92.26,"lp",(4,-3),"left"),
   ("O3",0.131,94.52,"ver",(-4,4),"right"),("$B_2'$ (grid 0.2)",0.306,95.43,"ver",(-5,3),"right"),
   ("$B_2'$ (grid 0.1)",0.932,96.13,"ver",(-5,2),"right"),("M5O3@1s",1.0,95.44,"ver",(5,-9),"left"),
   ("C1",0.32,94.79,"ver",(4,-8),"left"),("M3",0.32,94.91,"ver",(4,2),"left"),
   ("L1",12.2,94.83,"llm",(0,5),"center"),("L0",19.1,90.04,"llm",(-5,4),"right")]
col={"lp":GRAY,"ver":BLUE,"llm":ORANGE}
fig,ax=plt.subplots(figsize=(W,2.1)); ax.grid(True,axis="y")
ax.axvline(1.0,color="#b9b8b1",lw=0.8,ls=":"); ax.text(1.05,89.75,"1-s slot",fontsize=7.2,color=INK2,va="bottom")
ax.axhline(90.65,color=GRAY,lw=0.8,ls=(0,(4,2)),zorder=1)
for n,t,s,g,(dx,dy),ha in P:
    mk(ax,t,s,col[g],m={"lp":"^","ver":"o","llm":"s"}[g])
    ax.annotate(n,(t,s),xytext=(dx,dy),textcoords="offset points",fontsize=7.2,ha=ha,color=INK)
ax.set_xscale("log"); ax.set_xlim(0.008,40); ax.set_ylim(89.5,96.8)
ax.set_xticks([0.01,0.1,1,10]); ax.set_xticklabels(["0.01","0.1","1","10"]); ax.minorticks_off()
ax.set_xlabel("Median decision time per slot (s)"); ax.set_ylabel("Success rate (%)")
h=[plt.Line2D([],[],ls="none",marker=m,color=c,mec="white",ms=5,label=l) for m,c,l in
   [("^",GRAY,"LP queue model"),("o",BLUE,"Verified search"),("s",ORANGE,"LLM in the loop")]]
ax.legend(handles=h,loc="lower right",frameon=False,bbox_to_anchor=(1.0,0.12))
fig.tight_layout(pad=0.3); save(fig,"fig_pareto")

# fig_missred: share of deadline misses removed, both datasets
# main table: succ (auth, sim). share = 1 - (100-S)/(100-S_O0)
S={"O1":(90.89,81.38),"B1$'$":(90.65,80.27),"O2":(92.26,83.74),"O3":(94.52,89.30),
   "M5O3@1s":(95.44,90.32),"$B_2'$ (0.2)":(95.43,90.90),"$B_2'$ (0.1)":(96.13,92.01)}
S0=(90.65,80.24)
names=list(S); y=np.arange(len(names)); bh=0.36
fig,ax=plt.subplots(figsize=(W,2.0)); ax.grid(True,axis="x")
for k,(lab,c,off) in enumerate([("Published frames",BLUE,-bh/2-0.02),("Re-implemented simulator",ORANGE,bh/2+0.02)]):
    v=[100*(1-(100-S[n][k])/(100-S0[k])) for n in names]
    ax.barh(y+off,v,height=bh,color=c,label=lab,edgecolor="white",linewidth=0.6)
    for yy,vv in zip(y+off,v):
        ax.text(vv+0.8,yy,f"{max(vv,0):.0f}",va="center",fontsize=6,color=INK)
ax.set_yticks(y); ax.set_yticklabels(names); ax.set_xlim(0,70)
ax.set_xlabel("Deadline misses removed relative to O0 (%)")
ax.legend(loc="lower right",frameon=False)
fig.tight_layout(pad=0.3); save(fig,"fig_missred")

# fig_energy: success vs energy (published frames)
# main table E,succ; numbers_extra: O3eps0, O3eps005, M5O3eps0
E=[("O0",1163,90.65,"lp",(5,-3)),("O1",1174,90.89,"lp",(5,-3)),("O2",1163,92.26,"lp",(5,-3)),
   ("O3",1213,94.52,"ver",(5,-3)),("M5O3@1s",1210,95.44,"ver",(-4,4)),
   ("$B_2'$ (0.1)",1241,96.13,"ver",(-4,4)),("$B_2'$ (0.2)",1251,95.43,"ver",(5,-8)),
   ("O3, $\\varepsilon$=0",1145,93.46,"cap",(5,-8)),("O3, $\\varepsilon$=0.05",1182,94.01,"cap",(5,-6)),
   ("M5O3, $\\varepsilon$=0",1143,95.13,"cap",(5,3))]
cc={"lp":GRAY,"ver":BLUE,"cap":AQUA}
fig,ax=plt.subplots(figsize=(W,2.0)); ax.grid(True)
ax.axvline(1163,color=GRAY,lw=0.8,ls=(0,(4,2)),zorder=1)
ax.text(1164,96.55,"O0 energy",fontsize=7.2,color=INK2,va="top")
for n,e,s,g,(dx,dy) in E:
    mk(ax,e,s,cc[g],m={"lp":"^","ver":"o","cap":"D"}[g],s=5 if g!="cap" else 4.5)
    ax.annotate(n,(e,s),xytext=(dx,dy),textcoords="offset points",fontsize=7.2,
                ha="right" if dx<0 else "left",color=INK)
ax.set_xlim(1125,1275); ax.set_ylim(90,96.7)
ax.set_xlabel("Energy per slot (units of the reference model)"); ax.set_ylabel("Success rate (%)")
hh=[plt.Line2D([],[],ls="none",marker=m,color=c,mec="white",ms=5,label=l) for m,c,l in
   [("^",GRAY,"LP queue model"),("o",BLUE,"Verified, uncapped"),("D",AQUA,"Verified, energy cap")]]
ax.legend(handles=hh,loc="lower right",frameon=False)
fig.tight_layout(pad=0.3); save(fig,"fig_energy")

# fig_llm: LLM arms, three runs: (a) gains, (b) decision time
# paper_tables_v5.md 6c rows (K20000); numbers_extra: L1_tmed/_tp95 per run, C1_tmed/_tp95
R=["Run 1","Run 2","Run 3","Pooled"]
L0=[(-0.60,-0.99,-0.19),(-0.85,-1.30,-0.37),(-0.65,-1.07,-0.21),(-0.70,-1.08,-0.30)]
L1=[(0.05,-0.18,0.27),(0.17,-0.07,0.42),(0.04,-0.16,0.24),(0.09,-0.07,0.25)]
fig,(a,b)=plt.subplots(1,2,figsize=(W,2.0),gridspec_kw={"width_ratios":[1.25,1]})
a.grid(True,axis="x"); a.axvline(0,color=INK2,lw=0.7)
a.axvspan(-0.2,0.2,color="#f0efec",zorder=0)
yy=np.arange(4)[::-1]
for lab,c,m,dat,off in [("L0 $-$ O0",ORANGE,"s",L0,0.13),("L1 $-$ C1",BLUE,"o",L1,-0.13)]:
    for y_,(d,lo,hi) in zip(yy,dat):
        a.plot([lo,hi],[y_+off]*2,color=c,lw=1.8,solid_capstyle="round")
        mk(a,d,y_+off,c,m=m,s=4.3)
    a.plot([],[],color=c,marker=m,lw=1.8,ms=4,mec="white",label=lab)
a.set_yticks(yy); a.set_yticklabels(R); a.set_xlim(-1.45,0.75)
a.set_ylim(-1.15,3.45); a.set_xlabel("Difference (pp), 95% CI"); a.legend(loc="lower left",frameon=False,fontsize=7.2,ncol=2,bbox_to_anchor=(-0.04,-0.05),columnspacing=0.6,handlelength=1.4)
a.set_title("(a) Success",fontsize=8,color=INK)
tm=[12.2,19.7,25.9]; tp=[20.6,39.5,48.5]
xb=np.arange(3); b.grid(True,axis="y")
b.bar(xb-0.18,tm,width=0.34,color=BLUE,label="median",edgecolor="white")
b.bar(xb+0.18,tp,width=0.34,color="#86b6ef",label="95th pct.",edgecolor="white")
b.axhline(0.32,color=GRAY,lw=1,ls=(0,(4,2))); b.text(3.05,0.36,"C1",fontsize=7.2,color=INK2,ha="right",va="bottom")
b.axhline(1.0,color="#b9b8b1",lw=0.8,ls=":"); b.text(3.05,1.1,"1 s",fontsize=7.2,color=INK2,ha="right",va="bottom")
b.set_yscale("log"); b.set_ylim(0.2,250); b.set_xlim(-0.5,3.1); b.set_yticks([0.3,1,3,10,30,100]); b.set_yticklabels(["0.3","1","3","10","30","100"]); b.minorticks_off(); b.set_xticks(xb); b.set_xticklabels(["1","2","3"])
b.set_xlabel("Run"); b.set_ylabel("L1 time per slot (s)"); b.legend(loc="upper left",frameon=False,fontsize=7.2)
b.set_title("(b) Decision time",fontsize=8,color=INK)
fig.tight_layout(pad=0.3,w_pad=0.8); save(fig,"fig_llm")

# fig_ratemodel: rate-model sensitivity (simulator, 10 seeds)
# numbers_extra rs_* (step6b part E)
M=["O3","M5O3@1s","$B_2'$","B1$'$"]
V={"Reference":[9.05,10.08,11.77,0.02],"Power split":[9.36,9.92,12.10,0.04],"SE cap 7.4":[6.46,6.98,9.07,0.02]}
x=np.arange(4); bw=0.26
fig,ax=plt.subplots(figsize=(W,1.85)); ax.grid(True,axis="y")
for k,(lab,c) in enumerate(zip(V,[BLUE,AQUA,YELLOW])):
    ax.bar(x+(k-1)*(bw+0.02),V[lab],width=bw,color=c,label=lab,edgecolor="white",linewidth=0.6)
ax.set_xticks(x); ax.set_xticklabels(M); ax.set_ylabel("Success gain over O0 (pp)")
ax.set_ylim(0,16.5); ax.legend(loc="upper left",frameon=False,ncol=3,fontsize=7.2,columnspacing=0.8,handlelength=1.2)
ax.text(3,0.6,"$\\approx$0",ha="center",fontsize=7.2,color=INK)
fig.tight_layout(pad=0.3); save(fig,"fig_ratemodel")
print("ok")

# fig_structure: structured vs random search (step7_figdata.json, step7_results.json)
import json
fd=json.load(open("../analysis/step7/step7_figdata.json"))
L=["30","35","40","45","50"]
fig,(a,b)=plt.subplots(1,2,figsize=(W,1.95),gridspec_kw={"width_ratios":[1,1.15]})
a.grid(True,axis="y"); a.axhline(0,color=INK2,lw=0.7)
for key,lab,c,m in [("sim","Simulator",ORANGE,"s"),("authors","Published frames",BLUE,"o")]:
    g=[fd[key]["O3-from-O0"]["by_load"][l]-fd[key]["R-off"]["by_load"][l] for l in L]
    a.plot([int(l) for l in L],g,color=c,lw=1.8,marker=m,ms=4,mec="white",mew=0.7,label=lab)
a.set_xticks([30,35,40,45,50]); a.set_xlabel("Load (Mb per slot)"); a.set_ylabel("O3 $-$ R-off (pp)")
a.set_ylim(-1,6.6); a.set_yticks([0,2,4,6]); a.legend(loc="upper left",frameon=False,fontsize=7.2,handlelength=1.4)
a.set_title("(a) Advantage by load",fontsize=8,color=INK)
pct=np.arange(85,100)
b.grid(True)
for key,lab,c,ls in [("O0","O0",GRAY,(0,(4,2))),("R-off","R-off",AQUA,"-"),("O3-from-O0","O3",BLUE,"-")]:
    x=np.array(fd["authors"][key]["delay_cdf_x"])[pct]
    b.plot(x,pct,color=c,lw=1.8,ls=ls,label=lab)
b.axvline(1.0,color="#b9b8b1",lw=0.8,ls=":")
b.set_xlabel("Completion time (s)"); b.set_ylabel("Percentile of vehicles")
b.set_xlim(0.8,1.7); b.set_ylim(85,99.5); b.set_yticks([85,90,95,99]); b.legend(loc="lower right",frameon=False,fontsize=7.2)
b.set_title("(b) Tail (published)",fontsize=8,color=INK)
fig.tight_layout(pad=0.3,w_pad=0.8); save(fig,"fig_structure")
print("ok9")
