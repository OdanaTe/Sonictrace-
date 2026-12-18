"""Plot normalized pitches for the published detector outputs (no raw media)."""
from pathlib import Path
import csv,json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parent
folder=root/"fixtures"/"Jet_airliner_overhead"
report=json.loads((folder/"report.json").read_text())
ids=[t["id"] for t in report["traces"] if t["shape"]=="falling"]
tracks={i:[] for i in ids}
with (folder/"traces.csv").open(newline="") as f:
    for p in csv.DictReader(f):
        i=int(p["trace_id"])
        if i in tracks: tracks[i].append((float(p["time_s"]),float(p["frequency_hz"])))
fig,ax=plt.subplots(figsize=(9,4.6),layout="constrained")
colors=["#185F9B","#D97912","#38855B","#8A4EA8","#AE3542"]
for (i,pairs),color in zip(tracks.items(),colors):
    x,y=np.array(pairs).T
    pitch=1200*np.log2(y/np.median(y[:min(10,len(y))]))
    split=np.flatnonzero(np.diff(x)>0.375)+1
    for j,(xx,yy) in enumerate(zip(np.split(x,split),np.split(pitch,split))):
        ax.plot(xx,yy,label=f"Trace {i}" if j==0 else None,color=color,linewidth=1.5,marker="." if len(xx)==1 else None)
ax.axvline(20,color="#555555",ls="--",lw=1.2)
ax.text(20.3, .96,"Approximate aircraft onset lower bound",transform=ax.get_xaxis_transform(),va="top",fontsize=9,color="#555555")
ax.set(xlabel="Recording time (s)",ylabel="Relative pitch (cents)",title="Five falling candidates show linked pitch movement")
ax.legend(loc="lower left",ncol=2,frameon=False)
ax.grid(alpha=.18)
fig.savefig(root/"jet-track-comovement.png",dpi=160)
