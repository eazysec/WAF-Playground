#!/bin/sh
# Wrapper curl pour le conteneur WAF (Alpine).
# Réécrit http://collecteur:* → https:// avec mTLS (waf/client.crt).
# Pour tous les autres appels : délègue au vrai curl (/usr/bin/curl).

REAL_CURL=/usr/bin/curl
CA=/etc/waf-tls/ca/ca.crt
CERT=/etc/waf-tls/waf/client.crt
KEY=/etc/waf-tls/waf/client.key

# Détecter si l'un des arguments est une URL collecteur HTTP
found_collecteur=0
for _a in "$@"; do
    case "$_a" in
        http://collecteur:*|http://collecteur/*)
            found_collecteur=1
            break
            ;;
    esac
done

# Pas de collecteur HTTP dans les args : déléguer directement
if [ "$found_collecteur" = "0" ]; then
    exec "$REAL_CURL" "$@"
fi

# Réécriture des args via fichier temporaire nul-délimité (gère les espaces dans -d)
tmpf=$(mktemp /tmp/.cwaf_args.XXXXXX)
for _a in "$@"; do
    case "$_a" in
        http://collecteur:*|http://collecteur/*)
            printf '%s\0' "https://${_a#http://}" >> "$tmpf"
            ;;
        /etc/waf-tls/ca.crt)
            # Résolution : /etc/waf-tls/ca.crt → /etc/waf-tls/ca/ca.crt (volume RO)
            printf '%s\0' "/etc/waf-tls/ca/ca.crt" >> "$tmpf"
            ;;
        *)
            printf '%s\0' "$_a" >> "$tmpf"
            ;;
    esac
done
# Ajout des options mTLS
printf '%s\0' "--cacert" >> "$tmpf"
printf '%s\0' "$CA" >> "$tmpf"
printf '%s\0' "--cert" >> "$tmpf"
printf '%s\0' "$CERT" >> "$tmpf"
printf '%s\0' "--key" >> "$tmpf"
printf '%s\0' "$KEY" >> "$tmpf"

xargs -0 "$REAL_CURL" < "$tmpf"
rc=$?
rm -f "$tmpf"
exit $rc
