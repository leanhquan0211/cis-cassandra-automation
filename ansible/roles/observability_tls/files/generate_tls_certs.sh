#!/usr/bin/env bash
# Offline certificate preparation only; never changes Cassandra or enables TLS.
# Usage: bash generate_tls_certs.sh CA_DIR OUTPUT_DIR NODE_DNS NODE_IP PASSWORD_FILE
set -euo pipefail
umask 077
if [ "$#" -ne 5 ]; then
  printf '%s\n' 'Usage: CA_DIR OUTPUT_DIR NODE_DNS NODE_IP PASSWORD_FILE (outside Git)' >&2
  exit 2
fi
ca_dir="$1"
output_dir="$2"
node_dns="$3"
node_ip="$4"
password_file="$5"
[[ "$node_dns" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]] || exit 2
[[ "$node_ip" =~ ^[0-9a-fA-F:.]+$ ]] || exit 2
test -r "$ca_dir/ca.crt"
test -r "$ca_dir/ca.key"
test -s "$password_file"
test ! -e "$output_dir" || { printf '%s\n' 'Choose a new output directory; existing material is never overwritten.' >&2; exit 2; }
mkdir -m 700 -- "$output_dir"
cat > "$output_dir/extensions.cnf" <<EOF
[node]
subjectAltName=DNS:${node_dns},IP:${node_ip}
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth,clientAuth
EOF
openssl genrsa -out "$output_dir/node.key" 2048
openssl req -new -key "$output_dir/node.key" -out "$output_dir/node.csr" -subj "/CN=${node_dns}"
serial="$(openssl rand -hex 16)"
openssl x509 -req -in "$output_dir/node.csr" -CA "$ca_dir/ca.crt" -CAkey "$ca_dir/ca.key" \
  -set_serial "0x$serial" -out "$output_dir/node.crt" -days 365 -sha256 \
  -extfile "$output_dir/extensions.cnf" -extensions node
openssl verify -CAfile "$ca_dir/ca.crt" -verify_hostname "$node_dns" "$output_dir/node.crt"
openssl pkcs12 -export -in "$output_dir/node.crt" -inkey "$output_dir/node.key" \
  -certfile "$ca_dir/ca.crt" -name "$node_dns" -out "$output_dir/node.p12" -passout "file:$password_file"
cp -- "$ca_dir/ca.crt" "$output_dir/ca.crt"
printf '%s\n' 'Prepared PEM and PKCS12 node material. Provision a Java truststore and review a rollout plan before activating TLS.'
