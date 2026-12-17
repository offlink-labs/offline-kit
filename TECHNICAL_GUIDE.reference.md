# Historical technical scope and acceptance

This record preserves the earlier milestone observations below. Use
[command-line workflows](TECHNICAL_GUIDE.md) for current procedures and
[runtime recovery](docs/OFFLINE_REBUILD.md) for preparation or relocation.
Earlier pending/accepted statements apply to their recorded scope.

<a id="first-run"></a>
<a id="offline-maps-and-travel-records"></a>
<a id="personal-git-projects"></a>
<a id="safety-and-offline-scope"></a>
<a id="portable-ssd-owned-runtime"></a>
<a id="preparing-the-runtime-while-online"></a>
<a id="recovery-on-a-compatible-new-mac"></a>
<a id="typical-maintenance"></a>
<a id="stop-services-and-eject-the-ssd"></a>

## Recorded runtime observations

The browser searches catalog metadata, previews bounded text,
and offers named Kiwix/VS Code handoffs for supported items. The new Content
packs panel requires explicit confirmation before a network download; Catalog
maintenance starts a local index job. Local chat uses the configured loopback
Ollama service and can save conversations under `runtime/ui/` with a 90-day
default retention. Settings can disable saving or delete UI memory without
deleting cited source files. See [M6 acceptance](docs/ui/M6_ACCEPTANCE.md) for
the completed visual, accessibility, privacy and recovery checks.
[M7 M1 acceptance](docs/M7_M1_ACCEPTANCE.md) records the disconnected rebuild,
second-account, physical recovery and measured small-workload results. Warning
memory pressure and 629.13 MiB swap growth remain documented; runtime settings
are unchanged.

The staged provisioning and core offline flows passed on the recorded M1/macOS
27.2 target. This does not validate every downloadable source, larger libraries,
or a different Mac/OS combination.

## License and release status

Original OFFLINE-KIT code is licensed under **AGPL-3.0-only**; see [LICENSE](LICENSE).
The repository and the v1.3.0 release remain private. This license choice
does not publish the repository or change its visibility. Third-party code,
fonts, tools, models and downloaded content retain their own terms; see
[third-party notices](THIRD_PARTY_NOTICES.md). No blanket license is granted
for user files or downloaded library content.

The [v1.3.0 release notes](docs/releases/v1.3.0.md) record the accepted M7
baseline, limits and rollback guidance. The [release baseline record](docs/PRIVATE_RELEASE_BASELINE.md)
records the refreshed verified backup. [M8 — Everyday use and content quality](docs/M8_PLAN.md)
is in progress. The [execution record](docs/M8_RESULTS.md) preserves 19/19
retrieval on the original set, but the [independent challenge set](docs/M8_QUALITY_INDEPENDENT_RESULTS.md)
still retrieves 0/8 answerable cases. Broader retrieval, synthesized-answer quality
and the seven-day M1 trial remain open. Runtime settings are unchanged.

## Mobile PWA planning

The [mobile planning package](docs/mobile/README.md) defines the proposed iPhone SSD companion, Safari/Chrome workflows, selective phone storage, external-app handoffs, optional Google Drive integration, and MOB-01 through MOB-10. Mobile source is reserved for `apps/pwa/`; desktop source remains in `frontend/`. Hardware feasibility and implementation are pending.

## Unified product acceptance

The [UP-00 product package](docs/product/README.md) defines the shared desktop/mobile parity matrix, frontend behavior, backend contracts and acceptance gates. [UPI-01](docs/product/UPI_01.md) adds versioned Python/browser contracts and an explicit catalog bridge with durable identities. Production frontend integration and paired device acceptance remain pending.

[UPI-02 foundations](docs/product/UPI_02.md) add shared presentation components
and desktop Appearance controls (theme, text size and motion). The separate
paired fixture review build is available with `npm run build:review` in
`frontend`; it is not the mobile production app. Mobile feasibility and paired
production acceptance remain pending.

### Desktop world-map prototype (MAP-01)

Home → Explore maps or Library → Maps opens the local worldwide overview after explicit [package preparation](docs/maps/MAP_01.md). It supports zoom 0–5; geographic search, directions and regional package management remain future work. The viewer has development-M5 evidence; target-M1 acceptance is pending. Existing M4 commands remain supported.

## Responsive frontend

The desktop frontend now provides collapsible phone/tablet navigation, visible
drive/catalog status with storage details, and compact Chat with collapsible
history and viewport-adaptive message space. Compact Library/Search details and
Download choose/review steps provide Back navigation that preserves list state. See the [responsive review and
validation record](docs/ui/RESPONSIVE_REVIEW.md). This is not a production mobile
PWA or a claim of physical iPhone/iPad keyboard or SSD compatibility.

[Use the current launch procedure](GETTING_STARTED.md#5-open-the-app).

## Questions and recommendations

Email us at [support@offlinekit.org](mailto:support@offlinekit.org).

## Related records

- [onboarding guides](docs/onboarding/README.md)
- [Maps roadmap](docs/maps/README.md)
- [Get started](GETTING_STARTED.md)
- [Git and Make](docs/OFFLINE_REBUILD.md#before-git-or-make-on-a-new-mac)
- [Custom area](docs/maps/CUSTOM_AREAS.md)
- [MAP-05 status](docs/maps/MAP_05.md)
- [portability guide](docs/M7_PORTABILITY_RECOVERY.md#moving-to-another-mount-or-mac-user)
- [M7 provisioning evidence](docs/M7_PROVISIONING.md)
- [target M1 acceptance record](docs/TARGET_M1_ACCEPTANCE.md)
- [automated offline Ollama setup](docs/OLLAMA_OFFLINE_SETUP.md)
- [config/home.Makefile](config/home.Makefile)
