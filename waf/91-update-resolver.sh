#!/bin/sh
# 91-update-resolver.sh — WAF Playground patch LOT-09
#
# Remplace le sed -i.bak original qui échoue sur un bind-mount fichier
# (rename interdit par le kernel sur un inode bind-mounté).
# On utilise une redirection explicite : sed … > tmpfile && cat tmpfile > dest.

set -eu

LC_ALL=C
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

DNS_SERVER="${DNS_SERVER:-$(grep -i '^nameserver' /etc/resolv.conf | head -n1 | cut -d ' ' -f2)}"

tmpfile=$(mktemp)
sed -r 's/DNS_SERVER/'"${DNS_SERVER}"'/' /etc/nginx/nginx.conf > "$tmpfile"
cat "$tmpfile" > /etc/nginx/nginx.conf
rm -f "$tmpfile"
