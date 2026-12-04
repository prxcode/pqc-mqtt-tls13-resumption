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
| 6 Results (Tables 8-14, Figures 3-5) | `results/raw.csv` processed by `analyze.py` |
| Figures 1-2 | `diagrams.py` |

## Key results (250 kbit/s link, 100 ms RTT, 2 % loss)

| Metric | C1 classical | C2 hybrid PQC | C4 PQC key exchange only | R0 classical resumption | R2 PQC resumption (X25519) |
|---|---|---|---|---|---|
| Handshake bytes | 1 085 | 11 699 | 3 335 | 863 | 863 |
| Handshake time (mean) | 166 ms | 541 ms | 269 ms | 154 ms | 158 ms |
| Energy per connection (ESP32 model) | 217 mJ | 347 mJ | 260 mJ | 208 mJ | 202 mJ |

ML-DSA authentication causes 79 % of the extra bytes and 67 % of the extra energy of C2 over C1.
Once a session is resumed with an X25519 key share (R2), it costs the same as classical resumption (R0).

## Configurations

| ID | Handshake | Key exchange | Server authentication |
|---|---|---|---|
| C1 | Full (classical baseline) | X25519 | ECDSA P-256 |
| C2 | Full (hybrid PQC) | X25519MLKEM768 | ML-DSA-65 |
| C3 | Full (pure PQC) | ML-KEM-768 | ML-DSA-65 |
| C4 | Full (PQC key exchange only) | X25519MLKEM768 | ECDSA P-256 |
| R0 | Resumed, psk_dhe_ke (classical reference) | PSK + X25519 | PSK from C1 |
| R1 | Resumed, psk_dhe_ke | PSK + X25519MLKEM768 | PSK from C2 |
| R2 | Resumed, psk_dhe_ke | PSK + X25519 | PSK from C2 |
| R3 | Resumed, psk_ke | PSK only | PSK from C2 |

Network profiles (netem, both directions): P0 ideal LAN; P1 lossy Wi-Fi (10 ms delay,
3 ms jitter, 1 % loss, 20 Mbit/s); P2 constrained link (50 ms delay, 10 ms jitter, 2 % loss, 250 kbit/s).

## Running

Requirements (Linux, run as root): OpenSSL 3.5+ with headers (`libssl-dev`), Mosquitto 2.x,
`iproute2` (tc/netem), `ethtool`, gcc, Python 3 with pandas, scipy and matplotlib.

```sh
sh setup.sh            # certificates, client binary, network namespaces, 3 brokers
sh smoke.sh            # 3 runs of each configuration
sh run_experiments.sh  # 3 profiles x 8 configs x 200 runs -> results/raw.csv (~100 min)
python3 analyze.py     # statistics, energy model and result figures -> results/
python3 diagrams.py    # architecture and message-flow figures -> results/
```

| File | Purpose |
|---|---|
| `pqclient.c` | MQTT 3.1.1 client over TLS 1.3 with timers, byte counters and ticket reuse |
| `configs.sh` | The eight configurations |
| `setup.sh` | Testbed setup (namespaces `srv`/`cli`, veth link, Mosquitto on ports 8883/8884/8885) |
| `run_experiments.sh` | netem profiles P0-P2 and interleaved measurement rounds |
| `analyze.py` | Statistics (95 % CI, bootstrap, Mann-Whitney), energy model, sensitivity and break-even analysis |
| `diagrams.py` | Testbed architecture and TLS message-flow diagrams |
| `results/` | Raw data (4 800 connections), summary tables and figures (see [results/README.md](results/README.md)) |

## Key references

- **RFC 8446** — E. Rescorla, *The Transport Layer Security (TLS) Protocol Version 1.3*, IETF, 2018 (defines PSK session resumption modes `psk_dhe_ke` and `psk_ke`).
- **NIST FIPS 203** — *Module-Lattice-Based Key-Encapsulation Mechanism Standard (ML-KEM)*, NIST, 2024.
- **NIST FIPS 204** — *Module-Lattice-Based Digital Signature Standard (ML-DSA)*, NIST, 2024.
- **pqm4** — M. J. Kannwischer, J. Rijneveld, P. Schwabe, and K. Stoffelen, *pqm4: Testing and Benchmarking NIST PQC on ARM Cortex-M4* (source of ML-KEM-768 and ML-DSA-65 cycle counts).
- **Paquin et al. (2020)** — C. Paquin, D. Stebila, and G. Tamvada, *Benchmarking Post-Quantum Cryptography in TLS*, PQCrypto 2020 (methodology for measuring PQC handshake cost under emulated network loss and bandwidth limits).
- **Lenngren (2025) & P256-Cortex-M4** — E. Lenngren, *Fast X25519 on Cortex-M4* (IACR ePrint 2025/523), and P256-Cortex-M4 (source of classical X25519 and ECDSA P-256 verification cycle counts).

## Team

| Member | Contribution |
|---|---|
| Priyanshu Kumar Singh | Research, Writing, Analysis, Coding |
| Nadeem Shaikh | Research, Writing, Analysis, Diagram |
| Dharan Chamarthi | Research, Writing, Analysis |
