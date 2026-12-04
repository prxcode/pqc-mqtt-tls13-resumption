# Reads results/raw.csv, applies the ESP32 energy model and writes the tables and figures
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
df = pd.read_csv(os.path.join(RES, "raw.csv"))
rng = np.random.default_rng(7)

CFG = ["C1_classical", "C2_hybrid_full", "C3_pure_full", "C4_hybKEM_ecdsa",
       "R0_res_classic", "R1_res_hybDHE", "R2_res_x25519", "R3_res_pskke"]
LAB = [c[:2] for c in CFG]
SHORT = {"C1_classical": "C1 Classical", "C2_hybrid_full": "C2 Hybrid PQC",
         "C3_pure_full": "C3 Pure PQC", "C4_hybKEM_ecdsa": "C4 Hybrid KEM + ECDSA",
         "R0_res_classic": "R0 Res. classical", "R1_res_hybDHE": "R1 Res. hybrid DHE",
         "R2_res_x25519": "R2 Res. X25519 DHE", "R3_res_pskke": "R3 Res. psk_ke"}
PROF = ["P0_ideal", "P1_lossy_wifi", "P2_constrained"]
PNAME = {"P0_ideal": "P0 Ideal LAN", "P1_lossy_wifi": "P1 Lossy Wi-Fi",
         "P2_constrained": "P2 Constrained link"}

# Cortex-M4 cycle counts: pqm4 (ML-KEM, ML-DSA), Lenngren ePrint 2025/523 (X25519), P256-Cortex-M4 (ECDSA)
CYC = {"x25519": 441_116, "p256_verify": 976_000, "mlkem_keygen": 642_096,
       "mlkem_decaps": 707_827, "mldsa_verify": 2_415_944}
OPS = {
    "C1_classical": {"x25519": 2, "p256_verify": 2},
    "C2_hybrid_full": {"x25519": 2, "mlkem_keygen": 1, "mlkem_decaps": 1, "mldsa_verify": 2},
    "C3_pure_full": {"mlkem_keygen": 1, "mlkem_decaps": 1, "mldsa_verify": 2},
    "C4_hybKEM_ecdsa": {"x25519": 2, "mlkem_keygen": 1, "mlkem_decaps": 1, "p256_verify": 2},
    "R0_res_classic": {"x25519": 2},
    "R1_res_hybDHE": {"x25519": 2, "mlkem_keygen": 1, "mlkem_decaps": 1},
    "R2_res_x25519": {"x25519": 2},
    "R3_res_pskke": {"x25519": 1},  # OpenSSL client still sends an (unused) key share
}
F_CLK = 160e6        # Hz, ESP32-class MCU clock
V = 3.3              # V
I_ON = 0.100         # A, Wi-Fi receive/listen with CPU active (ESP32 datasheet: 95-100 mA)
I_TX = 0.190         # A, Wi-Fi transmit 802.11g (ESP32 datasheet)
TX_RATE = 20e6       # bit/s effective Wi-Fi throughput used for TX air-time
I_SLEEP = 10e-6      # A, deep sleep with RTC timer (ESP32 datasheet)
I_LIGHT = 0.8e-3     # A, light sleep (ESP32 datasheet); lower bound for staying associated
BATT_J = 2.0 * 3600 * 3.3   # 2000 mAh at 3.3 V = 23 760 J
PERIOD_S = 300       # one telemetry message every 5 minutes

def energy(d, i_on=I_ON, f_clk=F_CLK, pq_scale=1.0):
    # energy per connection in mJ; pq_scale multiplies the cycle counts of the PQC operations
    cyc = {k: v * (pq_scale if k.startswith("ml") else 1.0) for k, v in CYC.items()}
    cpu = {c: 1e3 * sum(cyc[k] * n for k, n in OPS[c].items()) / f_clk for c in CFG}
    dev_ms = d.net_ms + d.config.map(cpu)
    return 1e3 * V * (i_on * dev_ms / 1e3 + (I_TX - i_on) * d.tot_tx * 8 / TX_RATE)


cpu_dev_ms = {c: 1e3 * sum(CYC[k] * n for k, n in OPS[c].items()) / F_CLK for c in CFG}

# per-run quantities
df["net_ms"] = (df.total_ms - df.sess_cpu_ms).clip(lower=0)   # x86 client compute removed
df["E_mJ"] = energy(df)


def ci_mean(x):
    x = np.asarray(x)
    m = x.mean()
    h = 1.96 * x.std(ddof=1) / np.sqrt(len(x))
    return m, m - h, m + h


def boot_ratio(a, b, n=4000):
    # 95 % bootstrap CI of 1 - mean(b)/mean(a) (relative reduction of b vs a)
    a, b = np.asarray(a), np.asarray(b)
    ia = rng.integers(0, len(a), (n, len(a)))
    ib = rng.integers(0, len(b), (n, len(b)))
    r = 1 - b[ib].mean(1) / a[ia].mean(1)
    return 1 - b.mean() / a.mean(), np.percentile(r, 2.5), np.percentile(r, 97.5)


