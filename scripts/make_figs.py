# Figures rebuilt from numbers in step5_summary.md (anytime) and step6_summary.md (scalability, part C).
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family":"serif","font.serif":["DejaVu Serif"],"mathtext.fontset":"dejavuserif",
    "font.size":8.5,"axes.labelsize":8.5,"xtick.labelsize":8,"ytick.labelsize":8,"legend.fontsize":7.5,
    "axes.spines.top":False,"axes.spines.right":False,"axes.edgecolor":"#52514e","axes.linewidth":0.6,
    "xtick.color":"#52514e","ytick.color":"#52514e","axes.labelcolor":"#0b0b0b",
    "grid.color":"#e4e3df","grid.linewidth":0.5,"pdf.fonttype":42})
BLUE,ORANGE,GRAY="#2a78d6","#eb6834","#8a8984"
out="figures/"

# fig_anytime: anytime curve (K20000, published frames)
T=[0.1,0.25,0.5,1.0,2.0]
m5=[94.07,94.80,94.94,95.44,95.71]
o3=[94.14,94.52,94.52,94.52,94.52]
o0=90.65
fig,ax=plt.subplots(figsize=(3.45,1.85))
ax.grid(True,axis="y")
ax.axhline(o0,color=GRAY,lw=1.2,ls=(0,(4,2)))
ax.axvline(1.0,color="#b9b8b1",lw=0.8,ls=":")
ax.text(1.0,90.9,"1-s slot",ha="center",va="bottom",fontsize=7,color="#52514e",
        bbox=dict(fc="white",ec="none",pad=0.5))
ax.plot(T,m5,color=BLUE,lw=2,marker="o",ms=4.5,mec="white",mew=0.8,label="M5O3 (time-limited)")
ax.plot(T,o3,color=ORANGE,lw=2,marker="s",ms=4.2,mec="white",mew=0.8,label="O3")
ax.set_xscale("log"); ax.set_xticks(T); ax.set_xticklabels(["0.1","0.25","0.5","1","2"])
ax.minorticks_off()
ax.set_xlabel("Time limit per slot (s)"); ax.set_ylabel("Success rate (%)")
ax.set_ylim(90,96.4)
ax.text(2.0,m5[-1]+0.25,"M5O3",color="#0b0b0b",fontsize=7,ha="right",va="bottom")
ax.text(2.0,o3[-1]-0.3,"O3",color="#0b0b0b",fontsize=7,ha="right",va="top")
ax.text(0.1,o0+0.15,"O0 (reference)",color="#52514e",fontsize=7,ha="left",va="bottom")
ax.legend(loc="center right",frameon=False,bbox_to_anchor=(1.0,0.45))
fig.tight_layout(pad=0.3); fig.savefig(out+"fig_anytime.pdf"); fig.savefig(out+"fig_anytime.png",dpi=200)

# fig_scalability: scalability (simulator, 5 seeds x 20 slots)
N=[30,50,75,100]
data={3:{"O0":[92.3,73.2,61.9,49.3],"O3":[96.5,75.5,62.8,50.5],"M5O3@1s":[98.4,77.7,63.1,50.6]},
      5:{"O0":[94.3,87.1,68.0,55.1],"O3":[98.4,90.2,70.5,57.7],"M5O3@1s":[99.7,91.6,70.8,57.6]},
      8:{"O0":[94.4,94.0,74.7,64.5],"O3":[99.3,96.5,80.2,69.2],"M5O3@1s":[100.0,97.4,80.4,69.2]}}
fig,axs=plt.subplots(1,3,figsize=(7.1,1.85),sharey=True)
for ax,U in zip(axs,[3,5,8]):
    d=data[U]; ax.grid(True,axis="y")
    ax.plot(N,d["O0"],color=GRAY,lw=1.5,ls=(0,(4,2)),marker="^",ms=4,mec="white",mew=0.6,label="O0 (reference)")
    ax.plot(N,d["O3"],color=ORANGE,lw=2,marker="s",ms=4,mec="white",mew=0.6,label="O3")
    ax.plot(N,d["M5O3@1s"],color=BLUE,lw=2,marker="o",ms=4.3,mec="white",mew=0.6,label="M5O3@1s")
    ax.set_title(f"{U} UAVs",fontsize=8,color="#0b0b0b")
    ax.set_xticks(N); ax.set_xlabel("Number of vehicles")
axs[0].set_ylabel("Success rate (%)"); axs[0].set_ylim(45,102)
axs[2].legend(loc="lower left",frameon=False,fontsize=7.2)
fig.tight_layout(pad=0.3,w_pad=1.0); fig.savefig(out+"fig_scalability.pdf"); fig.savefig(out+"fig_scalability.png",dpi=200)
print("ok")
