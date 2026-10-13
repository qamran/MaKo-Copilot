# EDIFACT test fixtures

The three `.edi` files are copied unchanged (renamed) from [github.com/hupe1980/mako](https://github.com/hupe1980/mako), `crates/edi-energy/tests/fixtures/`. They are dual-licensed MIT OR Apache-2.0, © 2026 Frank Hübner; the MIT licence text is in `LICENSE-MIT` next to them.

| File here | Original path |
|---|---|
| `utilmd_55001_lieferbeginn.edi` | `utilmd/valid/beispiel_55001_lieferbeginn.edi` |
| `mscons_13002_release_2_5.edi` | `mscons/valid/beispiel_13002_gas_release_2_5.edi` |
| `aperak_29001_verarbeitbarkeitsfehler.edi` | `aperak/valid/beispiel_29001_verarbeitbarkeitsfehler.edi` |

All IDs and dates in them are synthetic (per the mako fixtures README). Negative test cases are derived from these files inside the tests.