rows = []
for p in PROF:
    for c in CFG:
        d = df[(df.profile == p) & (df.config == c)]
        m, lo, hi = ci_mean(d.hs_ms)
        em, elo, ehi = ci_mean(d.E_mJ)
        tm, tlo, thi = ci_mean(d.total_ms)
        rows.append(dict(profile=p, config=c, n=len(d), reused=d.reused.mean(),
                         hs_mean=m, hs_lo=lo, hs_hi=hi, hs_med=d.hs_ms.median(),
                         hs_p95=d.hs_ms.quantile(.95), total_mean=tm, total_lo=tlo, total_hi=thi,
                         total_med=d.total_ms.median(), total_p95=d.total_ms.quantile(.95),
                         hs_cpu=d.hs_cpu_ms.mean(), hs_tx=d.hs_tx.median(),
                         hs_rx=d.hs_rx.median(), tot_tx=d.tot_tx.median(),
                         tot_rx=d.tot_rx.median(), dev_cpu_ms=cpu_dev_ms[c],
                         E_mean=em, E_lo=elo, E_hi=ehi, E_med=d.E_mJ.median(),
                         retx=(d.tcp_ms > 500).mean()))  # share of connections with a SYN retransmission
S = pd.DataFrame(rows)
S.to_csv(os.path.join(RES, "summary.csv"), index=False)

# reductions relative to the PQC full handshake (C2)
red = []
for p in PROF:
    a = df[(df.profile == p) & (df.config == "C2_hybrid_full")]
    for c in ["C1_classical", "C4_hybKEM_ecdsa", "R0_res_classic", "R1_res_hybDHE", "R2_res_x25519", "R3_res_pskke"]:
        b = df[(df.profile == p) & (df.config == c)]
        lr = boot_ratio(a.total_ms, b.total_ms)
        er = boot_ratio(a.E_mJ, b.E_mJ)
        red.append(dict(profile=p, config=c, lat_red=lr[0], lat_lo=lr[1], lat_hi=lr[2],
                        E_red=er[0], E_lo=er[1], E_hi=er[2]))
R = pd.DataFrame(red)
R.to_csv(os.path.join(RES, "reductions.csv"), index=False)

# battery life and refresh policy
def life_days(e_conn_mJ):
    per_day = 86400 / PERIOD_S
    e_day = per_day * e_conn_mJ / 1e3 + V * I_SLEEP * 86400
    return BATT_J / e_day


life = []
for p in PROF:
    E = S[S.profile == p].set_index("config").E_mean
    for c in CFG:
        life.append(dict(profile=p, config=c, E=E[c], days=life_days(E[c])))
    for K in [0, 1, 3, 11, 287]:   # resumptions per full handshake (287 = once a day)
        for r in ["R0_res_classic", "R1_res_hybDHE", "R2_res_x25519", "R3_res_pskke"]:
            full = "C1_classical" if r == "R0_res_classic" else "C2_hybrid_full"  # R0 resumes classical sessions
            e = (E[full] + K * E[r]) / (K + 1)
            life.append(dict(profile=p, config=f"policy_{r}_K{K}", E=e, days=life_days(e)))
L = pd.DataFrame(life)
L.to_csv(os.path.join(RES, "battery.csv"), index=False)

# break-even period: reconnecting wins when E_conn < V * (I_LIGHT - I_SLEEP) * T
BE = pd.DataFrame([dict(profile=p, config=c, T_s=(E / 1e3) / (V * (I_LIGHT - I_SLEEP)))
                   for p in PROF for c, E in S[S.profile == p].set_index("config").E_mean.items()])
BE.to_csv(os.path.join(RES, "breakeven.csv"), index=False)

# Mann-Whitney tests vs C1 (all configs) and vs R0 (PQC resumption), Holm-corrected
pairs = [("C1_classical", c) for c in CFG[1:]] +         [("R0_res_classic", c) for c in ["R1_res_hybDHE", "R2_res_x25519", "R3_res_pskke"]]
tests = []
for p in PROF:
    for base, c in pairs:
        a = df[(df.profile == p) & (df.config == base)]
        b = df[(df.profile == p) & (df.config == c)]
        for metric in ["hs_ms", "E_mJ"]:
            u, pv = mannwhitneyu(b[metric], a[metric], alternative="two-sided")
            tests.append(dict(profile=p, baseline=base, config=c, metric=metric, p=pv,
                              effect=u / (len(a) * len(b))))  # P(X_c > X_base)
T = pd.DataFrame(tests).sort_values("p").reset_index(drop=True)
m = len(T)
T["p_holm"] = np.minimum(1, np.maximum.accumulate([(m - i) * pv for i, pv in enumerate(T.p)]))
T.to_csv(os.path.join(RES, "tests.csv"), index=False)

