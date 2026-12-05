# LAB practical release inventory — 2026-12-06 JST

Scope: personal offline-first LAB. No release authorization; main and research are unchanged. Code head audited: 75580edf5eeffc07f6b458398db1f2506c77aa8f.

## Current evidence
- Temporary furiten reset / discard furiten persistence: 2fe831e66d75f4993a78db1eeb4b6fcfb7396705, push CI 47572383932 / 47572383925 / 47572383959 all success.
- Terminal boundaries and double ron settlement / triple ron routing: 75580edf5eeffc07f6b458398db1f2506c77aa8f. Foundation 35/35 (47572652355), real S42 47572652380, Chromium/WebKit/offline 47572652332: all success. Triple ron tests routing, not full abortive-draw settlement.
- Prior synthetic replay 47293138558: 915/915 decisions, 8161 legal Q values, max error 0, 3001 CPU decisions, fallback 0. Not human validation.
- Native encoder SHA256 8aca9da1586ab801496ee49dc3572c3efdbcb19d5afe621350188efec84d0c31.
- Existing Phase 2 explanation separates observed facts, S42 evaluation, measured counterfactuals and general principles. Phase 3 score swap remains first-draw scoped. Phase 4 drill and history tests passed previously; formal skill measures remain disabled.

## Third-party components
| Component | Evidence | Remaining |
|---|---|---|
| @kobalab/majiang-core 1.4.1 | upstream v1.4.1 LICENSE blob 97d58eda639294e4d4d1ce47549e77bfe37d885a, copied to vendor/majiang-core.txt | retain notice in distribution |
| @kobalab/majiang-ai 1.3.0 | upstream v1.3.0 same LICENSE blob, copied to vendor/majiang-ai.txt | retain notice in distribution |
| 37 embedded tile GIFs | all 37 data URIs decoded and Git blob SHA1 compared exactly with kobalab/Majiang master tree bc4fc6a14b340daa811a8c2079aaed4ae4cc5ce5 dist/img/{tile}.gif; 37/37 matched; upstream README attributes art to http://www.civillink.net/fsozai/majan.html | confirm original artwork redistribution terms and attribution, not automatically MIT |
| Mortal/native encoder | AGPL notice, corresponding-source.tar.gz, build script, Cargo files and hashes present in assets/mortal/native-build | verify final package corresponding-source scope and applicable distribution obligations |
| S42 weights | upstream model card declares Apache-2.0; NOTICE available; standalone LICENSE at pinned revision not located | verify exact pinned source, notice and terms; do not claim clearance |
| ONNX Runtime Web 1.21.0 | bundled MIT license and JS header | exact-version third-party notices and package inventory not yet verified |

## Gates
- Training rules: model card and rank reward evidence do not certify exact training corpus or triple-ron policy. LAB currently aborts triple ron; leave formal eligibility disabled, no rule changes.
- Raw delta-Q bands are descriptive, not calibrated severity or official skill scores. Keep distinct old reference statistics.
- Phase 0 diagnostics page exists; actual iPhone measurement remains unperformed.
- Phase 1–4: current automated tests pass, but integrated acceptance, disclosure/package audit and real device test remain.
- Phase 5 research extensions are not a personal release prerequisite. No extra paid API or scheduled product-development delegation.
- Release NO-GO until unresolved redistribution/source obligations and final integration/device checks are resolved. No ETA inferred from CI completion.
