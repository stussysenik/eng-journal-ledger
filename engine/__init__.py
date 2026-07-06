"""eng-journal engine — pure, dependency-free ledger core.

Imports the ingest/pricing engine from the vendored cc-config submodule and
adds the value/spend/net-position model on top. No pricing table lives here;
pricing has exactly one source of truth (cc-config's cc_shared.py).
"""
