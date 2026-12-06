import pandas as pd, numpy as np, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

os.makedirs("results/figures", exist_ok=True)
q = pd.read_csv("results/query_times.csv")
l = pd.read_csv("results/load_times.csv")
SFS = sorted(q.sf.unique())

# failures
fails = q[q.status != "ok"]
print("=== FAILURES ===")
print(fails.groupby(["sf", "query"]).status.first() if len(fails) else "none")

ok = q[q.status == "ok"]
first = ok[ok.run == 0].groupby(["sf", "query"]).seconds.first()
warm = ok[ok.run > 0].groupby(["sf", "query"]).seconds.median()
warm_min = ok[ok.run > 0].groupby(["sf", "query"]).seconds.min()
tab = pd.DataFrame({"first": first, "warm_median": warm, "warm_min": warm_min}).reset_index()
tab.to_csv("results/summary_per_query.csv", index=False)

# only queries that succeeded at every SF, so totals are comparable
n_sf = tab.groupby("query").sf.nunique()
common = n_sf[n_sf == len(SFS)].index
t = tab[tab["query"].isin(common)]
print(f"\nqueries ok at all SFs: {len(common)}/99")

tot = t.groupby("sf")[["first", "warm_median"]].sum()
tot["warm_vs_first_%"] = (1 - tot.warm_median / tot["first"]) * 100
tot["ratio_vs_prev_SF"] = tot.warm_median / tot.warm_median.shift(1)
tot["data_ratio"] = pd.Series(SFS, index=tot.index) / pd.Series(SFS, index=tot.index).shift(1)
print("\n=== TOTAL WORKLOAD (s) ===")
print(tot.round(2))
tot.to_csv("results/summary_totals.csv")

top = t[t.sf == SFS[-1]].nlargest(10, "warm_median")[["query", "warm_median"]]
print(f"\n=== TOP 10 SLOWEST AT SF {SFS[-1]:g} ===")
print(top.round(2).to_string(index=False))

# scaling exponent per query: slope of log(time) vs log(SF), only for queries with time > 0.1 s at max SF
rows = []
for qn, g in t.groupby("query"):
    g = g.sort_values("sf")
    if g.warm_median.iloc[-1] > 0.1:
        slope = np.polyfit(np.log(g.sf), np.log(g.warm_median.clip(lower=1e-3)), 1)[0]
        rows.append((qn, slope, g.warm_median.iloc[-1]))
ex = pd.DataFrame(rows, columns=["query", "exponent", "t_max_sf"]).sort_values("exponent", ascending=False)
print("\n=== SCALING EXPONENT (1.0 = linear), worst 8 ===")
print(ex.head(8).round(2).to_string(index=False))
print("median exponent:", round(ex.exponent.median(), 2))
ex.to_csv("results/summary_exponents.csv", index=False)

# FIGURES
fig, ax = plt.subplots(1, 2, figsize=(10, 4))
ax[0].plot(l.sf, l.load_seconds, "o-"); ax[0].set(xlabel="TPC-DS SF", ylabel="seconds", title="Load time")
ax[1].plot(l.sf, l.db_gb, "o-"); ax[1].set(xlabel="TPC-DS SF", ylabel="GB", title="Database size")
for a in ax: a.grid(alpha=.3)
plt.tight_layout(); plt.savefig("results/figures/load_size.png", dpi=200); plt.close()

plt.figure(figsize=(5.5, 4))
plt.plot(tot.index, tot.warm_median, "o-", label="warm median")
plt.plot(tot.index, tot["first"], "s--", label="first run")
plt.plot(tot.index, tot.warm_median.iloc[0] * np.array(SFS) / SFS[0], ":", c="gray", label="ideal linear")
plt.xlabel("TPC-DS SF"); plt.ylabel("sum of 99 queries (s)"); plt.title("Total workload time")
plt.legend(); plt.grid(alpha=.3); plt.tight_layout()
plt.savefig("results/figures/total_time.png", dpi=200); plt.close()

plt.figure(figsize=(6, 5))
for qn, g in t.groupby("query"):
    plt.plot(g.sf, g.warm_median.clip(lower=1e-3), c="gray", alpha=.25, lw=.8)
for qn in top["query"].head(5):
    g = t[t["query"] == qn]; plt.plot(g.sf, g.warm_median, "o-", label=f"Q{qn}")
plt.xscale("log"); plt.yscale("log"); plt.xlabel("TPC-DS SF"); plt.ylabel("warm median (s)")
plt.title("Per-query scaling (log-log)"); plt.legend(); plt.grid(alpha=.3, which="both")
plt.tight_layout(); plt.savefig("results/figures/per_query_loglog.png", dpi=200); plt.close()

plt.figure(figsize=(6, 4))
plt.barh([f"Q{x}" for x in top["query"]][::-1], top.warm_median[::-1])
plt.xlabel("seconds"); plt.title(f"Top 10 slowest queries, SF {SFS[-1]:g}")
plt.tight_layout(); plt.savefig("results/figures/top10.png", dpi=200); plt.close()
print("\nfigures saved in results/figures/")