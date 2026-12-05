# Contributing to Offline Kit

We value contributions to first-run usability, tested local model support, search and RAG quality, performance on modest Macs, accessibility, documentation and reproducible offline operation.

The source repository is **private pending explicit public-release review**. This guide applies to approved collaborators now and future public contributors after release; it is not a request to publish private Git history.

## Workflow

1. Read [AGENTS.md](../AGENTS.md), the [spec](SPEC.md), and the [implementation plan](IMPLEMENTATION_PLAN.md).
2. Check existing issues/PRs and propose a small, testable change with user impact and acceptance criteria.
3. Work on a feature branch, **not directly on `main`**. Prefer synthetic fixtures; never include personal paths, passwords, private data, model weights or downloaded copyrighted works.
4. State the supported device/OS/RAM and offline/network implications of any new dependency or behavior.
5. Ask for review; don't merge or force-push without approval.

## Run checks on disposable development data

These are the repository's baseline verification commands for applicable changes:

~~~bash
python3 -m unittest discover -s tests -v
bash -n bootstrap.sh
make plan
make content-plan PROFILE=starter
~~~

Never execute unknown repos or downloaded installers just to run tests. Do not run destructive tests on the primary SSD. Record which commands you actually ran and their output; do not claim unrun tests passed. Add appropriate subsystem tests, missing-model and disconnected behavior, mount loss and resource-limit cases.

## Good PR contents

Describe requirements/story IDs, files changed, design decisions, exact commands/results, offline and failure-mode evidence, network/disk side effects, source provenance/licenses, privacy/security concerns and known limitations. M8 answer-quality improvements must be validated on independently reviewed holdouts and real device workloads; citations alone don't prove correctness.

Toolkit code uses [AGPL-3.0-only](../LICENSE); third-party libraries, fonts, models and content have separate terms in [notices](../THIRD_PARTY_NOTICES.md). Don't introduce unlicensed datasets or artifacts.

For contributor trust and founder privacy, keep private identity information out of commits, fixtures, screenshots and docs. Historical private references require a separate publication scrub, not merely a README rewrite.

See [architecture](architecture.md), [privacy](privacy.md), and [docs status](PUBLIC_ALPHA_DOCS.md).
