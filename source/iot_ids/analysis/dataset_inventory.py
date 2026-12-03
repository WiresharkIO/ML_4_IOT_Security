from collections import Counter
from pathlib import Path
import re
import pandas as pd

# resolving parent to get the root of the dataset directory..
# change if required..
root = Path(__file__).resolve().parent.parent / "IoT-23-Dataset-v2"
PROJECT_ROOT = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    PROJECT_ROOT
    / "outputs"
    / "dataset_analysis"
)

INVENTORY_DIR = OUTPUT_DIR / "inventory"

def get_header(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith("#fields"):
                return line.rstrip("\n").split("\t")[1:]
    raise ValueError("no #fields line")

def first_host(path):
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith("#"):
                return line.split("\t")[2]

def read_labels(path, chunksize=1_000_000):
    header = get_header(path)
    if "   " in header[-1]:                  # layout A: labels fused into the last column
        mode, names, use = "fused", header[:-1] + ["fused"], ["fused"]
    elif len(header) == 23:                  # layout B: labels in their own tab columns
        mode, names = "tabbed", header[:-2] + ["label", "detailed_label"]
        use = ["label", "detailed_label"]
    else:                                    # layout C: no labels in the file
        mode, names, use = "none", header, ["uid"]
    for chunk in pd.read_csv(path, sep="\t", comment="#", header=None, names=names,
                             usecols=use, dtype=str, keep_default_na=False,
                             chunksize=chunksize, encoding_errors="replace"):
        if mode == "fused":
            parts = chunk["fused"].str.split(r"\s{3}", n=2, expand=True).reindex(columns=range(3))
            yield parts[1], parts[2]
        elif mode == "tabbed":
            yield chunk["label"], chunk["detailed_label"]
        else:
            unl = pd.Series("Unlabeled", index=chunk.index)
            yield unl, unl

rows = []
for capture in sorted(root.glob("CTU-*")):
    files = list(capture.glob("*zeek-conn*labeled*"))
    if len(files) != 1:
        print(f"skip {capture.name}: found {len(files)} files")
        continue
    m = re.search(r"-(\d+\.\d+\.\d+\.\d+)-zeek", files[0].name)
    host = first_host(files[0])
    if m and host != m.group(1):
        print(f"WARNING {capture.name}: file name says {m.group(1)}, first flow is from {host}")
    counts = Counter()
    try:
        for lab, det in read_labels(files[0]):
            counts.update(zip(lab.fillna("MISSING").str.capitalize(), det.fillna("MISSING")))
    except Exception as e:
        print(f"error in {capture.name}: {e}")
        continue
    for (label, detailed), n in counts.items():
        rows.append({"capture": capture.name, "label": label,
                     "detailed_label": detailed, "flows": n})

inv = pd.DataFrame(rows)
table = inv.pivot_table(index="capture", columns=["label", "detailed_label"],
                        values="flows", aggfunc="sum", fill_value=0)
table[("total", "")] = table.sum(axis=1)

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", None)
print(table)
table.to_csv(INVENTORY_DIR / "inventory_label_counts.csv")

inv.to_csv(INVENTORY_DIR / "inventory_long.csv", index=False)