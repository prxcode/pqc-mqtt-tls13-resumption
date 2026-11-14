# Post-Quantum TLS 1.3 for MQTT: Cost and Session Resumption

Cryptography course project (BITS Pilani, Dubai Campus, Section L1, Dr. Raja Muthalagu).

We measure how much latency, traffic and energy the NIST post-quantum standards
(ML-KEM-768 key exchange, ML-DSA-65 certificates) add to MQTT over TLS 1.3, and how much
of that overhead TLS 1.3 PSK session resumption recovers while keeping forward secrecy.

## What this repository contains

This is the implementation behind the Phase 2 report. It has the code we used to run the
experiments, the raw measurements, and the scripts that produce every table and figure in
Sections 5 and 6 of the report, so the results can be checked or re-run.

| Report section | Where it comes from |
|---|---|
| 5.1 Testbed | `setup.sh`, `pqclient.c` |
| 5.2 Configurations and network profiles | `configs.sh`, `run_experiments.sh` |
| 5.3 Energy model | `analyze.py` (parameters at the top of the file) |
| 6 Results (Tables 7-11, Figures 3-6) | `results/raw.csv` processed by `analyze.py` |
| Figures 1-2 | `diagrams.py` |

## Key results (250 kbit/s link, 100 ms RTT, 2 % loss)

| Metric | Classical (X25519 + ECDSA) | Hybrid PQC (X25519MLKEM768 + ML-DSA-65) | PQC + resumption (X25519 DHE) |
|---|---|---|---|
| Handshake bytes | 1 085 | 11 699 | 847 |
| Handshake time (mean) | 181 ms | 524 ms | 175 ms |
| Energy per connection (ESP32-class model) | 222 mJ | 353 mJ | 216 mJ |

## Configurations

| ID | Handshake | Key exchange | Server authentication |
|---|---|---|---|
| C1 | Full (classical baseline) | X25519 | ECDSA P-256 |
| C2 | Full (hybrid PQC) | X25519MLKEM768 | ML-DSA-65 |
| C3 | Full (pure PQC) | ML-KEM-768 | ML-DSA-65 |
| R1 | Resumed, psk_dhe_ke | PSK + X25519MLKEM768 | PSK from C2 |
| R2 | Resumed, psk_dhe_ke | PSK + X25519 | PSK from C2 |
| R3 | Resumed, psk_ke | PSK only | PSK from C2 |

Network profiles (netem, both directions): P0 ideal LAN; P1 lossy Wi-Fi (10 ms delay,
3 ms jitter, 1 % loss, 20 Mbit/s); P2 constrained link (50 ms delay, 10 ms jitter, 2 % loss, 250 kbit/s).

## Running

Requirements (Linux, run as root): OpenSSL 3.5+ with headers (`libssl-dev`), Mosquitto 2.x,
`iproute2` (tc/netem), `ethtool`, gcc, Python 3 with pandas and matplotlib.

```sh
sh setup.sh            # certificates, client binary, network namespaces, 3 brokers
sh smoke.sh            # 3 runs of each configuration
sh run_experiments.sh  # 3 profiles x 6 configs x 200 runs -> results/raw.csv (~20 min)
python3 analyze.py     # statistics, energy model and result figures -> results/
python3 diagrams.py    # architecture and message-flow figures -> results/
```

| File | Purpose |
|---|---|
| `pqclient.c` | MQTT 3.1.1 client over TLS 1.3 with timers, byte counters and ticket reuse |
| `configs.sh` | The six configurations |
| `setup.sh` | Testbed setup (namespaces `srv`/`cli`, veth link, Mosquitto on ports 8883/8884/8885) |
| `run_experiments.sh` | netem profiles P0-P2 and interleaved measurement rounds |
| `analyze.py` | Statistics (95 % CI, bootstrap) and the ESP32-class energy model |
| `diagrams.py` | Testbed architecture and TLS message-flow diagrams |
| `results/` | Raw data (3 600 connections), summary tables and figures |

## Team

| Member | Contribution |
|---|---|
| Priyanshu Kumar Singh | Research, Writing, Analysis, Coding |
| Nadeem Shaikh | Research, Writing, Analysis, Diagram |
| Dharan Chamarthi | Research, Writing, Analysis |
