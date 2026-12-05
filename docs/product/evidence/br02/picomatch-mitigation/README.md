# Picomatch mitigation investigation — 2026-11-18

Status: **enforced in CI and offline build integration; local validation passed**.
PR #43 remains draft pending hosted validation. VoiceOver remains deferred.
The previous macOS job in run `44310001000` was cancelled without an assigned
runner; it did not produce a test result.

## Finding and source review

[GHSA-fc5q-39xc-vjpf](https://github.com/advisories/GHSA-fc5q-39xc-vjpf)
affects Picomatch through 4.0.7 and lists no patched release. Both copies in the
reviewed build are affected: 4.0.4 nested under npm's `tinyglobby`, and 4.0.7
in the frontend lock. The linked [upstream PR #194](https://github.com/micromatch/picomatch/pull/194)
expressly leaves the `+(*a)` issue unresolved; adopting that PR is not a fix.

Exact official package archives were fetched from the registry, verified
against their SHA-512 integrity metadata, and inspected. Their MIT notices
were read and hashed. See [source records](sources.json). No third-party
repository code or installer was executed; tests used these package archives.

## Enforced restriction prototype

In disposable copies only, insert the following check at the start of both
`parse(input, options)` and `parse.fastpaths(input, options)` in `lib/parse.js`:

```js
if (typeof input === 'string' && /[()]/.test(input)) {
  throw new Error('OFFLINE_KIT_UNSUPPORTED_GLOB');
}
```

Rejecting every parenthesis deliberately rejects all extglobs and raw grouping,
including escaped literal parentheses. It avoids trying to identify only a few
known exploit strings. This is a restricted build capability, not a general
Picomatch patch and not a claim of equivalent glob semantics.

[The probe](probe.py) checks exact original parser hashes, creates new restricted
copies, and runs each potentially expensive match in a subprocess with a
one-second deadline. Both original versions exceeded that deadline for
`+(*a)` and `**/+(*a)` against 30 `a` characters followed by `!`. The restricted
copies reject all tested parenthesized patterns. Additional checks cover the
main matcher, `makeRe`, public and direct parser calls, fastpaths, arrays and
ignore rules. Fixed Vite exclusion patterns continue matching `.env`, key,
config and `.git` paths and do not match `src/App.tsx`.

See [probe results](results.json) and [build results](build-results.json).
A fresh-cache `npm ci --ignore-scripts --no-audit --no-fund` and production build
passed with both copies restricted. A subsequent `npm ci --ignore-scripts
--offline --no-audit --no-fund`, restriction reapplication, and production build
also passed. Node was 22.23.5 and npm 11.21.2; empty user/global npm config files
and a dedicated temporary cache were used. The initial disposable copy omitted
the review catalog fixture and TypeScript stopped; after copying that tracked
fixture, both complete builds passed. The existing Maps chunk warning remains.

To reproduce the bounded parser experiment after extracting the integrity-
verified packages into `<packages>/4.0.4` and `<packages>/4.0.7`:

```sh
python3 docs/product/evidence/br02/picomatch-mitigation/probe.py \
  --packages <packages> --output <new-output-directory> \
  --node <node-22.23.5-executable>
```

## Enforcement acceptance requirements (implemented in PR #43)

1. Apply and verify the restriction before npm executes, and after every fresh
   frontend install before Vite executes, for both online CI and offline builds.
   Discover nested copies; reject unexpected versions, original hashes, extra
   copies, symlinks, incomplete patches or changed patched hashes.
2. Run bounded exploit and compatibility checks in CI on those exact artifacts.
   Add negative tests proving removed, bypassed or altered guards fail. Bind the
   patcher, tests, build commands, lockfile, tool archive and policy to the
   evidence; a saved JSON claim alone is not enforcement.
3. Retain the raw OSV finding. If the audit gains an exact `mitigated` category,
   accept only this advisory/version/build scope when all enforcement checks
   pass. Unknown advisories, runtime copies, dependency changes and missing
   evidence must remain blocking. Do not expand `reviewed_unreachable` to cover
   the frontend: Vite really calls Picomatch.
4. Repeat production/review builds and browser checks, then verify Ubuntu and
   hosted macOS jobs. A local M5 pass cannot substitute for the queued host job.
5. Keep a bounded review expiry and remove the restriction only after a verified
   upstream fix plus fresh advisory and compatibility checks.

## Enforced integration — 2026-11-18

`scripts/build_ui.py` now owns CI and `make ui-build`: verify the complete pinned
npm archive/tree, restrict its Picomatch before execution, install with scripts
disabled, then restrict every expected frontend copy before Vite. Full package
hashes and executable probes are checked before/after builds. Unknown copies,
aliases, symlinks, partial patches and altered CLI bytes fail closed.
The npm bundle omits upstream Picomatch's README; its manifest records that exact
archive layout rather than ignoring arbitrary files.

Both workflows use this driver. The advisory job requires fresh online and
offline builds plus production/review/screen-review success, current source
bindings and a review expiring 2026-12-13. Raw OSV matches remain visible; only
GHSA-fc5q-39xc-vjpf at the two exact build-only versions is classified
`mitigated_build_only`. Other advisories and runtime scopes remain blocking.
No vulnerability threshold or missing-evidence behavior was relaxed.

Local M5 validation: clean-cache online and cached offline builds passed;
11 focused tamper/expiry/scope tests cover removed/bypassed guards, changed files,
extra copies, package and evidence links, CLI/archive tampering, expired review,
missing reports and new advisories. Fresh advisory scan: four raw matches,
zero blocking matches after verified mitigations/reachability checks.
`npm-reachability-enforced.json` records normalized current glob/minimatch
observations; historical Maps evidence is preserved. Offline execution used npm
`--offline`, not an OS network firewall. Hosted results are recorded in the PR.

This is a temporary build restriction, not an upstream fix: all parentheses in
globs (including escaped literal parentheses) are rejected. No runtime or SSD
content/settings were modified. VoiceOver remains deferred.

Final local suite: `python scripts/run_ci_tests.py` passed 478 tests, zero skips.
`bash -n bootstrap.sh`, `make plan`, and `make content-plan PROFILE=starter` passed.
