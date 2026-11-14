#!/bin/sh
# Runs every configuration under every network profile.
# Runs are interleaved in rounds (ROUNDS x PER_ROUND per config) so that slow
# drift of the host affects all configurations equally.
cd "$(dirname "$0")"; . ./configs.sh
ROUNDS=${ROUNDS:-10}; PER_ROUND=${PER_ROUND:-20}
OUT=results/raw.csv; mkdir -p results
echo "profile,config,reused,group,tcp_ms,hs_ms,total_ms,hs_cpu_ms,sess_cpu_ms,hs_tx,hs_rx,tot_tx,tot_rx" > $OUT

set_profile() { # netem is applied symmetrically on both ends of the veth link
  for ns in srv:veth-s cli:veth-c; do
    n=${ns%%:*}; d=${ns##*:}
    ip netns exec $n tc qdisc del dev $d root 2>/dev/null
    [ -n "$1" ] && ip netns exec $n tc qdisc add dev $d root netem $1
  done
}

PROFILES="P0_ideal|
P1_lossy_wifi|delay 10ms 3ms distribution normal loss 1% rate 20mbit
P2_constrained|delay 50ms 10ms distribution normal loss 2% rate 250kbit"

echo "$PROFILES" | while IFS='|' read P NETEM; do
  set_profile "$NETEM"
  echo "== $P : $NETEM" >&2
  r=0
  while [ $r -lt $ROUNDS ]; do
    echo "$CONFIGS" | while read CFG; do
      [ -n "$CFG" ] && run_cfg $PER_ROUND | sed "s/^/$P,/" >> $OUT
    done
    r=$((r+1)); echo "   round $r/$ROUNDS done" >&2
  done
done
set_profile ""
wc -l $OUT >&2
