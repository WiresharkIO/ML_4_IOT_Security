from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "outputs"
    / "dataset_analysis"
)

INVENTORY_DIR = OUTPUT_DIR / "inventory"
COVERAGE_DIR = OUTPUT_DIR / "coverage"
FIGURE_DIR = OUTPUT_DIR / "figures"

MIN_FLOWS = 1000

family = {
    "CTU-IoT-Malware-Capture-1-1": "Hide and Seek", "CTU-IoT-Malware-Capture-3-1": "Muhstik",
    "CTU-IoT-Malware-Capture-7-1": "Linux.Mirai", "CTU-IoT-Malware-Capture-8-1": "Hakai",
    "CTU-IoT-Malware-Capture-9-1": "Linux.Hajime", "CTU-IoT-Malware-Capture-17-1": "Kenjiro",
    "CTU-IoT-Malware-Capture-20-1": "Torii", "CTU-IoT-Malware-Capture-21-1": "Torii",
    "CTU-IoT-Malware-Capture-33-1": "Kenjiro", "CTU-IoT-Malware-Capture-34-1": "Mirai",
    "CTU-IoT-Malware-Capture-35-1": "Mirai", "CTU-IoT-Malware-Capture-36-1": "Okiru",
    "CTU-IoT-Malware-Capture-39-1": "IRCBot", "CTU-IoT-Malware-Capture-42-1": "Trojan",
    "CTU-IoT-Malware-Capture-43-1": "Mirai", "CTU-IoT-Malware-Capture-44-1": "Mirai",
    "CTU-IoT-Malware-Capture-48-1": "Mirai", "CTU-IoT-Malware-Capture-49-1": "Mirai",
    "CTU-IoT-Malware-Capture-52-1": "Mirai", "CTU-IoT-Malware-Capture-60-1": "Gafgyt",
    "CTU-Honeypot-Capture-4-1": "Philips Hue", "CTU-Honeypot-Capture-5-1": "Echo Dot",
}
family.update({f"CTU-Honeypot-Capture-7-{i}": "Somfy lock" for i in range(2, 7)})

def behavior(label, det):
    d = det.lower()
    if label in ("Benign", "Unlabeled"):
        return label
    if d.startswith(("c&c", "command-and-control")):
        return "C&C"
    if "portscan" in d or d.startswith("horizontal-scan"):
        return "PortScan"
    if d.startswith(("ddos", "dos")):
        return "DDoS/DoS"
    if d.startswith("okiru"):
        return "Okiru"
    if d == "attack":
        return "Attack"
    if d == "filedownload":
        return "FileDownload"
    return "Other"

def fmt(n):
    if n >= 1e6: return f"{n/1e6:.1f}M"
    if n >= 1e3: return f"{n/1e3:.1f}k"
    return str(int(n))

inv = pd.read_csv(INVENTORY_DIR / "inventory_long.csv")
inv = inv[inv["capture"] != "CTU-Honeypot-Capture-7-1"]   # looks like Malware-7-1 traffic, unlabeled
inv["behavior"] = [behavior(l, d) for l, d in zip(inv["label"], inv["detailed_label"])]

# coverage table
mal = inv[~inv["behavior"].isin(["Benign", "Unlabeled"])]
cov = mal.groupby(["behavior", "capture"], as_index=False)["flows"].sum()
cov = cov[cov["flows"] >= MIN_FLOWS]
cov["family"] = cov["capture"].map(family)
summary = cov.groupby("behavior").agg(captures=("capture", "nunique"),
                                      families=("family", "nunique"),
                                      flows=("flows", "sum"))
print(summary)
summary.to_csv(COVERAGE_DIR / "coverage_by_behavior.csv")

# heatmap
mat = inv.pivot_table(index="capture", columns="behavior", values="flows",
                      aggfunc="sum", fill_value=0)
cols = [c for c in ["Benign", "PortScan", "DDoS/DoS", "C&C", "Attack",
                    "FileDownload", "Okiru", "Other", "Unlabeled"] if c in mat.columns]
mat = mat[cols].loc[sorted(mat.index, key=lambda c: (family.get(c, "~"), c))]

norm = LogNorm(vmin=1, vmax=mat.values.max())
fig, ax = plt.subplots(figsize=(10, 9))
im = ax.imshow(np.ma.masked_equal(mat.values, 0), cmap="Blues", norm=norm, aspect="auto")
ax.set_xticks(range(len(cols)), cols, rotation=45, ha="right")
ax.set_yticks(range(len(mat)), [f"{family.get(c, '?')} | {c.replace('CTU-', '')}" for c in mat.index])
for i in range(mat.shape[0]):
    for j in range(mat.shape[1]):
        n = mat.iat[i, j]
        if n:
            ax.text(j, i, fmt(n) + ("*" if n < MIN_FLOWS else ""), ha="center", va="center",
                    fontsize=7, color="white" if norm(n) > 0.6 else "black")
fig.colorbar(im, label="flows (log scale)")
ax.set_title(f"Flows per capture and behavior (* = fewer than {MIN_FLOWS} flows)")
fig.tight_layout()
fig.savefig(FIGURE_DIR / "heatmap_capture_behavior.png", dpi=200)
plt.show()