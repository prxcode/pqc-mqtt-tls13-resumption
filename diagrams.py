# Draws the testbed architecture and TLS 1.3 message-flow figures.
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


# ---------------------------------------------------------------- architecture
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

# ---------------------------------------------------------------- message flow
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
print("ok")
