"""Regenerate the README figure from this repository's versioned CSV tables (Matplotlib)."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
GREEN, BLUE, ORANGE, GRAY, INK = "#137064", "#376a83", "#b1562c", "#99a9ad", "#16383f"


def rows(filename):
    with (ROOT / "data" / filename).open(newline="") as source:
        return list(csv.DictReader(source))


def axes_style(axis):
    axis.spines[:].set_visible(False)
    axis.tick_params(length=0, colors=INK, labelsize=10, pad=5)
    axis.set_axisbelow(True)
    axis.grid(axis="x", color="#dce6e5", linewidth=0.7)


def finish(fig, output):
    fig.savefig(ROOT / "figures" / output, dpi=155, facecolor="white", metadata={"Software": "Matplotlib"})
    plt.close(fig)

lookup = {r["source"]: r for r in rows("additional_loghub.csv")}
names = ["OpenSSH","HDFS","OpenStack"]
fig, ax = plt.subplots(figsize=(9.0,3.65))
fig.subplots_adjust(left=.14,right=.97,top=.68,bottom=.22)
fig.text(.028,.91,"Template coding depends on the message family",size=19,weight="bold",color=INK)
fig.text(.028,.804,"2,000 messages per source · same JSONL wrapper · complete, byte-exact archives",size=10.8,color=INK)
axes_style(ax)
for label,ref,offset,color in (("Direct XZ-6","xz_bytes",-.16,GREEN),("Direct Zstandard-19","zstd19_bytes",.16,BLUE)):
    positions=[i+offset for i in range(3)]
    values=[100 * (int(lookup[k]["template_bytes"])/int(lookup[k][ref])-1) for k in names]
    ax.barh(positions,values,height=.27,label=label,color=color)
    for y,n in zip(positions,values):
        ax.text(n+(.55 if n>0 else -.55),y,f"{n:+.2f}%",va="center",ha="left" if n>0 else "right",color=INK,fontsize=9)
ax.set_yticks(range(3),names)
ax.invert_yaxis()
ax.set_xlim(-34,34)
ax.axvline(0,color=INK,linewidth=1)
ax.set_xlabel("Change in M11 template archive size versus each baseline (%)",color=INK)
ax.legend(loc="upper center",bbox_to_anchor=(.5,-.29),ncol=2,frameon=False,fontsize=9)
finish(fig,"template-effects.png")
