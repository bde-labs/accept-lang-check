Check a saved Accept-Language field value for range and weight errors.

[![Checks](https://github.com/bde-labs/accept-lang-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/accept-lang-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

Run directly with uvx:

```sh
uvx --from git+https://github.com/bde-labs/accept-lang-check accept-lang-check samples/clean-rfc.txt
```

Or install with pipx:

```sh
pipx install git+https://github.com/bde-labs/accept-lang-check
```

From a checkout, run:

```sh
python3 -B -m accept_lang_check samples/clean-rfc.txt
```

Output:

```text
verdict pass
```

Use `-` to read stdin. Add `--supported fr,en` to show Basic Filtering and Lookup choices; `--default de` supplies a Lookup fallback. The `--max-bytes`, `--max-items`, and `--min-amplifier` flags set policy thresholds. Exit 0 means pass, 1 means findings include an error, and 2 means input or arguments could not be read.

## What it checks

| Finding | Source |
| --- | --- |
| empty-element | RFC 9110 section 5.6.1 |
| duplicate-range | RFC 9110 section 12.5.4 |
| bad-range | RFC 4647 section 2.1 |
| bad-weight | RFC 9110 section 12.4.2 |
| unknown-parameter | RFC 9110 section 12.5.4 |
| not-well-formed-tag | RFC 5646 section 2.1 |
| excluded | RFC 9110 section 12.4.2 |
| oversize | tool policy |
| amplifier-shape | tool policy |
| tie-order | RFC 9110 section 12.5.4 |
| en-gb-no-en | RFC 9110 section 12.5.4 |
| scheme-differs | RFC 4647 sections 3.3.1 and 3.4 |

## Scope and non-goals

The tool judges a saved header against the RFC text, not against a server or a library. It does not connect to a network, consult the subtag registry, or implement Extended Filtering. It checks one field value at a time.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
