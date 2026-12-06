#!/bin/sh
# Development keys only. Preserve the previous key files for migration.
set -eu
umask 077

signing=$1
legacy=${2:-$signing}
uid='OneKVM Development Feed <dev-feed@onekvm.local>'
mkdir -p "$signing"
exec 9>"$signing/.verification-keys.lock"
flock 9

gpg_home=$signing/gnupg-p256
mkdir -p "$gpg_home"
chmod 0700 "$gpg_home"
cat >"$gpg_home/gpg.conf" <<'EOF'
personal-digest-preferences SHA256
cert-digest-algo SHA256
EOF
if ! gpg --batch --homedir "$gpg_home" --list-secret-keys "$uid" >/dev/null 2>&1; then
    gpg --batch --homedir "$gpg_home" --pinentry-mode loopback --passphrase '' \
        --quick-generate-key "$uid" nistp256 sign 0
fi
gpg --batch --homedir "$gpg_home" --with-colons --list-keys "$uid" |
    awk -F: '$1 == "pub" { if ($3 != 256 || $4 != 19 || $17 != "nistp256") exit 1; found=1 } END { if (!found) exit 1 }'
printf '\n' >"$signing/passphrase"
public=$signing/feed-public.asc.tmp.$$
gpg --batch --homedir "$gpg_home" --armor --export "$uid" >"$public"
if [ -d "$signing/gnupg" ]; then
    gpg --batch --homedir "$signing/gnupg" --armor --export "$uid" >>"$public"
fi
if [ "$legacy" != "$signing" ] && [ -d "$legacy/gnupg" ]; then
    gpg --batch --homedir "$legacy/gnupg" --armor --export "$uid" >>"$public"
fi
mv "$public" "$signing/feed-public.asc"

mkdir -p "$signing/rauc"
key=$signing/rauc/development-p256.key.pem
cert=$signing/rauc/development-p256.cert.pem
if [ ! -s "$key" ] || [ ! -s "$cert" ]; then
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 \
        -nodes -sha256 -days 3650 -subj '/CN=OneKVM Development RAUC P-256/' \
        -keyout "$key.tmp.$$" -out "$cert.tmp.$$"
    mv "$key.tmp.$$" "$key"
    mv "$cert.tmp.$$" "$cert"
fi
openssl x509 -in "$cert" -noout -text | grep -q 'ASN1 OID: prime256v1'
cp "$cert" "$signing/rauc/ca.cert.pem.tmp.$$"
if [ -s "$signing/rauc/development.cert.pem" ]; then
    cat "$signing/rauc/development.cert.pem" >>"$signing/rauc/ca.cert.pem.tmp.$$"
fi
if [ "$legacy" != "$signing" ] && [ -s "$legacy/rauc/development.cert.pem" ]; then
    cat "$legacy/rauc/development.cert.pem" >>"$signing/rauc/ca.cert.pem.tmp.$$"
fi
mv "$signing/rauc/ca.cert.pem.tmp.$$" "$signing/rauc/ca.cert.pem"
