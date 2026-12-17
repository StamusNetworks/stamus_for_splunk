# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Splunk app (`stamus_for_splunk`) for Suricata EVE JSON data and Stamus Clear (formerly Clear NDR / SSP / Scirius). Most of the app is Splunk `.conf` files and Simple XML dashboards; Python only implements custom search commands, external lookups and a scripted input that talk to the Stamus Clear / Stamus Central Server (SCS) REST API.

## Build / validate / package

There is no test suite. CI (`.gitlab-ci.yml`) packages the app with the Splunk Packaging Toolkit; reproduce locally with:

```sh
pip install splunk-packaging-toolkit
rm -rf _build && mkdir -p _build/stamus_for_splunk
git archive HEAD | tar -x -C _build/stamus_for_splunk
rm _build/stamus_for_splunk/.gitlab-ci.yml _build/stamus_for_splunk/.commitlintrc.yaml _build/stamus_for_splunk/.pre-commit-config.yaml
slim validate _build/stamus_for_splunk
slim package _build/stamus_for_splunk -o _build/
```

All dotfiles must be removed from the package or validation fails — if you add a new tracked dotfile, also remove it in the CI script. `git archive` only packages committed files.

Pre-commit (`pre-commit install`) runs check-yaml, end-of-file-fixer, trailing-whitespace, `black` on Python, and commitlint on messages. Commit messages must be conventional commits (`feat|fix|ci|docs|chore|refactor|perf|build|style|test|revert: ...`), description ≤ 72 chars.

Python scripts can only really be exercised inside Splunk. External lookups can be debugged with Splunk's interpreter, e.g. `/opt/splunk/bin/splunk cmd python signature_lookup.py sid < test.csv` (see the docstring in `bin/signature_lookup.py`).

## Architecture

**Data ingestion / sourcetyping** — Users ingest EVE JSON with `sourcetype = suricata`. `default/props.conf` `[suricata]` applies the `sourcetyper` transform (`default/transforms.conf`), which rewrites the sourcetype at index time to `suricata:<event_type>` (e.g. `suricata:alert`, `suricata:tls`). Per-event-type field aliases/evals for CIM compatibility live in the `[suricata:*]` stanzas of `props.conf`; `eventtypes.conf` + `tags.conf` map those sourcetypes to eventtypes and CIM tags. Adding support for a new Suricata event type usually means touching all of `props.conf`, `eventtypes.conf` and `tags.conf`.

**Index macro** — Dashboards and saved searches must start searches with the `` `stamus_index` `` macro (`default/macros.conf`, default `index=main`) so users can redirect to a custom index via `local/macros.conf`.

**Dashboards** — Simple XML in `default/data/ui/views/`, navigation in `default/data/ui/nav/default.xml`. Naming convention: dashboards with "suricata" in the name work with plain Suricata data; others (`stamus_*`) require Stamus Clear data or API connectivity. Some visualizations depend on the external Timeline App and URL Toolbox apps.

**Python (bin/)** — Each script prepends `../lib` to `sys.path` to use the vendored `splunklib` (`lib/splunklib`, do not edit — it's upstream Splunk SDK). Shared code is `bin/lib/stamus/common.py`:
- `StamusRestConnection` reads `[config]` from `ssp.conf` (`api_key`, `base_url`, `check_tls`) via `splunk.clilib`, refuses non-HTTPS URLs, and paginates with `page`/`page_size` (call `get()` repeatedly until it returns `None`). It passes the search time range as `start_date`/`end_date` when given search metadata.
- `StamusHostIdFilters` converts the user's `filter="a=b c!=d"` syntax into the Host ID query filter (`host_id.` prefix, `!=` → `NOT`, AND-joined) and adds the `tenant` from `ssp.conf` for multi-tenant setups.
- `FIELDS_SUBSTITUTION` renames dotted keys (`tls.ja3` → `tls_ja3`, etc.) because Splunk mishandles them; filters accept the underscore form and convert back.

Wiring of scripts to Splunk:
- Custom search commands (`sn*`) are declared in `default/commands.conf` (chunked protocol v2) and documented in `default/searchbnf.conf`.
- External lookups `snhostlookup` and `sn_signature_lookup` are declared in `default/transforms.conf`.
- `bin/nrd_fetch.py` is a daily scripted input (`default/inputs.conf`) that uses `license_key` from `ssp.conf` to download Newly Registered Domains into `lookups/nrd-30day.csv`.

Every Python entry in `commands.conf`, `transforms.conf` and `inputs.conf` needs `python.version = python3` and `python.required = 3.9,3.13` (AppInspect requirement).

**Configuration** — `ssp.conf` is user-provided in `local/` only; its spec is `README/ssp.conf.spec` (update it when adding keys). Permissions/exports are in `metadata/default.meta`.

**Versioning** — Release version lives in `default/app.conf` (both `[launcher]` and `[id]`); `app.manifest` and the release notes in `README.md` should be kept in sync.
