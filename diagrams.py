# Draws the testbed architecture, TLS 1.3 message flow and session policy.
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 9, "savefig.dpi": 220})


def box(ax, x, y, w, h, title, lines, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec="#333333", lw=1))
    ax.text(x + w / 2, y + h - 0.18, title, ha="center", va="top", weight="bold", fontsize=9.5)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.55 - i * 0.3, t, ha="center", va="top", fontsize=8)


# architecture
fig, ax = plt.subplots(figsize=(7.0, 2.5))
ax.set_xlim(0, 14); ax.set_ylim(0.2, 4.9); ax.axis("off")
box(ax, 0.2, 1.5, 3.9, 2.6, "Client namespace (cli)", ["IoT node emulation", "pqclient (C, OpenSSL 3.5.5)",
    "MQTT 3.1.1 CONNECT / PUBLISH q1", "session-ticket store", "timers + byte counters"], "#DCE9F5")
box(ax, 5.0, 1.5, 4.0, 2.6, "Emulated link (veth pair)", ["tc netem on both ends", "P0 ideal LAN",
    "P1 lossy Wi-Fi: 20 ms RTT, 1 % loss", "P2 constrained: 100 ms RTT,", "2 % loss, 250 kbit/s"], "#FCE8D5")
box(ax, 9.9, 1.5, 3.9, 2.6, "Broker namespace (srv)", ["Eclipse Mosquitto 2.0.22", ":8883 ECDSA P-256 cert",
    ":8884 ML-DSA-65 cert", ":8885 ML-DSA-65, psk_ke", "OpenSSL 3.5.5 (native PQC)"], "#DFF0DF")
for x0, x1 in [(4.1, 5.0), (9.0, 9.9)]:
    ax.annotate("", xy=(x1, 2.8), xytext=(x0, 2.8), arrowprops=dict(arrowstyle="<->", lw=1.4))
ax.text(7.0, 0.85, "Energy model (ESP32-class node): E = V · [ I_on · (t_net + t_cpu,dev) + (I_tx − I_on) · t_air ]",
        ha="center", fontsize=8.5, style="italic")
ax.text(7.0, 4.55, "Host: AMD Ryzen 5 5600H, Ubuntu 26.04 (WSL2), Linux 6.18", ha="center", fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_arch.png")); plt.close(fig)

# message flow
fig, axs = plt.subplots(1, 2, figsize=(7.0, 3.3))
flows = [
    ("(a) Full hybrid PQC handshake (C2)", [
        ("C", "ClientHello + key_share X25519MLKEM768 (1 216 B)"),
        ("S", "ServerHello + key_share (1 120 B ciphertext)"),
        ("S", "{Certificate: ML-DSA-65 chain ~5.5 KB}"),
        ("S", "{CertificateVerify: 3 309 B signature}, {Finished}"),
        ("C", "{Finished} + MQTT CONNECT"),
        ("S", "NewSessionTicket(s) + CONNACK"),
    ]),
    ("(b) Resumption, psk_dhe_ke (R1/R2)", [
        ("C", "ClientHello + pre_shared_key + key_share"),
        ("S", "ServerHello + pre_shared_key + key_share"),
        ("S", "{EncryptedExtensions}, {Finished}"),
        ("S", "  no Certificate, no CertificateVerify"),
        ("C", "{Finished} + MQTT CONNECT"),
        ("S", "NewSessionTicket + CONNACK"),
    ]),
]
for ax, (title, msgs) in zip(axs, flows):
    ax.set_xlim(0, 10); ax.set_ylim(0, 8); ax.axis("off"); ax.set_title(title, fontsize=9.5)
    ax.text(1, 7.4, "IoT client", ha="center", weight="bold"); ax.text(9, 7.4, "Broker", ha="center", weight="bold")
    ax.plot([1, 1], [0.3, 7.1], color="#555"); ax.plot([9, 9], [0.3, 7.1], color="#555")
    for i, (who, txt) in enumerate(msgs):
        y = 6.6 - i * 1.05
        a, b = (1, 9) if who == "C" else (9, 1)
        dashed = txt.startswith("  ")
        if not dashed:
            ax.annotate("", xy=(b, y - 0.25), xytext=(a, y), arrowprops=dict(arrowstyle="->", lw=1,
                        color="#1f4e79" if who == "C" else "#7b2c2c"))
        ax.text(5, y + 0.08, txt.strip(), ha="center", fontsize=7.2,
                style="italic" if dashed else "normal", color="#444" if dashed else "black")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_flow.png")); plt.close(fig)

# session policy timeline
fig, ax = plt.subplots(figsize=(7.0, 2.8))
ax.set_xlim(0, 11.4); ax.set_ylim(-0.25, 3.55); ax.axis("off")
ax.text(5.7, 3.35, r"Session policy: one full PQC handshake, then $K$ resumptions",
        ha="center", va="center", weight="bold", fontsize=10)
ax.annotate("", xy=(10.95, 3.0), xytext=(0.35, 3.0),
            arrowprops=dict(arrowstyle="->", color="#555555", lw=1))
ax.text(11.05, 3.0, "time", ha="left", va="center", fontsize=7.5, color="#555555")

events = [
    (1.15, "Full PQC", "handshake (C2)", r"issue $T_0$", "#DCE9F5", "#C6DAEC"),
    (3.65, "Resumption 1", r"use $T_0$", r"refresh $\rightarrow T_1$", "#DFF0DF", "#C9E4D0"),
    (6.15, "Resumption 2", r"use $T_1$", r"refresh $\rightarrow T_2$", "#DFF0DF", "#C9E4D0"),
    (9.65, r"Resumption $K$", r"use $T_{K-1}$", r"refresh $\rightarrow T_K$", "#DFF0DF", "#C9E4D0"),
]
w, y, h = 1.9, 1.25, 1.45
for x, title, detail, ticket, fc, ticket_fc in events:
    ax.add_patch(FancyBboxPatch((x - w / 2, y), w, h,
                                boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec="#333333", lw=1))
    ax.add_patch(FancyBboxPatch((x - w / 2, y), w, 0.43,
                                boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=ticket_fc, ec="#333333", lw=1))
    ax.plot([x - w / 2, x + w / 2], [y + 0.43, y + 0.43], color="#333333", lw=1)
    ax.text(x, y + 1.12, title, ha="center", va="center", weight="bold", fontsize=8.5)
    ax.text(x, y + 0.78, detail, ha="center", va="center", fontsize=7.8)
    ax.text(x, y + 0.21, ticket, ha="center", va="center", fontsize=7.8, color="#28543A")

for x0, x1 in [(2.10, 2.70), (4.60, 5.20), (7.10, 7.55), (8.15, 8.70)]:
    ax.annotate("", xy=(x1, 1.98), xytext=(x0, 1.98),
                arrowprops=dict(arrowstyle="->", color="#555555", lw=1))
ax.text(7.85, 1.98, r"$\cdots$", ha="center", va="center", fontsize=15, color="#555555")

ax.plot([0.20, 0.20, 10.60, 10.60], [0.67, 0.50, 0.50, 0.67], color="#555555", lw=1)
ax.text(5.40, 0.28, r"one policy epoch: 1 full + $K$ resumed = $K+1$ connections; then re-authenticate",
        ha="center", va="center", fontsize=8.3)
ax.text(5.40, -0.02, r"mean cost per connection: $\bar{E}=(E_{\mathrm{full}}+K E_{\mathrm{res}})/(K+1)$",
        ha="center", va="center", fontsize=7.8, style="italic", color="#444444")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_session_policy.png")); plt.close(fig)
print("ok")
