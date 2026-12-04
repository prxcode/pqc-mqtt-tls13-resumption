# Results Data Dictionary

Measurements are collected by [`../run_experiments.sh`](../run_experiments.sh) (writing `raw.csv`) and processed by [`../analyze.py`](../analyze.py) and [`../diagrams.py`](../diagrams.py) to produce the summary tables and figures below.

## Result CSV files

- `raw.csv` — Per-connection measurements from `pqclient` across 3 network profiles × 8 TLS configurations × 200 runs (4,800 rows).
- `summary.csv` — Per-(profile, config) summary statistics for handshake/total latency (mean, 95% normal CI, median, p95), byte counts, modeled energy (`E_mJ`), and TCP SYN retransmission rate (`retx`).
- `reductions.csv` — Relative latency (`lat_red`) and energy (`E_red`) reductions compared to `C2_hybrid_full`, with 95% bootstrap confidence intervals (4,000 resamples).
- `battery.csv` — Projected ESP32 battery life in days (2,000 mAh at 3.3 V = 23,760 J, one message every 300 s) for standalone configs and refresh policies `K` ∈ {0, 1, 3, 11, 287}.
- `breakeven.csv` — Break-even interval `T_s` (seconds) above which reconnecting per message consumes less energy than maintaining a 0.8 mA Wi-Fi light-sleep association.
- `tests.csv` — Two-sided Mann-Whitney U tests against `C1_classical` (all configs) and `R0_res_classic` (PQC resumptions) for `hs_ms` and `E_mJ`, with Holm-Bonferroni adjusted p-values (`p_holm`).
- `sensitivity.csv` — Mean connection energy normalized to `C1_classical` across six ESP32 model parameter sweeps (`baseline`, `I_on x0.5`, `I_on x1.5`, `f_clk x0.5`, `f_clk x2`, `PQC cycles x2`).

## Figures

- `fig_arch.png` — Testbed architecture diagram (`cli` and `srv` network namespaces, `tc netem` link, Mosquitto listeners, and ESP32 energy formula).
- `fig_flow.png` — TLS 1.3 message-flow comparison between full hybrid PQC (`C2`) and `psk_dhe_ke` resumption (`R1`/`R2`).
- `fig_handshake.png` — Handshake latency boxplots (`hs_ms`, fliers hidden) across all 8 configs and 3 network profiles.
- `fig_bytes.png` — Deterministic handshake wire bytes (`hs_tx` and `hs_rx` in KiB under `P0_ideal`).
- `fig_energy.png` — Mean modeled energy per connection (`E_mJ`) with 95% confidence intervals across all profiles.
- `fig_policy.png` — Mean energy per connection as a function of connections per full PQC handshake (`K + 1`) under `P1_lossy_wifi` and `P2_constrained`.
- `fig_session_policy.png` — Session-policy timeline illustrating one full PQC handshake (`C2`) followed by `K` ticket-refreshing resumptions (`diagrams.py`).

## `raw.csv` columns

- `profile` — Network emulation profile (`P0_ideal`, `P1_lossy_wifi`, `P2_constrained`).
- `config` — TLS 1.3 configuration ID (`C1_classical`, `C2_hybrid_full`, `C3_pure_full`, `C4_hybKEM_ecdsa`, `R0_res_classic`, `R1_res_hybDHE`, `R2_res_x25519`, `R3_res_pskke`).
- `reused` — Session resumption flag from `SSL_session_reused()` (`1` = resumed PSK session, `0` = full handshake).
- `group` — Key-exchange group name from `SSL_get0_group_name()` (`x25519`, `X25519MLKEM768`, `MLKEM768`; for `R3_res_pskke`, OpenSSL reports the primed session's `X25519MLKEM768`).
- `tcp_ms` — TCP three-way handshake wall time (`connect()`) in milliseconds.
- `hs_ms` — TLS 1.3 handshake wall time (`SSL_connect()`) in milliseconds.
- `total_ms` — Total connection wall time from TCP `connect()` start through MQTT `PUBACK` receipt in milliseconds.
- `hs_cpu_ms` — Client thread CPU time spent in `SSL_connect()` (`CLOCK_THREAD_CPUTIME_ID`) in milliseconds.
- `sess_cpu_ms` — Client thread CPU time from `SSL_connect()` start through MQTT `DISCONNECT` and `SSL_shutdown()` in milliseconds.
- `hs_tx` — Socket bytes written by the client during `SSL_connect()` (OpenSSL BIO write callback).
- `hs_rx` — Socket bytes read by the client during `SSL_connect()` (OpenSSL BIO read callback).
- `tot_tx` — Total socket bytes written by the client from `SSL_connect()` through `SSL_shutdown()` (handshake + MQTT `CONNECT`, `PUBLISH`, `DISCONNECT`).
- `tot_rx` — Total socket bytes read by the client from `SSL_connect()` through `SSL_shutdown()` (handshake + `NewSessionTicket`, `CONNACK`, `PUBACK`).

## Derived columns (computed in `analyze.py`)

`analyze.py` adds two per-run columns in memory before writing the derived tables:

- `net_ms` — Non-client network and broker time in milliseconds, `max(0, total_ms - sess_cpu_ms)`, removing x86 host client compute before adding MCU cycle time.
- `E_mJ` — Modeled ESP32 connection energy in millijoules (`V = 3.3 V`, `f_clk = 160 MHz`, `I_on = 100 mA`, `I_tx = 190 mA` at `20 Mbit/s` over `tot_tx`, plus Cortex-M4 crypto CPU time).

### Derived CSV columns

- `summary.csv`: `profile`, `config`, `n` (sample count, 200), `reused` (resumption rate), `hs_mean` / `hs_lo` / `hs_hi` / `hs_med` / `hs_p95` (handshake ms), `total_mean` / `total_lo` / `total_hi` / `total_med` / `total_p95` (total ms), `hs_cpu` (mean `hs_cpu_ms`), `hs_tx` / `hs_rx` / `tot_tx` / `tot_rx` (medians in bytes), `dev_cpu_ms` (modeled Cortex-M4 crypto CPU ms), `E_mean` / `E_lo` / `E_hi` / `E_med` (modeled mJ), `retx` (fraction of runs with `tcp_ms > 500`, indicating a SYN retransmission).
- `reductions.csv`: `profile`, `config`, `lat_red` / `lat_lo` / `lat_hi` (mean `total_ms` reduction vs `C2_hybrid_full` with 95% bootstrap CI), `E_red` / `E_lo` / `E_hi` (mean `E_mJ` reduction vs `C2_hybrid_full` with 95% bootstrap CI).
- `battery.csv`: `profile`, `config` (standalone config or `policy_<resumption>_K<K>`), `E` (amortized energy per connection in mJ), `days` (projected battery lifetime in days).
- `breakeven.csv`: `profile`, `config`, `T_s` (break-even reconnect interval in seconds: `(E_mean / 1000) / (V * (I_LIGHT - I_SLEEP))`).
- `tests.csv`: `profile`, `baseline`, `config`, `metric` (`hs_ms` or `E_mJ`), `p` (raw two-sided Mann-Whitney U p-value), `effect` (rank-biserial probability `U / (n_a * n_b)` = `P(X_config > X_baseline)`), `p_holm` (Holm-Bonferroni adjusted p-value across all 60 tests).
- `sensitivity.csv`: `scenario` (parameter sweep label), `profile`, `config`, `ratio` (`mean E_mJ(config) / mean E_mJ(C1_classical)`).
