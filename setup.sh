#!/bin/sh
# Builds the testbed: certificates, client binary, two network namespaces
# joined by a veth pair, and three Mosquitto broker listeners.
# Run as root inside Linux (tested on Ubuntu 26.04, OpenSSL 3.5.5, Mosquitto 2.0.22).
set -e
cd "$(dirname "$0")"
W=/opt/pqtb; mkdir -p $W; chmod 755 $W

# ---- certificates (CA + broker leaf) --------------------------------------
if [ ! -f $W/mldsa_srv.crt ]; then
  openssl genpkey -algorithm ML-DSA-65 -out $W/mldsa_ca.key
  openssl req -x509 -new -key $W/mldsa_ca.key -subj /CN=PQ-CA -days 365 -out $W/mldsa_ca.crt
  openssl genpkey -algorithm ML-DSA-65 -out $W/mldsa_srv.key
  openssl req -new -key $W/mldsa_srv.key -subj /CN=broker -out $W/s.csr
  openssl x509 -req -in $W/s.csr -CA $W/mldsa_ca.crt -CAkey $W/mldsa_ca.key -CAcreateserial \
      -days 365 -extfile /dev/stdin -out $W/mldsa_srv.crt <<EOF
subjectAltName=DNS:broker
EOF
  openssl ecparam -name prime256v1 -genkey -noout -out $W/ec_ca.key
  openssl req -x509 -new -key $W/ec_ca.key -subj /CN=EC-CA -days 365 -out $W/ec_ca.crt
  openssl ecparam -name prime256v1 -genkey -noout -out $W/ec_srv.key
  openssl req -new -key $W/ec_srv.key -subj /CN=broker -out $W/e.csr
  openssl x509 -req -in $W/e.csr -CA $W/ec_ca.crt -CAkey $W/ec_ca.key -CAcreateserial \
      -days 365 -extfile /dev/stdin -out $W/ec_srv.crt <<EOF
subjectAltName=DNS:broker
EOF
fi

# ---- client ----------------------------------------------------------------
gcc -O2 -Wall -o $W/pqclient pqclient.c -lssl -lcrypto; chmod 755 $W/pqclient

# ---- network namespaces ----------------------------------------------------
ip netns del srv 2>/dev/null || true
ip netns del cli 2>/dev/null || true
ip netns add srv; ip netns add cli
ip link add veth-s type veth peer name veth-c
ip link set veth-s netns srv; ip link set veth-c netns cli
ip -n srv addr add 10.9.0.1/24 dev veth-s; ip -n cli addr add 10.9.0.2/24 dev veth-c
ip -n srv link set veth-s up; ip -n cli link set veth-c up
ip -n srv link set lo up; ip -n cli link set lo up
# disable segmentation offloads so netem sees real 1500-byte frames
ip netns exec srv ethtool -K veth-s tso off gso off gro off 2>/dev/null || true
ip netns exec cli ethtool -K veth-c tso off gso off gro off 2>/dev/null || true

# ---- brokers ----------------------------------------------------------------
cat > $W/m_std.conf <<EOF
set_tcp_nodelay true
per_listener_settings true
listener 8883 10.9.0.1
allow_anonymous true
tls_version tlsv1.3
certfile $W/ec_srv.crt
keyfile $W/ec_srv.key
listener 8884 10.9.0.1
allow_anonymous true
tls_version tlsv1.3
certfile $W/mldsa_srv.crt
keyfile $W/mldsa_srv.key
EOF
cat > $W/m_ke.conf <<EOF
set_tcp_nodelay true
per_listener_settings true
listener 8885 10.9.0.1
allow_anonymous true
tls_version tlsv1.3
certfile $W/mldsa_srv.crt
keyfile $W/mldsa_srv.key
EOF
# OpenSSL config that lets the third broker accept (and prefer) psk_ke resumption
cat > $W/psk_ke.cnf <<EOF
openssl_conf = init
[init]
ssl_conf = ssl_sect
[ssl_sect]
system_default = sys
[sys]
Groups = X25519MLKEM768:X25519:MLKEM768:secp256r1
Options = AllowNoDHEKEX,PreferNoDHEKEX
EOF
# same group list for the standard broker, but without psk_ke
sed '/^Options/d' $W/psk_ke.cnf > $W/std.cnf
chmod 644 $W/*.crt $W/*.key $W/*.conf $W/*.cnf; pkill -x mosquitto 2>/dev/null || true
ip netns exec srv env OPENSSL_CONF=$W/std.cnf mosquitto -c $W/m_std.conf -d
ip netns exec srv env OPENSSL_CONF=$W/psk_ke.cnf mosquitto -c $W/m_ke.conf -d
sleep 1
echo "testbed ready"
