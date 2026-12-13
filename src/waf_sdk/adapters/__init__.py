"""
waf_sdk.adapters — Implémentations concrètes des adaptateurs WAF (LOT-04).

Adaptateurs disponibles :
    ModSecurityAdapter  T-04-D : ModSecurity + OWASP CRS (référence)
    CorazaAdapter       T-04-E : Coraza + OWASP CRS (second moteur)
    NoWafAdapter        T-04-I : pass-through explicite (baseline)
    GenericHttpAdapter  T-04-I : proxy HTTP sans logs natifs
"""