# sensitivity of the energy model: ratios to C1 under changed parameters
sens = []
for name, kw in [("baseline", {}), ("I_on x0.5", {"i_on": I_ON * .5}), ("I_on x1.5", {"i_on": I_ON * 1.5}),
                 ("f_clk x0.5", {"f_clk": F_CLK * .5}), ("f_clk x2", {"f_clk": F_CLK * 2}),
                 ("PQC cycles x2", {"pq_scale": 2.0})]:
    e = df.assign(E=energy(df, **kw)).groupby(["profile", "config"]).E.mean()
    for p in PROF:
        for c in CFG:
            sens.append(dict(scenario=name, profile=p, config=c, ratio=e[(p, c)] / e[(p, "C1_classical")]))
SE = pd.DataFrame(sens)
SE.to_csv(os.path.join(RES, "sensitivity.csv"), index=False)

# figures
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 9,
                     "axes.grid": True, "grid.alpha": .3, "savefig.dpi": 220})
COL = ["#4C72B0", "#C44E52", "#DD8452", "#DA8BC3", "#64B5CD", "#55A868", "#8172B2", "#937860"]
N = len(CFG)

# Fig: handshake latency boxplots per profile
fig, axs = plt.subplots(1, 3, figsize=(7.0, 2.6))
for ax, p in zip(axs, PROF):
    data = [df[(df.profile == p) & (df.config == c)].hs_ms for c in CFG]
    bp = ax.boxplot(data, showfliers=False, patch_artist=True, widths=.6)
    for patch, col in zip(bp["boxes"], COL):
        patch.set_facecolor(col); patch.set_alpha(.75)
    ax.set_xticks(range(1, N + 1), LAB)
    ax.set_title(PNAME[p]); ax.set_ylabel("TLS handshake time (ms)" if p == PROF[0] else "")
fig.tight_layout(); fig.savefig(os.path.join(RES, "fig_handshake.png")); plt.close(fig)

# Fig: bytes on the wire per connection (P0, deterministic)
d0 = S[S.profile == "P0_ideal"].set_index("config")
fig, ax = plt.subplots(figsize=(3.4, 2.4))
x = np.arange(N)
ax.bar(x, d0.loc[CFG].hs_tx / 1024, color="#4C72B0", label="client → broker")
ax.bar(x, d0.loc[CFG].hs_rx / 1024, bottom=d0.loc[CFG].hs_tx / 1024, color="#DD8452",
       label="broker → client")
ax.set_xticks(x, LAB); ax.set_ylabel("Handshake bytes (KiB)")
ax.legend(fontsize=7); fig.tight_layout(); fig.savefig(os.path.join(RES, "fig_bytes.png")); plt.close(fig)

# Fig: energy per connection with 95 % CI (one linear panel per profile)
fig, axs = plt.subplots(1, 3, figsize=(7.0, 2.5))
for ax, p in zip(axs, PROF):
    s = S[S.profile == p].set_index("config").loc[CFG]
    ax.bar(range(N), s.E_mean, yerr=[s.E_mean - s.E_lo, s.E_hi - s.E_mean], color=COL, capsize=2, alpha=.85)
    ax.set_xticks(range(N), LAB); ax.set_title(PNAME[p])
    ax.axhline(s.E_mean.iloc[0], color=COL[0], lw=.8, ls="--")
    ax.set_ylabel("Energy per connection (mJ)" if p == PROF[0] else "")
fig.tight_layout(); fig.savefig(os.path.join(RES, "fig_energy.png")); plt.close(fig)

# Fig: mean energy per connection vs resumptions per full handshake
fig, ax = plt.subplots(figsize=(3.4, 2.4))
Ks = np.unique(np.round(np.logspace(0, np.log10(288), 40))).astype(int) - 1
for p, ls in [("P1_lossy_wifi", "-"), ("P2_constrained", "--")]:
    E = S[S.profile == p].set_index("config").E_mean
    for r, col in [("R1_res_hybDHE", COL[5]), ("R2_res_x25519", COL[6]), ("R3_res_pskke", COL[7])]:
        ax.plot(Ks + 1, (E["C2_hybrid_full"] + Ks * E[r]) / (Ks + 1), ls, color=col,
                label=f"{r[:2]}, {p[:2]}")
    ax.plot(Ks + 1, (E["C1_classical"] + Ks * E["R0_res_classic"]) / (Ks + 1), ls, color=COL[4],
            lw=.9, label=f"C1+R0, {p[:2]}")  # classical deployment that also resumes
    ax.axhline(E["C1_classical"], color=COL[0], ls=ls, lw=.8)
    ax.text(1.05, E["C1_classical"] * (1.03 if p[1] == "2" else 0.9), f"C1 classical, {p[:2]}", ha="left", va="bottom" if p[1] == "2" else "top", fontsize=6.5, color=COL[0])
ax.set_xscale("log"); ax.set_xlabel("Connections per full PQC handshake (K+1)")
ax.set_ylabel("Mean energy / connection (mJ)"); ax.legend(fontsize=6, ncol=2)
fig.tight_layout(); fig.savefig(os.path.join(RES, "fig_policy.png")); plt.close(fig)

# print the result tables
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
print(S.round(2).to_string()); print(R.round(3).to_string()); print(L.round(1).to_string())
print(BE.round(1).to_string()); print(T.round(4).to_string())
print(SE.pivot_table(index=["profile", "config"], columns="scenario", values="ratio").round(2).to_string())
