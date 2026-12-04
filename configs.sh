# The eight TLS configurations under test
# label | port | CA | full-handshake groups | mode | resumption key share
W=/opt/pqtb
CONFIGS="
C1_classical    8883 $W/ec_ca.crt    X25519          full   X25519
C2_hybrid_full  8884 $W/mldsa_ca.crt X25519MLKEM768  full   X25519MLKEM768
C3_pure_full    8884 $W/mldsa_ca.crt MLKEM768        full   MLKEM768
C4_hybKEM_ecdsa 8883 $W/ec_ca.crt    X25519MLKEM768  full   X25519MLKEM768
R0_res_classic  8883 $W/ec_ca.crt    X25519          res    X25519
R1_res_hybDHE   8884 $W/mldsa_ca.crt X25519MLKEM768  res    X25519MLKEM768
R2_res_x25519   8884 $W/mldsa_ca.crt X25519MLKEM768  res    X25519
R3_res_pskke    8885 $W/mldsa_ca.crt X25519MLKEM768  res_ke X25519
"
run_cfg() { # $1 = N runs ; reads one config line from $CFG
  set -- $1 $CFG
  ip netns exec cli $W/pqclient 10.9.0.1 $3 $4 $5 $6 $7 $1 $2
}
