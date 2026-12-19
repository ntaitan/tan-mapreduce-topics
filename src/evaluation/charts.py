"""Render figures from signed-off experiment tables or from the two partitions."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator
import numpy as np
from sklearn.decomposition import PCA

INK = "#142E43"
MUTED = "#4F667A"
COLORS = ["#1666A0", "#C34E20"]
METHODS = ["Random", "K-means++"]
PAL = ["#2364AA", "#D45824", "#218372", "#8B52B4", "#BC3970", "#9B7405", "#357C9B", "#5C6F35"]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.titlecolor": INK, "axes.titleweight": "bold", "axes.titlepad": 12,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.spines.left": False, "axes.spines.bottom": False})


def fmt(value, places=0):
    return f"{value:,.{places}f}".translate(str.maketrans(".,", ",."))


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as inp:
        return list(csv.DictReader(inp))


def canvas(title, subtitle, height=6.3):
    fig = plt.figure(figsize=(12, height))
    fig.text(.055, .925, title, weight="bold", fontsize=19)
    fig.text(.055, .87, subtitle, fontsize=10.8, color=MUTED)
    return fig


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=12)
    ax.grid(axis="y", color="#E0E8EE", lw=.75)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=6)


def finish(fig, dest, note):
    fig.text(.055, .04, note, fontsize=9.5, color=MUTED)
    fig.savefig(dest, dpi=300, facecolor="white")
    plt.close(fig)


def curves(history, result):
    # At t=0 no update has taken place. The final assignment gives t=iterations.
    matching = [h for h in history if h["name"] == result["name"]]
    matching.sort(key=lambda h: int(h["iteration"]))
    if [int(h["iteration"]) for h in matching] != list(range(1, int(result["iterations"])+1)):
        raise ValueError("Incomplete history")
    return ([float(h["sse_before_update"]) for h in matching] + [float(result["final_sse"])],
            [float(h["max_shift"]) for h in matching])


def training(source, out):
    rows = table(source / "comparison.csv")
    history = table(source / "history.csv")
    configs = ("seed", "n", "sha256", "dimensions", "k", "max_iter", "tol")
    if len(rows) != 2 or any(rows[0][key] != rows[1][key] for key in configs):
        raise ValueError("Need paired experiment results")
    rows = [next(r for r in rows if r["init"] == method) for method in ("random", "plus")]
    a = rows[0]
    label = f"{fmt(int(a['n']))} câu hỏi    •    K = {a['k']}    •    {a['dimensions']} chiều    •    Seed {a['seed']}"
    series = [curves(history, row) for row in rows]
    out.mkdir(exist_ok=True, parents=True)
    fig = canvas("SSE theo số lần cập nhật tâm", label)
    axes = [fig.add_axes([.085, .22, .39, .49]), fig.add_axes([.575, .22, .385, .49])]
    last = max(len(s[0]) - 1 for s in series)
    zoom = max(0, min(len(s[0])-1 for s in series)-6)
    for ax, start, title in zip(axes, [0, zoom], ["Toàn bộ quá trình", "Chi tiết giai đoạn cuối"]):
        style(ax, title)
        for i, ((vals, _), color) in enumerate(zip(series, COLORS)):
            ax.plot(range(start, len(vals)), vals[start:], color=color, label=METHODS[i],
                    marker=["o", "s"][i], ms=4, lw=2, ls=["-", "--"][i])
        ax.xaxis.set_major_locator(MaxNLocator(nbins=7, integer=True))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt(x)))
        ax.set_xlabel("Số lần cập nhật tâm", labelpad=9)
        ax.margins(y=.12)
    axes[0].legend(loc="upper right", frameon=False)
    note = "SSE sau lần gán nhãn cuối     " + "      •      ".join(
        f"{name}   {fmt(vals[-1], 4)}" for name, (vals, _) in zip(METHODS, series))
    finish(fig, out / "01-sse.png", note)
    fig = canvas("Độ dịch chuyển tâm và thời gian chạy", label)
    left, right = fig.add_axes([.085, .26, .435, .45]), fig.add_axes([.64, .26, .305, .45])
    style(left, "Độ dịch chuyển lớn nhất mỗi vòng")
    for i, (_, shifts) in enumerate(series):
        left.plot(range(1, len(shifts)+1), shifts, lw=2, marker=["o", "s"][i],
                  color=COLORS[i], label=METHODS[i], ms=4, ls=["-", "--"][i])
    tol = float(a["tol"])
    if tol > 0 and all(min(shifts)>0 for _, shifts in series):
        left.set_yscale("log")
        left.yaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt(x, 3).rstrip("0").rstrip(",")))
        left.tick_params(which="minor", length=0)
    left.axhline(tol, lw=1.5, ls=":", color=INK, label="Ngưỡng dừng")
    left.xaxis.set_major_locator(MaxNLocator(nbins=8, integer=True))
    left.set_xlabel("Vòng cập nhật", labelpad=9)
    left.legend(frameon=False, fontsize=9, ncol=3, loc="upper center", bbox_to_anchor=(.5,-.23))
    style(right, "Thời gian vòng lặp (giây)")
    times = [float(r["loop_seconds"]) for r in rows]
    right.bar(METHODS, times, width=.56, color=COLORS)
    right.set_ylim(0, max(times)*1.18)
    for i, value in enumerate(times):
        right.text(i, value+max(times)*.035, fmt(value, 2), ha="center", weight="bold")
    finish(fig, out / "02-shift-time.png", "Thời gian vòng lặp gồm cập nhật và lưu tâm. Không bao gồm khởi tạo và gán nhãn cuối.")
    fig = canvas("Phân bố câu hỏi theo kích thước cụm", label)
    for i, row in enumerate(rows):
        ax = fig.add_axes([.10+.475*i, .195, .35, .525])
        sizes = json.loads(row["cluster_sizes"])
        order = sorted(range(len(sizes)), key=lambda c: -sizes[c])
        style(ax, METHODS[i])
        ax.grid(False)
        ax.barh(range(len(sizes)), [sizes[c] for c in order], color=COLORS[i], height=.64)
        ax.set_yticks(range(len(sizes)), labels=[f"C{c}" for c in order])
        ax.invert_yaxis()
        ax.set_xlim(0, max(max(json.loads(r["cluster_sizes"])) for r in rows)*1.24)
        for pos, c in enumerate(order):
            ax.text(sizes[c]+.012*ax.get_xlim()[1], pos, fmt(sizes[c]), va="center", fontsize=10)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: fmt(x)))
        ax.xaxis.set_major_locator(MaxNLocator(nbins=4, integer=True))
    finish(fig, out / "03-sizes.png", "Cụm được xếp theo số câu hỏi. Mã cụm trong hai lần chạy có thể chỉ các chủ đề khác nhau.")


def projection(x, partitions, matches, out):
    pca = PCA(n_components=2, svd_solver="full")
    xy = pca.fit_transform(x)
    explained = 100*pca.explained_variance_ratio_
    fig = canvas("Hai cách phân cụm trên cùng mặt phẳng PCA",
                 f"Hai trục giải thích {fmt(explained.sum(), 2)}% phương sai của vector 64 chiều. Màu ghép theo số ID chung lớn nhất trên toàn bộ các cặp.", 7)
    order = np.random.default_rng(65).permutation(len(x))
    for i, y in enumerate(partitions):
        ax = fig.add_axes([.075+i*.48, .215, .39, .50])
        style(ax, METHODS[i])
        idx = list(range(len(matches))) if i == 0 else matches
        color_id = np.argsort(idx)[y]
        ax.scatter(*xy[order].T, c=np.array(PAL)[color_id[order]], s=3.2, alpha=.38, linewidths=0)
        ax.set_xlabel(f"PC1 ({fmt(explained[0],2)}%)")
        ax.set_ylabel(f"PC2 ({fmt(explained[1],2)}%)")
        for j, code in enumerate(idx):
            ax.scatter([], [], color=PAL[j], label=f"C{code}", s=22)
        ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(.5, -.155), frameon=False, fontsize=9)
    finish(fig, out / "04-pca.png", "Đánh giá Silhouette trên 64 chiều. Phép chiếu 2D chỉ dùng để minh họa.")
    return explained.tolist()


def heatmap(tags, partitions, k, out):
    from collections import Counter
    common = Counter(t for group in tags for t in sorted(group)).most_common(12)
    if not common:
        raise ValueError("No matching tags found")
    names = [name for name, _ in common]
    values = np.array([[100*sum(name in tags[j] for j in np.flatnonzero(y == c)) /
                        max(1, np.count_nonzero(y == c)) for name in names]
                       for y in partitions for c in range(k)])
    fig = canvas("Tỷ lệ câu hỏi mang từng thẻ trong cụm",
                 f"{len(names)} thẻ xuất hiện nhiều nhất trong mẫu. Mỗi câu hỏi có thể mang nhiều thẻ.", 9)
    ax = fig.add_axes([.16,.18,.77,.625])
    ax.imshow(values, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(names)), labels=names, rotation=32, ha="right")
    ax.set_yticks(range(k*2), labels=[f"{m}  C{c}" for m in METHODS for c in range(k)])
    ax.axhline(k-.5, lw=2, color=INK)
    ax.tick_params(length=0)
    for (r,c), v in np.ndenumerate(values):
        ax.text(c, r, fmt(v,1), ha="center", va="center", fontsize=8.5, color="white" if v>=55 else INK)
    finish(fig, out / "05-tags.png", "Đơn vị là %. Mẫu số của mỗi hàng là số câu hỏi trong cụm đó.")
