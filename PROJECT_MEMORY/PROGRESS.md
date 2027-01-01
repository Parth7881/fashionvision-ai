# Development status · 1 January 2027

2 January | [801 | Reviewed handoff sync](work/2027-01-02-801-handoff.md), [800 | Project inventory](work/2027-01-01-800-coverage.md), [799 | Android inventory](work/2027-01-01-799-mobile.md). Ten local backup checks passed. Hook d5711fd verified private main, encrypted history read-back and a duplicate-free retry. Follow the [handoff procedure](../backups/HANDOFF.md) on future reviewed work. No live work or deployment. Keep release 796 intact.

1 January | [798 | Private backup verified](work/2027-01-01-798-status.md). [Recovery release](https://github.com/Parth7881/fashionvision-ai/releases/tag/fv-backup-796) completed with all 84 encrypted volumes verified against the manifest. Zero pending transfers. Owner action is separate offline key storage. Guide and documentation updated on main. No deployment or live trial. The last engineering checkpoint remains [792](work/2027-01-01-792-recovery.md).

1 January | [797 | Coverage](work/2027-01-01-797-coverage.md) and [796 | Backup and Claude handoff](work/2027-01-01-796-backup.md). All 84 encrypted volumes locally prepared. Transfer subsequently completed in 798. Use the [manifest](../backups/796/manifest.json) for independent checks. No deployment or live test. Owner keeps the recovery key offline. See 798 for final evidence.

1 January | [795 | Backup coverage](work/2027-01-01-795-coverage.md) and [794 | Chat location](work/2027-01-01-794-chat.md). Local inventory only. Remote unchanged. Next review restore dependencies when requested.

1 January | [793 | Private GitHub replication verified](work/2027-01-01-793-github.md). Supersedes the upload blocker at 792. Owner confirmed the account and authorized the reviewed snapshot. Private main at 493c426, three commits, 1,522 files byte-identical on a fresh GitHub clone. Release fingerprint matched. Zero transfer tasks pending. No continuous sync, deployment or live test. Verification note and this entry stay local until the next separately authorized backup. No owner action.

1 January | [792 | Source history and P8.03-A](work/2027-01-01-792-recovery.md). Item 6 locally addressed. Six of six groups from [784](work/2026-12-30-784-audit.md) now have local implementation and evidence. The sealed PostgreSQL drill rejected absent and damaged WAL and missing history, then applied a later deletion under simulated +600 s delay. See [checks](../output/data/recovery-792/verification.json). No timer activation, live test or deployment. Git snapshots and private conversation export are separate. Private GitHub repo created, empty on read-back. Automatic approval review blocked the broad push. Next only after informed owner approval verify ownership and scope, then private upload and read-back if permitted. No live start. Hardware-specific P2.1 integration still needs a sensor decision outside this audit.

1 January | [791 | Save timing](work/2027-01-01-791-timing.md). Clarification only. P8.03-A remains next on START per [789](work/2027-01-01-789-routing.md).

1 January | [790 | P8.02 local file index](work/2027-01-01-790-storage.md). Checked saved approval inputs and all five log digests against 789. No new implementation, live test or deployment. Five of six audit groups locally addressed. Next on START remains item 6, P8.03-A, as scoped in [789](work/2027-01-01-789-routing.md). No owner action.

1 January · [789 · Production alert routing](work/2027-01-01-789-routing.md). Audit item 5 verified locally. Both isolated profiles passed 13 rules and 16 routing decisions each, HTTPS retry and resolution, stock quarantine and independent outage checks. 85 baseline, 31 Node, nine contracts and 75 required regression cases passed. No external message, live trial or deployment. Five of six audit groups addressed. Codex next on START takes item 6, P8.03-A scheduled independent checkpoint publication, freshness monitoring and incident-time recovery with deletion reconciliation. No owner action.

31 December · [788 · Retail leads](work/2026-12-31-788-retail.md) and [787 · Docker access](work/2026-12-31-787-docker.md). Four public retail references separated from inventory. Verified 441 local product photo hashes and 3,920 linked variants. No sign-in required.

31 December · [786 · Registered station and restricted services](work/2026-12-31-786-services.md). Locally verified audit groups 3 and 4. 81 baseline checks, 31 Node cases, nine contracts and 75 managed cases, 554 measurement cases including explicit model switches, disposable Android station build, Linux sensor transport, staff login and branch selection, HTTPS switching and rollback. Scope excludes real hardware and external deployment. Two groups remained, 5 and 6.

30 December · [785 · Release evidence and required checks](work/2026-12-30-785-quality.md). Items 1 and 2 from 784 locally verified. 86 scans, 76 baseline checks, nine contracts, 31 Node tests and all 75 required cases twice. Managed preparation and verification used disposable signers and simulated binary inspection. No full client rebuild, live trial or deployment. Four groups remain. Codex next on START takes item 3 managed station profile, then 4 restricted serving and rollback, 5 production alert routing and 6 recovery freshness. No owner action.

30 December · [784 · P1 to P8 pre-live audit](work/2026-12-30-784-audit.md). Six actionable software groups remain in the supplied release paths. One reproduced release baseline error, five integration or automation gaps. No product code changed, no live trial or deployment. Codex next on START reconciles 13 missing README evidence rows and reruns the baseline before connecting the omitted suites. No owner action.

30 December · [782 · Recovery and traffic](work/2026-12-30-782-recovery.md) · [783 · Verification](work/2026-12-30-783-verification.md). Both local P8.03 groups verified, zero unstarted from the previous two. 46 passing cases plus TLS vault restore, NGINX drain and reverse switch, 11-service routed staging and offline timer validation. No live trial, full native rebuild, external signing or deployment. Real site-loss, availability and managed infrastructure remain unverified. P2.1 instrument and SDK separate. No owner action. Codex next on START performs the bounded eight-part pre-live evidence review linked in 783.

28 December · [781 · P8.02 automatic alert delivery](work/2026-12-28-781-delivery.md). Local scope verified. Isolated stock alert delivered over HTTPS, grouped 503 retry and resolution passed, outage observed, 13 rules, 16 route cases and 30 release regression tests verified. No external page, live test or deployment. Two P8 software groups remain. Codex next on START resumes P8.03-A continuous WAL recovery with separate storage and independent receipt witness, then P8.03-B cutover and drain. P2.1 hardware separate. No owner action now.

28 December · [778 · Continuity](work/2026-12-28-778-workflow.md) · [779 · P8.01 approval and inventory](work/2026-12-28-779-approval.md) · [780 · Task brief](work/2026-12-28-780-brief.md). Three local deliverables verified. 153 intended suite checks passed, 11 alert rules and isolated Docker staging checked separately. No company signing, production authorization, live trial or deployment. Codex next on START implements P8.02 isolated alert delivery. Three remaining P8 groups including offsite recovery with independent receipts and routing with drain controls. P2.1 hardware remains separate. No owner action now.

27 December · [776 · P1 and P5 release integration](work/2026-12-27-776-native.md) · [777 · Verification](work/2026-12-27-777-verification.md). Two scoped gaps implemented, zero known remaining in this pair. 243 local suite executions passed across configurations. Android disposable signature and Windows unsigned rehearsal verified. Real publisher signing and installed-device checks unverified. No live testing or deployment. Codex next on START reviews P8 provenance, inventory and release approvals. P2.1 hardware remains separate. Owner has no action.

27 December · [774 · P7 gateway](work/2026-12-27-774-gateway.md) · [775 · Test as we go](work/2026-12-27-775-testing.md). Restricted customer HTTPS implemented. 33 tests passed plus seven-service isolated staging with guest routes, quarantine alert and DB outage checks. Zero remaining identified P7 gateway code gaps. No production domain, external delivery, live trial or deployment. Codex next on START audits P1/P5 release integration. Owner has no action.

27 December · [773 · Docker status](work/2026-12-27-773-docker-status.md). Zero remaining fvcheck containers. No new engineering or deployment. P7 remains next on START.

27 December · [772 · P3/P6 supervision](work/2026-12-27-772-scheduled-checks.md). Two scheduling gaps closed locally. 157 tests passed, 11 alert rules checked, six-service isolated restart caught a mismatch and fired a quarantine alert. External delivery and production validation remain separate. No live trial or deployment. Codex next on START prepares the P7 restricted HTTPS gateway. Owner has no action.

27 December · [770 · P2.1 registered capture](work/2026-12-27-770-registered.md). Cancellation, time limits and source checks verified locally, 19 registered tests plus a saved chart replay. Physical driver and validation still blocked by absent calibrated opposing instruments. No live trial or deployment. Next independent task on START is P3/P6 preview health and stock audit scheduling unless new hardware evidence is available.

27 December · [768 · Session continuity](work/2026-12-27-768-resume.md). Next on START is [P2.1 registered depth](work/2026-12-27-764-handoff.md). Begin with the current code and evidence audit. Human testing remains deferred. Workflow saved, no product work started.

27 December · [767 · Direct workflow](work/2026-12-27-767-direct-workflow.md) · [766 · Optional research tools](work/2026-12-27-766-tools.md). Reporting preferences updated. No formatting work remains. P2.1 still awaits start. No engineering run, live trial or deployment.

27 December · [765 · Two separate handoff formats](work/2026-12-27-765-two-formats.md). Owner summary and [copy-ready AI brief](work/2026-12-27-765-ai-brief.txt) prepared. No pending formatting work. P2.1 awaits explicit start. No engineering run or deployment.

27 December · [764 · Reporting preference and next-work brief](work/2026-12-27-764-handoff.md). Reporting rules saved. No active engineering run. P2.1 registered depth review awaits owner start. No live trial or deployment.

27 December - [763 - P3 outfit preview](work/2026-12-27-763-try-on.md). Four local images verified. Zero outstanding visual requests. ImageGen illustration only. No live fit, deployment or owner action. Existing engineering priorities unchanged.

27 December · [762 · Supplied videos](work/2026-12-27-762-tutorial-review.md) · [761 · Standing evidence](work/2026-12-27-761-standing-evidence.md) · [Combined results](../output/data/detection-761/README.md). G3 local desktop and JVM. 23/23 videos, 23,833 frames, zero unprocessed. Raw desk 45/205, standing 0/205, two reference stills retained at candidate stage. No calibrated pair. Positive synthetic camera loopback passed. Codex next addresses the selected depth instrument boundary. Live trial deferred. No owner action or deployment.

27 December · [760 · Public media](work/2026-12-27-760-public-replay.md) · [Replay library](../output/data/vision-test-760/index.html) · [ZIP](../output/data/FashionVision-Replay-760.zip). Local checks on 19 clips, 20 stills and 48 separate silhouette pairs. Raw detector fired on 45 of 205 desk-only frames. Codex next checks final refusal. Exact calibrated continuous turn missing. Owner live testing deferred. No deployment.

27 December · [759 · Men’s catalogue](work/2026-12-27-759-mens-catalogue.md) · [Gallery](../output/data/mens-lab-759/browse.html) · [ZIP](../output/data/FashionVision-Mens-759.zip). 441 photos, 3,920 multi-size options, 24 review CSVs checked. Zero sample acquisition tasks remain. 911 body reference points, no approved camera fit ranges. Codex next evaluates visual tags. No owner action, live trial, production import or deployment.

26 December · [756 · pending production software](work/2026-12-26-756-production-gaps.md) · [757 · synthetic body to outfit](work/2026-12-26-757-body-replay.md) · [758 · pose trial readiness](work/2026-12-26-758-trial.md). Same generated spans with simulated depth gave zero looks then one outfit after adding chart-compatible stock. No production sizing evidence. USB device unavailable on two checks. Next Codex checks the trial package when connected. No new numbered delivery session or deployment.

26 December · [755 · Session 101 · 8.01–8.03](work/2026-12-26-755-release.md) · [Eight parts](production-101.html) · [Board](s8-03-board.png). Three planned local groups verified together. 406 test executions plus isolated Linux and Compose, alert, recovery and artifact checks passed. Zero of these local groups remain. Rehearsal only. Codex next verifies approved infrastructure and sensor integration when available. No phone or owner action now. Physical trials, signing, offsite recovery, live paging and deployment held.

26 December · [754 · Session 100 · 7.03 and 7.04](work/2026-12-26-754-account.md). Login via a signed provider fixture, explicit save, session-only opt-in, private history, edits and deletion recovery verified locally. 211 local test executions passed. [Eight parts](production-100.html) · [Board](s7-04-board.png). Four website groups locally verified in two sessions. Codex owns 8.01 next. Three planned Part 8 groups remain. No owner action now. Live email, physical tests and deployment held.

26 December · [Session 99 · 751 · 7.01 and 7.02](work/2026-12-26-751-private-guest.md) · [752 · transport](work/2026-12-26-752-guest-continue.md) · [753 · phone availability](work/2026-12-26-753-device-availability.md). Private QR, approval and temporary results verified locally with Dart, PostgreSQL and isolated Chromium. Actual transport HTTP 413 corrected. [Eight parts](production-99.html) · [Board](s7-02-board.png). Two website groups remain. Codex owns 7.03 account verification and explicit save next. Three release groups remain separately. No owner action, device trial, signing or deployment.

26 December · [750 · Session 98 · 1.A, 6.04 and 6.05](work/2026-12-26-750-stock-recovery.md). Device capability negotiation, branch change feed, session recovery, stock reconciliation and restricted audit verified locally. [Eight parts](production-98.html) · [Board](s6-05-board.png). Five of five planned stock groups locally verified in four delivery sessions. Codex next owns 7.01 private QR approval. Four website groups and three release groups remain in the independent software plan. Human checks, commissioning, signing and deployment on hold. No immediate owner action.

26 December · [748 · pre-test scope](work/2026-12-26-748-software-scope.md) and [749 · dependencies](work/2026-12-26-749-dependencies.md). Planning review only. Session 97 unchanged. Next is 6.04. No earlier human trial required to build the independent software. No implementation, deployment or immediate owner action.

26 December · [747 · Session 97 · 6.03](work/2026-12-26-747-counter-replay.md). Confirmed sale ID survives failed read and concurrent receipt closure. 184 local checks passed across six suites. Two API instances, Chromium and local x64 packaging verified. [All eight parts](production-97.html) · [Board](s6-03-board.png). Three of five stock groups locally verified. Codex owns 6.04 full reconnect next, then 6.05 reconciliation. Hardware, live trials and release approvals remain open. No immediate owner action or deployment.

26 December · [746 · Session 96 · 6.02](work/2026-12-26-746-android-stock.md). Simulated Android availability, preview cancellation, inspected return and same-tag branch isolation verified locally. 198 tests passed. Local unsigned Android bundle and packaging checks passed. [Board](s6-02-board.png) · [UI comparison](../output/gallery/screens/stock-comparison-6-02.png). Part 6 has two local groups and three remaining. Codex owns 6.03 duplicate sales and receipt replay. Windows 5.07 signing still open. No human trial, deployment or immediate owner action.

26 December · [745 · Session 95 · 6.01](work/2026-12-26-745-stock-sync.md). Branch revision, stale checkout, retry and conflicting sale checked locally. 193 local tests including 24 architecture checks. [Board](s6-01-board.png). Codex next owns 6.02 simulated Android stock availability. Four groups remain for Part 6. Trusted signing and clean Windows checks remain open under 5.07. 5.08 live work deferred. No deployment or immediate owner task.

26 December · [744 · Next work](work/2026-12-26-744-next.md). Session count remains 94. Codex recommends local stock synchronization 6.01 next. 5.07 stays open for release engineering and 5.08 stays held. No trial or deployment.

26 December · Session 94 · [741 · 5.07 reports and recovery](work/2026-12-26-741-reports-windows.md), [742 · dark dashboard](work/2026-12-26-742-dark-workspace.md), [743 · x64 rehearsal](work/2026-12-26-743-rehearsal.md). 188 automated checks across the session, repeated runs counted once. [Board](s5-07-board.png). Six groups local. One release group open for real endpoints, trusted signing and Windows verification, plus 5.08 live trial on hold. Release engineering owns the next step. No deployment or immediate owner action.

26 December · [739 · 5.06 · Session 93](work/2026-12-26-739-counter.md) and [740 · staff UX](work/2026-12-26-740-staff-design.md). Inventory checkout, recovery and inspected returns verified locally. [Board](s5-06-board.png). Six groups local. Codex next owns the remaining engineering group 5.07 reports, Windows packaging, signing and recovery. 5.08 trial held. No deployment or required owner action.

26 December · [738 · 5.05 · Session 92](work/2026-12-26-738-receiving.md). Local receiving, recovery, QR printing and count audits. 227 checks plus isolated Linux verification. [Board](s5-05-board.png). Five groups local. Codex next owns 5.06 sales and returns. Two engineering groups remain including 5.07 packaging. 5.08 held. No live trials, deployment or owner action.

26 December · [737 · 5.04 · Session 91](work/2026-12-26-737-catalogue.md). Local supplier import through new edition publication. 216 checks and Linux rehearsal passed. [Board](s5-04-board.png). Four groups local. Codex next owns 5.05 receiving and labels. Three engineering groups left plus the held trial. No live access or deployment. No owner action.

25 December · [735 · Part 5.03 · Session 90](work/2026-12-25-735-desk.md) and [736 · public comparisons](work/2026-12-25-736-references.md). 201/201 local test executions and separate isolated Linux verification. [Board](s5-03-board.png) · [Controls](../staff/DESK.md). Three local groups complete, four engineering groups left including next 5.04 catalogue review owned by Codex. One live trial held separately. No native package, live provider, real store or deployment. No action from Dhruv.

734 verification · 187/187 local executions across nine suites plus Linux startup, first-branch activation and revocation. Synthetic accounts only.

25 December · [734 · Part 5, session 2, project session 89](work/2026-12-25-734-setup.md). Local browser and Linux API checks for approved first branch, scoped offers, acceptance and old grant rejection. [Board](s5-02-board.png) · [Procedure](../staff/SETUP.md). Codex next owns 5.03 overview, role and device controls. Five engineering groups left including 5.03 and one deferred live trial. No live identity traffic, native installer or deployment. No action from Dhruv.

733 verification · 195/195 local test executions across ten suites, plus the isolated Linux image smoke test. No live result or deployment.

25 December · [733 · Part 4, session 3, project session 88](work/2026-12-25-733-release-ranking.md). P7 Linux build and isolated startup verified with disposable PostgreSQL. Staff outfit review connected to the branch API and ranking. Fixed a timeout at 2,002 editions and verified stock and exclusion rules. [Board](s4-prod-03-board.png) · [Procedure](../backend/OUTFITS.md). Two Part 4 checks open, sustained target-store load and 4.04 shopper comparison. Part 3 P6 held and P7 operational sign-off pending. No deployment. Codex next owns 5.02 first store setup offline. Owner has no test action.

732 verification · 198/198 local cases passed after isolated retries. Android signing used an ephemeral key. The Linux Docker engine was unavailable. No live deployment.

25 December · [732 · Part 3, session 8, project session 87](work/2026-12-25-732-release.md). P7 local engineering. Store-scoped signed approvals, worker heartbeat, stop and drain, Android signing rehearsal and deterministic Linux build input. [Board](s3-prod-07-board.png) · [Runbook](../backend/RELEASE_TRY_ON.md). Two groups still open. Codex owns Linux image build and startup verification on an available builder. P6 joint field work remains held. P7 operational sign-off, production signing, site monitoring, rollout and recovery remain pending. Zero deployments. No release estimate.

25 December · [731 · Part 3, session 7, project session 86](work/2026-12-25-731-paired.md). P2–P5 implemented locally together for one approved top. 350 local test executions passed across nine suites including the corrected QR path. [Board](s3-prod-05-board.png) · [Operations](../backend/TRY_ON.md). P1–P5 local. Two groups remain. P6 joint live trial held at owner request. P7 release and operational commissioning pending. No live provider, signing or deployment. Part 2 equipment integration and four field checks unchanged.

25 December · [730 · Part 3, session 6, project session 85](work/2026-12-25-730-preview-controls.md). P1 implements per-store reservations, independent receipts, image cleanup and an expiry sweep on the existing service path. 167 local tests passed. [Board](s3-prod-01-board.png). Six production groups remain including next. Codex owns P2 protected consent and exact media resolution, followed by P3 independent review, P4 provider operations and P5 store and private flows. P6 live work held, P7 deployment pending. Part 2 hardware integration and four field checks stay open. No release estimate.

25 December · [727 · Part 2.1, session 73, project session 84](work/2026-12-25-727-store-depth.md) · [728](work/2026-12-25-728-capture.md) · [729](work/2026-12-25-729-verification.md). Opt-in store depth release compiled unsigned. 979 local test cases passed including generated paired depth grids to the API and disposable catalogue. Next for Codex is hardware-specific integration with an independently calibrated source. The Vivo alone is unverified. Four field checks deferred to session 74 or later. No deployment. [Board](s2-73-board.png).

25 December · [726 · Remaining Part 2 work](work/2026-12-25-726-part2-status.md). Status only. Session 72 remains latest. Four field checks deferred. Verified depth integration remains open in 2.1.

25 December · [725 · Part 2.1, session 72, project session 83](work/2026-12-25-725-sections.md). Isolated Section Check pairs ARCore image, visible rows and depth. 897 local tests passed counting shared cases once. No live run or deployment. Next for Codex is qualifying an independent range source and integrating verified observations with the store. Four field checks remain on hold until owner resumes, session 73 or later. [Board](s2-72-board.png).

25 December · [724 · Single-session feasibility](work/2026-12-25-724-feasibility.md). Part 2.1 still needs verified acquisition and store integration. Four live checks on hold. No change in delivery count.

25 December · [723 · Depth impact](work/2026-12-25-723-impact.md). Major dependency for automatic sizing. No change to session counts or the four deferred checks.

25 December · [722 · Part 2 status](work/2026-12-25-722-status.md). Session 71 local scope done. Depth acquisition and integration open, four field checks deferred. Release remains on hold.

25 December · [721 · Part 2.1, session 71, project session 82](work/2026-12-25-721-surface.md). V60e ARCore support confirmed in Google’s list. Earlier Camera2 inventory showed zero depth outputs. 0/80 usable targeted slots earlier. Isolated section reader, biased-range counterexample and simulated paired adapter to store. 917 local tests passed, four Android lint warnings. Codex next needs an independently verifiable, synchronized depth source. No device install or rollout. Four field checks deferred from session 72. [Board](s2-71-board.png).

25 December · [719–720 · Part 2 readiness](work/2026-12-25-719-readiness.md). Clarification only. No change to the release hold or session count.

25 December · [717–718 · Depth adapter scope clarification](work/2026-12-25-718-depth-scope.md). No new session. Codex must establish a viable source for the independent depth inputs. Four field checks remain deferred.

25 December · [716 · Part 2 session 70, project session 81](work/2026-12-25-716-station.md). 875 local checks passed. New optional depth evidence, short-lived feed, service, station retirement, mobile handling and generated H.264 chart replay. No hardware adapter or field certification. Four live checks deferred. Codex next on Part 2 needs an independent instrument source before physical verification. Separate 5.02 queued. [Board](s2-70-board.png).

25 December · [712 · Part 5.01 existing staff](work/2026-12-25-712-desktop.md) and [713 · readiness](work/2026-12-25-713-readiness.md). Session 80. Local browser, service and database scope 133/133 passed with simulated identity. Rust, Cargo and MSVC absent. No Windows executable, live testing or rollout. Next Codex 5.02 first store setup, invitations and recovery. Six local groups including next, one live group deferred. [Landscape](s5-01-board.png).

25 December · [710 · 4.02–03 store pairings and app integration](work/2026-12-25-710-outfits.md) and [711 · verification](work/2026-12-25-711-verification.md). 323 local tests passed across nine suites after fixes and a clean DB rerun. Opt-in manual and synthetic camera ranking, approvals, exclusions, saved history and stock refresh. Part 4 sessions 2, project sessions 79. 01–03 local pilot done, 04 live deferred. No deployment. Codex next handles 5.01 Windows staff access and branch selection. [Board](s4-03-board.png).

25 December · [709 · Photo and video check](work/2026-12-25-709-media.md). Same 4.01 session. 6/6 local media tests, 4 looks and 240 derived frames. Stock change moved the preferred look from 02 to 04. Fixed studio layout only. 25 Part 4 checks passed overall. 4.02 next. No live test or deployment.

25 December · [708 · Offline outfit comparison](work/2026-12-25-708-ranking.md). 4.01 done. 14/14 rule checks including 486 enumerated cases, 5/5 local store tests, 130 regressions. Existing app order unchanged. 78 completed sessions. Codex next handles 4.02 pairing approvals and explicit preferences, then 4.03 integration. 4.04 live deferred. [Board](s4-01-board.png).

25 December · [707 · Previous pending local work verified](work/2026-12-25-707-carryover.md) and [706 · Part 3.05–07 combined](work/2026-12-25-706-preview-service.md). Local shirt preview service, reviewer gate and opt-in Flutter flow. 352 tests passed across seven suites with a simulated provider and approvals. 77 sessions done, 01–07 local pilot done, 08 deferred. Production inputs, review and operational controls open. No live use or deployment. Next for Codex is Part 4.01 offline outfit baseline. [Landscape](s3-07-board.png).

25 December · [705 · All live tests deferred](work/2026-12-25-705-live-hold.md). No new delivery session. Part 3 local 01–04 done, 05 service next for Codex, 06–07 pending, 08 deferred. Three development groups and one live group left. Recall all parts together on request.

25 December · [704 · Part 3.04 local garment checks](work/2026-12-25-704-garments.md). Five generated examples. 41 preview and 24 architecture tests pass. Visual scale concern open. No production end-to-end service or live provider evidence. Sessions 01–04 local scope done. Codex next builds 05 preview service, four groups including 05 remain. Part 2 physical work last.

25 December · [703 · Part 3 offline model review](work/2026-12-25-703-model-review.md). Sessions 01–03 complete. 29/29 preview and 24/24 architecture tests passed. Codex next checks garment identity and eligibility in 04. Five groups remain including 04. No provider chosen, paired live benchmark pending before release. No customer processing, device run or deployment.

25 December · [702 · Reporting preference saved](work/2026-12-25-702-status.md). No new delivery session. Part 3 groups 01–02 done, 03 model review next for Codex, 04–08 pending. Six remain including 03. Part 2 field checks deferred.

25 December · [701 · Blueprint review and preview experiment](work/2026-12-25-701-preview.md). Part 3 session 02 done. A.1 recorded, 21/21 synthetic and 24/24 design checks passed. Codex next reviews candidate dependencies, rights, privacy and costs in 03. Six work groups remain. No external processing, live trial or deployment. Part 2 physical checks stay last.

25 December · [694 · Master architecture](work/2026-12-25-694-master.md). Part 3 planning session 1 complete. Eight parts mapped. 24/24 local design checks. No live rollout. Codex next builds a synthetic adapter and consent tests. Part 2 session 70 remains deferred.

25 December · [Part 3 overview](work/2026-12-25-691-part3.md). Planning started. Codex next defines preview criteria. Part 2 physical checks deferred.

25 December · [Session 70 supervised software](work/2026-12-25-688-software.md). 2.3–2.5 local fixes verified, 810 passed, 9 skipped. No deployment. Codex and owner next verify 2.1 depth before the four live checks.

25 December · [Final physical test reminder](work/2026-12-25-687-reminder.md). Before the Part 2 physical trial, remind Dhruv about 2.1 depth and independent stand alignment. Four live areas remain.

25 December · [Two-reference lab](work/2026-12-25-685-reference.md). Session 70, 2.1 partial. Automatic rail correction implemented. Independent body alignment unresolved. Four live areas open.

25 December · [Owner acceptance](work/2026-12-25-684-checklist.md). Session 70. Synthetic point error PASS only. 2.1 checklist 6/8. Next 2.3 privacy review. Live calibration remains off.

25 December · [Single lens range study](work/2026-12-25-681-axial.md). 2.1 active. Synthetic moving lens recovered two static estimates but zero of three cases qualified. Four field areas open.

25 December · [Clearance sensitivity](work/2026-12-25-680-gap.md). 2.1 active. Fixed 5 cm assumption rejected. No live change.

25 December · [Boundary and depth review](work/2026-12-25-679-depth.md). Session 70, 2.1 active. Synthetic boundary improved. No single-camera torso depth verified. Four field areas open.

25 December · [Depth replay](work/2026-12-25-678-depth.md). Session 70. Foot-based transfer reduced synthetic mean absolute width error but failed the offset control. No activation.

25 December · [2.1 synthetic video](work/2026-12-25-676-video.md). Compressed badge fix local only. Wrong-plane span remains biased. Physical comparisons 0/6.

25 December · [2.1 offline review](work/2026-12-25-675-review.md). Session 70. Local review implemented, 531 passed, 9 skipped. No approved profile. 0/6 physical comparisons, four live areas remain.

25 December · [Front](work/2026-12-25-672-gap.md) · [Turn](work/2026-12-25-673-turn.md) · [2.1 projection check](work/2026-12-25-674-plane.md). Session 70. Single-plane assumption unverified. Four field areas remain.

25 December · [2.1 tape diagnostic](work/2026-12-25-670-tape.md) · [Physical limits](work/2026-12-25-671-reference.md). Session 70. One wall image readable. Independent checks 0/6. Four live areas open.

25 December · [Live report](work/2026-12-25-665-live.md) · [Status](work/2026-12-25-666-status.md) · [Pair confirmed](work/2026-12-25-667-pair.md). Session 70. Owner confirms both views. Four field checks open.

[Synthetic MP4 replay](work/2026-12-24-664-replay.md) · Session 70. Standard accepted and both warnings reproduced locally. Four field checks open.

[Two clip review](work/2026-12-24-661-clips.md) · Session 70. SIDE reached 1/2 before scale warning. Four field checks open.

[Monitor](work/2026-12-24-659-monitor.md) · [Side timeout](work/2026-12-24-660-side.md) · Session 70. FRONT complete. SIDE needs floor margin. Four field checks open.

[Vivo status](work/2026-12-24-658-status.md) · Session 70. Idle, end to CLOSED 190 ms. Pair outcome unknown. Four field checks open.

[Vivo launch](work/2026-12-24-657-launch.md) · Session 70. Outline Check opened. Four field checks open.

[Virtual markers](work/2026-12-24-655-virtual-markers.md) · [Direct human trial](work/2026-12-24-656-human.md) · Session 70. 16 expected detector outcomes. Four field checks open.

[Station review](work/2026-12-24-654-station.md) · Session 70 active. Distance within range, station unverified. Four live checks open.

[Vivo connection](work/2026-12-24-652-usb.md) · [Empty wall control](work/2026-12-24-653-background.md). Session 70 active. No false person on the empty image. No usable scale. Four field checks remain.

[Updated framing](work/2026-12-24-651-framing.md) · Session 70. Empty framing suitable for preview. Four field checks remain.

[Empty framing](work/2026-12-24-649-framing.md) · Session 70 active. Allow more foot room. Four joint checks remain.

[Blue wall](work/2026-12-24-647-blue-wall.md) · [Vivo ready](work/2026-12-24-648-vivo.md). Session 70 remains active. Review empty framing next. No new live trial.

[Session 70 setup](work/2026-12-24-644-joint.md) · [Generated checks](work/2026-12-24-645-generated.md) · Active. Four field checks open. Local tests passed. No live camera, install or deployment. [Board](SESSION_BOARD.html).

[Return to Part 2](work/2026-12-24-643-resume.md) · Session 70 next, starting with station readiness. Four joint checks remain.

[Interview PDF](work/2026-12-24-622-interview-guide.md) · [Role coverage and checks](work/2026-12-24-623-jd-guide.md). Portfolio preparation only. No new engineering session.

[Interview examples](work/2026-12-24-620-interview-examples.md) · [Fashion Vision JD coverage](work/2026-12-24-621-jd-coverage.md). Evidence clarification only. No engineering status change.

[Interview preparation](work/2026-12-24-618-interview-prep.md) · [JD evidence](work/2026-12-24-619-interview-jd.md). No engineering change or new session. Part 2 retains four open joint checks.

[Part 2 · Quality review](work/2026-12-23-617-quality.md) · Only 2.2 closed for the prior live pose demonstration. Four joint checks remain. Circumference model error and live camera release need verification. No new run or deployment. Session 70 starts with joint station review led by Codex.

[Session 70 · Next joint checks](work/2026-12-23-616-joint-checks.md) · The owner clarified timing. Four joint checks are next, starting with physical scale and station readiness. No new trial or code in this clarification.

[Part 2 · Session 69 store camera integration](work/2026-12-23-614-store-camera.md) · [Single-session scope](work/2026-12-23-615-single-session.md). Five engineering items completed in the opt-in supervised build. Generated store replays gave two expected shirt labels and one refusal. Vivo camera-free native spans matched desktop. 884 local passes, seven optional skips. No live stream or deployment. Codex owns station review before the four deferred joint checks. [Session board](SESSION_BOARD.html).

[Part 2 · Store integration scope](work/2026-12-23-613-store-scope.md) · Codex clarified the remaining mobile and backend work. No new session or test. Four field checks deferred.

[Part 2 · Next owner](work/2026-12-22-612-ownership.md) · Codex owns the remaining store app integration and local verification. Session 68 covered the separate lab. Four joint field checks remain on hold. Status clarification only.

[Session 68 · Automatic trial sizes](work/2026-12-22-611-auto-fit.md) · Android Measurement Lab now takes a stable two-view measurement directly to independent shirt and trouser suggestions. Six desktop RGB replays passed across two chart configurations. 753 other local checks passed, seven skipped. No device or deployment activity. Four field outcomes still deferred. Codex owns station and privacy review before participant work.

[Session 67 · Offline comparison complete](work/2026-12-22-610-wear.md) · Station error check corrected. Hidden automatic-site comparison added. 136/136 local tests passed. Public article control produced 33 matching-size observations across 522 shirt and pants cases. No estimate of camera fit accuracy. Four field outcomes deferred by owner. Codex owns reviewing the station and enabled lab before new participant work. No phone, release or production changes.

[Session 43–67 estimate review](work/2026-12-22-609-estimate.md) · Status explanation only. Session 67 remains active, four sections open.

[Setup](work/2026-12-22-606-setup.md) · [Timer](work/2026-12-22-607-timer.md) · [Idle confirmation](work/2026-12-22-608-idle.md) · Same Session 67. Updated board and preview verified.

[Session 67 · Camera-free lab](work/2026-12-22-605-lab-privacy.md) · 204 local checks passed including formerly blocked API and database tests. Vivo privacy suite passed and owner observed automatic clear. Timed runner exited 124, no elapsed verdict. Both temporary packages removed. Codex owns review of independent station geometry before live metric testing. No new physical reference or blind wear case. Four sections open.

[Status](work/2026-12-22-603-status.md) · [Confirmation](work/2026-12-22-604-status.md) · Session 67 still active. Four areas open. No new trial.

[Session 67 · Station correction](work/2026-12-22-602-station.md) · [Combined scope](work/2026-12-22-600-scope.md). 641/641 across measurement, Android JVM and offline fitting. Correction requires externally supplied geometry. No live timer, independent scale (0/6), human cm or blind wear evidence. Four areas open. Codex owns field readiness. Default APK restored, no deployment.

[One-session feasibility](work/2026-12-22-599-one-session.md) · Same Session 67, four open areas. Codex owns feasibility at torso depth first. No new trial or completion claim.

[Part 2 outcome review](work/2026-12-22-598-accountability.md) · Four areas still open after Sessions 65–67. No new session. Codex owns the unresolved torso-distance scale and separate lab privacy verification. No repeated wall or pose capture.

[Session 67 active · Automatic tape reading](work/2026-12-22-597-tape.md) · 531 local checks passed. Two historical photos returned 119.56 and 119.61 cm between outer strip top edges. Two refused. Offline only. Independent station checks 0/6, lab timer still open after approval timeout. Codex owns review of a reference at torso depth with a documented error bound before metric use. No new phone run or deployment.

[Session 66 follow-up](work/2026-12-22-596-timer.md) · Automatic approval review timed out on the isolated foreground timer and dashboard screenshot. No new install. Keep the lab timer unverified. Static board links checked.

[Session 66 · Automatic image to example chart](work/2026-12-22-595-image-chart.md) · Closed the [manual handoff gap](work/2026-12-22-594-delay.md) in Measurement Lab only. Generated RGB frames on Vivo ran through both models, geometry and local example chart lookup. Marked pair matched IM33 M, withheld IM26. A different unmarked shape gave estimates only. Owner has no new equipment requirement for this software check. Physical station still 0/6 verified, no human cm or wear claim. Codex owns station feasibility review with an independent reference before any metric participant trial.

[Existing tapes](work/2026-12-22-593-same-tapes.md) · [Purpose of the reference](work/2026-12-22-592-reference-purpose.md) clarified. No new session. The outline trial still reports pixels only. Codex owns review of the scale setup.

[Session 65 complete · width and timer](work/2026-12-22-591-width-timer.md) · 609 local tests passed. Vivo generated geometry 12/12 across two rotations, synthetic result cleared at 60.042 s. 2.1 physical comparisons 0/6 verified. One 2.2 pose pair confirmed. 2.3 integrated privacy, 2.4 girth and 2.5 blind wear outcomes remain open. Codex owns delivered-stream review. Owner can check instrument specs. No repeated Wall trial, automatic size or deployment.

[Session 65 · live Wall result](work/2026-12-22-590-optics-result.md) · Vivo matched 11/11 sampled frames. Correction mode and active physical lens ID missing. CameraX timeout to CLOSED 197 ms. No repeat. Physical calibration 0/6 verified. Same session for setup, no metric or fit approval.

[Session 65 · Vivo readiness](work/2026-12-22-589-wall-ready.md) · USB authorized. Link Probe foreground, Idle and Wall available. No new session counted.

[Session 65 · active](work/2026-12-22-588-optics.md) · Empty-scene optics diagnostic built, 85 JVM checks passed, signed default probe updated on Vivo user 0. Awaiting an owner-initiated Wall result. Remain on Session 65 for the response. Four Part 2 areas still open.

[Session 64 · combined verification](work/2026-12-22-584-combined.md) · 723 local checks passed. Vivo outline, privacy and metric section fixtures passed without a camera start. [Chart comparison](work/2026-12-22-587-public-charts.md) is offline only. Active Part 2. Four areas remain. Next physical verification depends on an independent reference. No automatic store sizing or deployment.

[Session 63 · live pose outcome](work/2026-12-22-583-live-pair.md) · Owner reports Both views detected on the updated Vivo trial. Close 2.2 for that capture. [Pilot scope and joint verification](work/2026-12-22-582-fit-scope.md) · Four areas open. Session 64 starts with independent scale and privacy readiness. No new session or deployment.

[Part 2 status and next action](work/2026-12-22-581-part2-status.md) · Review only. 63 sessions recorded in Part 2. One updated live pair is the next check. Five areas still open. No new trial or deployment.

[Reply language](work/2026-12-22-578-hinglish.md) · Roman Hinglish saved as the default for Codex replies. No change to the ongoing trial.

[Session 63 · synthetic room replay](work/2026-12-21-576-room-replay.md) · Both views accepted in the Windows host replay. Only the higher-resolution wall variant confirmed 3/3. Six negative cases withheld a pair. Next is one voluntary fixed-phone verification. No live pass, centimetre or fitting proof, or deployment.

[Session 63 · connected lower outline](work/2026-12-21-575-connected-feet.md) · [Rear trial](work/2026-12-21-570-side-timeout.md) reached SIDE 1/2, then scale rejection. Detached floor noise reproduced separately and fixed in the Vivo trial. Both builds 77/77 and measurement suite 519/519. No live pass or release. One optional fixed-support verification remains for this outline stage.

[Session 63 · SIDE review](work/2026-12-21-569-side-frame.md) · [Live rear trial](work/2026-12-21-566-side-reached.md) reached SIDE. Front accepted, wall 3/3 visible, stable side candidates failed cross-view consistency. No complete pair confirmed. Updated debug app on Vivo, camera off. Owner may verify one voluntary run, Codex to review status. No measurement or release approval.

[Session 63 · FRONT reference](work/2026-12-21-565-front.md) · Updated pose illustration delivered. Next voluntary live pair still open.

[Session 63 · video and hints](work/2026-12-21-564-outline-hints.md) · [Rear recheck](work/2026-12-21-562-rear-recheck.md) timed out at FRONT 0/2 despite Wall 3/3. Video also shows a profile while FRONT was requested. Revised guidance installed on Vivo. Both builds 70/70 JVM, measurement 519/519, offline device checks passed. Live pair still open, Codex to assess next voluntary status. No deployment.

[Session 63 · pose guide](work/2026-12-21-561-pose-guide.md) · FRONT and SIDE illustrated. No change to trial results.

[Session 63 · front gap](work/2026-12-21-559-front-gap.md) · [Rear mode](work/2026-12-21-552-rear-wall.md), [first incomplete attempt](work/2026-12-21-554-rear-result.md), [auto-finish and timeout](work/2026-12-21-556-auto-finish.md). Live wall 3/3 at timeout, FRONT 0/2. Revised front arm checks installed, 66/66 JVM each, synthetic Vivo pass. Await voluntary pair. Physical accuracy and deployment open.

[Session 63 · Vivo Outline Check](work/2026-12-21-549-outline-check.md) · Separate pixel-only trial installed and launched. Both builds passed 60 JVM tests each. Model-enabled suite 519/519. No-camera Vivo smoke passed. First live result unconfirmed. Independent physical comparison 0/6, no deployment. [Board](SESSION_BOARD.html).

[Session 63 · human trial readiness](work/2026-12-21-548-human-readiness.md) · Last confirmed Vivo v5 excludes body mode. Separate experimental build compiled earlier, participant readiness unverified. Physical comparison 0/6. No human run or deployment. Codex owns trial build and setup review.

[Session 63 · physical test timing](work/2026-12-21-547-physical-timing.md) · Schedule clarified. Physical scale 0/6, next when camera, target and independent reference are ready. No retake requested. No new trial or deployment.

[Session 63 · automatic wall tabs](work/2026-12-21-546-auto-tabs.md) · Local second-photo replay found 3/3 upper edges without marker windows. Outer gap approximately 120 cm using five manual tape points. Measurement tests 519/519. Independent physical comparison remains 0/6. No device trial or deployment.

[Session 63 · second photo reused](work/2026-12-21-545-existing-wide.md) · No retake needed. Automatic detector refused. Manually located upper-edge comparison approximately 120 cm. Independent physical survey 0/6. No human capture or deployment.

[Session 63 · single tape](work/2026-12-21-544-single-tape.md) · Owner has only the mounted white tape. Separate tape request withdrawn. Current photo diagnostic offered, no independent scale evidence.

[Session 63 · outer gap](work/2026-12-21-542-outer-gap.md) · One separate soft-tape reading pending. Middle placement does not affect this comparison.

[Session 63 · photo gaps](work/2026-12-21-541-photo-gaps.md) · Earlier 40 and 80 cm gaps identified. Current middle position unconfirmed. No independent verification or new camera trial.

[Session 63 · wall-only setup](work/2026-12-21-540-wall-only.md) · [Archived measurements](work/2026-12-21-539-wall-gap.md) replayed. Local tests 512/512. Await current printed positions for spacing only. Independent survey 0/6. No participant trial or deployment.

[Second photo](work/2026-12-21-538-second-photo.md) · Earlier middle marking near 94 cm confirmed visually.

[Earlier wall photos](work/2026-12-21-537-wall-photo-readings.md) · Middle strip near 94 cm in these views, later moved near 114 cm. Separate soft-tape readings still pending.

[Soft tape span](work/2026-12-21-536-soft-tape-span.md) · 200 cm available, graduation reported, accuracy unspecified. Manual wall comparison pending.

[Separate soft tape confirmed](work/2026-12-21-535-separate-tape.md) · Session 63 setup. Reach and accuracy still unknown.

[Wall marks identified](work/2026-12-21-534-wall-marks.md) · Existing 54, 114 and 174 cm setup. No re-marking. Independent reference still unconfirmed.

[Yellow tool clarification](work/2026-12-21-533-yellow-tool.md) · Session 63 setup only. Distinguish the earlier drawing scale from a flexible tape before use.

[Setup before 63](work/2026-12-21-532-next-setup.md) · Equipment clarification only. Check the existing tailor tape before arranging another reference. Session count unchanged.

[Session 62 · final](work/2026-12-21-531-lighting.md) · [Live results](work/2026-12-21-527-vivo-contrast.md) · [Landscape](SESSION_BOARD.html). Vivo v5 revised screen 912.0 and 911.8 for 916, mean absolute error 0.45%. Third event under changed lighting returned no reading. No retake. 512/512 local tests. Codex owns physical comparison when equipped, 0/6 verified. No participant trial, fit result or deployment.

[Next action](work/2026-12-21-525-next.md) · Status only. Part 2 remains at 61 completed. Session 62 is next, independent physical audit still 0/6. No new capture or deployment.

[Session 61](work/2026-12-21-524-screen-result.md) · [v5 UI fix](work/2026-12-21-523-result-first.md) · [Landscape](SESSION_BOARD.html). Default v5 verified on Vivo. Local replay 916.2 mm for virtual 916 mm. 512 measurement and 58 probe JVM tests passed. Neither v4 event yielded a recoverable reading. Vivo v5 Object 0/1 usable, last hint missing pink marks. Revised target 6/8 simulations, live unverified. Physical audit 0/6 verified. Codex owns the independent comparison when equipped. No participant, shirt score or release.

[Session 60](work/2026-12-21-518-depth-guard.md) · [Session 59 live privacy and synthetic replay](work/2026-12-21-517-vivo-object.md). v3 Home return clear. Default v4 on Vivo refused both simulated depth shifts with correctly located checks. 19/20 generated cases met desired behaviour. Correlated bad marks still produced a 6.52% error. Physical survey 0/6 verified. No participant test or deployment. Codex owns 61 for independent physical scale when equipped, then conditional consented comparison. [Landscape](SESSION_BOARD.html).

[Session 59 · interruption](work/2026-12-21-516-pause.md) · Owner reported 338 ms from pause to CLOSED. Android access ended after 3.622 s and no new access appeared on the follow-up check. Two timing observations collected, no body accuracy inference. Confirm visible clearing and availability of marks for the object check.

[Session 59 · timeout](work/2026-12-21-515-timeout.md) · Owner reported 189 ms from timeout request to CLOSED on the Vivo. Android shows a completed 7.105 s Link Probe camera access. Await the separate Home check. No new session or deployment.

[Session 59 started](work/2026-12-21-514-device-trial.md) · Vivo updated to default Link Probe v3. Installed digest matched, launch alone caused no new camera access. Await owner-controlled empty-wall checks. No participant capture or deployment.

[Session 58 · combined coding](work/2026-12-21-513-combined-code.md) · 827/827 local automated checks, 16/16 synthetic span comparisons after edge refinement. Separate default and supervised v3 builds verified locally. No installation, live camera, wearer or deployment. Manual pilot only. Next 59 starts with the default build, empty-wall release timing and then object scale if equipped. Codex owns device checks, owner controls live Start. Five real checks open. [Landscape](SESSION_BOARD.html).

[Request 512 · clarified session plan](work/2026-12-21-512-session-plan.md) · Part 2 remains at 57 done. Codex owns 58 next. [Dashboard](SESSION_BOARD.html) shows tentative 59–62 separately for physical scale, camera measurement, real body comparison and actual shirt fit. Production belongs to Part 8. No new device run or delivery session.

[Session 57 pilot review](work/2026-12-21-510-pilot-review.md) · [Real checks across all eight parts](work/2026-12-21-511-real-accuracy.md). 512/512 measurement tests and 8/8 contract checks passed. Local store debug APK has no camera permission. Rechecked one prior live display pair, no new device trial. Manual supervised pilot only. Physical 0/6 verified. Automatic body sizing, garment fit accuracy and production unverified. Codex owns 58 for Home versus timeout on an empty scene and the independent physical check when equipped. [Landscape board](SESSION_BOARD.html).

[Session 56](work/2026-12-21-506-board-capture.md) · 699/699 local checks passed. Vivo Link Probe v2 detected a single live synthetic display pair with 0.26% front and 0.77% side error, row 280 exact. [Mode](work/2026-12-21-507-board-choice.md), [camera off](work/2026-12-21-508-camera-off.md) and [result](work/2026-12-21-509-live-readout.md) counted once. Physical 0/6 verified, automatic sizing off, no human or production trial. Codex owns 57 for a pilot review separating manual fitting from camera readiness. [Landscape board](SESSION_BOARD.html).

[Session 55 combined](work/2026-12-21-504-scale-privacy.md) · 779/779 local checks. Vivo Grid Probe v11 passed 12/12 synthetic cases with cancellation and copied-buffer clearing. [Home check](work/2026-12-21-505-home-check.md) confirmed off on return, early stop timing unresolved. Inference Probe passed 12/12 synthetic spans and 4/4 refusals. Two false positives rejected with distance evidence. Physical 0/6 verified. Manual fitting only. No human or production trial. Codex owns 56 for non-person front/side capture and fallback, with independent survey when equipped. [Landscape](SESSION_BOARD.html).

[Vivo reconnect](work/2026-12-21-502-vivo-reconnect.md) and [continue](work/2026-12-21-503-continue.md) belong to Session 54. One session counted.

[Session 54 combined](work/2026-12-21-501-android-spans.md) · 583/583 measurement and Android checks passed. Flutter and loopback rerun blocked. Vivo matched all three expected synthetic sections and refused the straight waist. Ellipse only 3/15 within the virtual budget. Physical girth, fitting and release unverified. Codex owns independent scale feasibility in 55. [Current board](SESSION_BOARD.html).

[Grouping proposal](work/2026-12-21-500-session-grouping.md) · Seven planned boxes could share four or five work sessions through a first review, subject to evidence. No renumbering or delivery session started. Part 2 stays at 53 done.

[Landscape session board](work/2026-12-21-499-landscape.md) · Reporting layout only. All 60 session entries opened and the overview fit 10 landscape viewports without scrolling. Part 2 stays at 53 done with 54 next and six more planned. No new engineering session or phone trial.

[Session reporting and current plan](work/2026-12-21-498-session-board.md) · 56 sessions recorded across the project. Part 2 remains at 53 done. Session 54 is next for matched torso spans. Seven proposed work sessions through the first review, subject to results. No new engineering session, phone run or release.

[Part 2 scope clarification](work/2026-12-21-497-part2-map.md) · Three Android span checks grouped under pilot area 2. Session 53 complete, 54 next. No new session or trial.

[Session 53 Android outline](work/2026-12-21-496-android-outline.md) · 755/755 local tests passed. Vivo zero-permission probe matched Windows on 12 rotations of three fixtures, minimum IoU 99.863%, blank correctly empty. Median 374 ms. No camera, customer sizing or deployment. Codex owns matched torso spans next. Five pilot evidence areas open.

[Session 52 direct outline](work/2026-12-21-495-direct-mask.md) · Opt-in direct LiteRT replay passed 501/501 local tests with both engines enabled. Same synthetic display discrepancies retained. No new phone trial, participant result or deployment. Codex owns device parity on public or synthetic inputs. Five pilot areas open.

[Session 51 Vivo board result](work/2026-12-21-494-vivo-board.md) · Analyzed one actual phone recording of the synthetic display. Corrected same-frame marker recovery. Filtered mode refused the pair. Unfiltered replay measured 375.2 and 257.1 virtual mm, errors 1.26% and 1.12%. 495/495 local measurement tests passed. Codex owns independent verification on new geometry. No verified chest, real fit or release.

[Session 51 recording](work/2026-12-21-493-board-recorded.md) · Owner reports recording completed. ADB connected. Codex owns the selected file check. No new development session.

Session 51 setup · [Display check](work/2026-12-21-490-board-visibility.md), [visible board](work/2026-12-21-491-board-visible.md) and [recording steps](work/2026-12-21-492-board-steps.md).

[Part 2 session 51](work/2026-12-21-483-usb-board.md) · Verified the connected Vivo offers MTP and PTP without a Webcam choice. ADB authorized. Timed screen and local board-video path ready. 492/492 local measurement tests passed. No physical measurement, customer trial or release. Codex owns checking the designated board clip.

Same session · [USB route](work/2026-12-21-484-usb-route.md), [inventory](work/2026-12-21-485-usb-inspection.md), [debugging](work/2026-12-21-486-usb-debugging.md), [options](work/2026-12-21-487-developer-options.md), [switch](work/2026-12-21-488-debugging-route.md) and [result](work/2026-12-21-489-webcam-result.md).

[Part 2 session 50](work/2026-12-21-482-torso.md) · Automatic front and side torso spans in local replay and a synthetic display camera command. 489/489 local tests passed. Camera transport simulated. No live device, participant, verified chest, sizing or deployment. Five evidence areas open. Codex owns checking a compatible physical camera and protecting participant privacy.

[Shirt check](work/2026-12-21-481-shirt-check.md) · Session 49 follow-up. Manual comfort reported. Local exact-point test returned 20 matches and 17 no-candidate cases as expected. No camera or independent size prediction. Codex owns the measurement rule check.

[Private reading reported](work/2026-12-21-480-reading-ready.md) · Part 2 stays at 49 sessions. Measurement site unconfirmed. No value or fit result received. Codex owns site compatibility review. Camera sizing remains on hold.

[Soft tape clarification](work/2026-12-21-479-soft-tape.md) · Part 2 remains at 49 sessions. No measurement or live trial. Codex owns checking that any future prediction uses the same chest location.

[Part 2 session 49](work/2026-12-21-476-shirt-chart.md) · [Label](work/2026-12-21-477-label.md) and [fit](work/2026-12-21-478-fit.md). Matched a physical shirt to the Pantaloons article. Verified 25/25 unit pairs in the reference chart. No fitting software change, wear verdict, phone test or deployment. Five pilot areas remain open. Codex owns the comparison after independent measurements.

[Equipment use](work/2026-12-20-475-equipment-use.md) · Part 2 remains at 48 sessions. Explained independent scale, body measurement and wear checks. No trial initiated.

[Items to arrange](work/2026-12-20-474-arrange.md) · Clarification only. Part 2 remains at 48 sessions. Codex owns the marker layout before printing.

[Physical equipment](work/2026-12-20-473-physical-setup.md) · Setup guidance only. Part 2 remains at 48 sessions. Codex owns marker layout and camera checks before a trial. No purchase or capture requested.

[Part 2 remaining scope](work/2026-12-20-472-part2-status.md) · Status only. 48 sessions counted, five pilot areas open. Production belongs to Part 8. Codex owns the next independent scale check.

[Part 2 session 48](work/2026-12-20-470-release-check.md) · [Pilot and public evidence](work/2026-12-20-471-evidence-scope.md). 737/737 distinct local checks passed. Fixed false distance comparisons and missing store selection icons. Added exact variant and revision wear scoring. No eligible store pairs, no live phone trial and no production target. Local unsigned pilot bundle verified for packaging only. Five pilot areas and seven project streams remain open. Codex owns checking the next independent physical reference or approved store trial. No repeated wall test.

[Part 2 session 47](work/2026-12-20-469-manual-fit.md) · 262/262 distinct local tests passed. Manual unit edits, chart compatibility and sold-out advice fixed. All 64,928 boundary and stock cases agreed with the expected rules. Locked ARM64 debug APK verified. No new device trial or deployment. Automatic sizing stays off. Five pilot evidence areas and seven project streams remain open. Codex owns the next independent physical reference or actual stocked article check. No repeated setup requested.

[Product priority](work/2026-12-20-468-fit-priority.md) · Prioritize reliable size choices and available stock. Part 2 stays at 46 sessions with five checks open. Codex owns the next independent physical check when suitable evidence is available.

[Part 2 feasibility](work/2026-12-20-467-feasibility.md) · 46 sessions counted. Five checks remain. No one-session completion estimate on current evidence. Codex owns independent scale verification next.

[Simplicity preference](work/2026-12-20-466-simplicity.md) · Part 2 stays at 46 sessions with five checks open. Codex will use the existing physical audit when an independent reference becomes available. No new trial or deployment.

[Part 2 session 46](work/2026-12-20-462-cloud-review.md) · [Evidence availability](work/2026-12-20-463-evidence.md) and [advance updates](work/2026-12-20-464-creative.md). 718/718 local checks. Optional capture now releases immediately on phone state exit. Migration 017 withholds old chart advice on returned or new unexamined sizes. Only 2/12 public 3D cases were within 10 mm of both tailor readings. No new phone or participant trial and no deployment. Automatic sizing remains off. Five pilot checks and seven project streams remain open. Codex owns the independent physical audit when a surveyed target or independently specified long reference is available. No repeated setup or owner action now.

[Part 2 session 45](work/2026-12-19-459-device-rehearsal.md) · [Setup](work/2026-12-19-460-device-setup.md) and [USB recovery](work/2026-12-19-461-reconnect.md). 143/143 local checks. Vivo 3/3 manual visits passed with synthetic stock after the loopback idle fix, 3 ended, zero stored observations, lists or ranking hashes. Trial apps, tunnels and build folders removed. No deployment. Five pilot areas still open, seven streams unfinished. Codex owns the independent physical audit when an independent long reference is available. No repeat USB or wall setup now.

[Work budget](work/2026-12-19-458-work-budget.md) · Workflow update only. Part 2 remains at 44 sessions. Codex owns the next measurement feasibility decision. No owner action.

[Estimate review after session 44](work/2026-12-19-457-estimate-review.md) · No new delivery session. The first-cycle estimate no longer applies. Five pilot areas remain open. Codex owns physical feasibility review. No owner action.

[Part 2 session 44](work/2026-12-19-456-india-replay.md) · Four public styles checked, three compared and one excluded. Eight synthetic v2 visits and 101 distinct local tests passed. No physical trial, actual store approval or deployment. Five evidence areas and seven streams still open. Codex owns independent physical evidence review and supervised fallback readiness. No brand code needed for public research.

[Part 2 session 43](work/2026-12-19-455-surface-cues.md) · 462/462 local tests. Paired surface peaks and midline relief matched both levels and girths on 3/18 comparison templates. Even retrospective switching among four methods covered only 5/18. No live trial or deployment. Keep automatic sizing off. Five evidence areas and seven streams open. Owner can identify one stocked item for Codex to verify its supplier guidance and rehearse manual fallback.

[Part 2 session 42](work/2026-12-19-454-orbit-levels.md) · 453/453 local tests. Synthetic radius correction improved the fixed fraction comparator from 1 to 11 of 36 reserved girths within 10 mm. None of the 36 passed both level and girth checks with that method. Shape extrema passed both on 7/36 sections and no complete pairs. No live trial or deployment. Codex owns independent level cue comparison next. Five pilot evidence areas and seven streams still open. No owner setup needed.

[Part 2 session 41](work/2026-12-19-453-orbit.md) · 441/441 local tests. New 24-angle synthetic section study. With limbs present 33/36 held-out template sections were within 10 mm of a taut convex loop, 3 refused. A 20 mm lower slice reduced this to 4/36. No live capture or deployment. Codex owns level selection and reference sensitivity next. Five pilot evidence areas and seven streams remain unfinished. No phone action now.

[Part 2 session 40](work/2026-12-19-452-signed-pairs.md) · 40 counted, 0 remaining in the requested pair. 7/7 local checks including 11 synthetic visits. Locked ARM64 debug APK rebuilt and checked, no deployment. Five areas lack live validation. Seven unfinished streams. Codex owns the next evidence review. No camera action now.

[Part 2 session 39](work/2026-12-19-451-span-audit.md) · 568/568 local checks. Public measurements ruled out enabling the two-span approximation and a constant correction. Camera scope declared before opening, per-view timeout and stale result rejection added. No live trial. One session remaining for the signed review.

[Part 2 session 38 review](work/2026-12-19-442-review.md) · 38 counted. Both requested sessions complete. [Vivo v10](work/2026-12-19-450-live-ratio.md) passed a supported screen comparison, worst side 0.51813%. 1/4 completed live attempts demonstrated a pass, plus one early Stop. 588/588 local checks. Automatic measurements, real fit and production still unverified. Five open evidence areas. Seven project streams unfinished. Codex owns physical reference feasibility next. No more screen checks or owner action now.

[Printer-free follow-up](work/2026-12-19-441-no-printer.md) to [PDF input](work/2026-12-19-440-pdf-input.md) · 37 sessions complete. One requested review session remains. No printer available. The new [screen PDF](../output/pdf/station-screen.pdf) passed 7/7 direct software renders. Use it for relative checks only. No new live result or deployment. The physical survey is unresolved. No printing task for the owner.

[Part 2 session 37](work/2026-12-19-435-two-session.md) · First of two requested sessions complete. 587/587 local cases. Vivo 281/281 matched timestamps, 0/3 usable live marker readings. v9 installed and tested camera-free, 12/12 synthetic comparisons. [Cards and charts](work/2026-12-19-439-wall-cards.md) ready. Next session 38 for the wall comparison and evidence review. Owner prepares cards, Codex verifies. Five verification areas still open, seven unfinished streams. No automatic sizing or deployment.

[Part 2 session 36](work/2026-12-19-434-vivo-live.md) · [Vivo launch](work/2026-12-19-433-vivo-ready.md) and one operator-started live stream check passed. 220/220 matched, full 1920 × 1440, 90°, 30.0 fps, camera closed. Lens correction unknown. Local replay 48/48 expected. No deployment or automatic sizing. Codex owns session 37 for marker detection and independent reference preparation. Five checks open, seven unfinished streams. Estimated 8–15 sessions left for a first supervised cycle.

[Part 2 session 35](work/2026-12-19-432-stream-check.md) · Grid Probe v6 installed on Vivo. Local and camera-free checks passed including nine panel states. Live stream not started while owner away. Next owner-started 8 s check, then Codex verifies delivered geometry and timing. Five checks open, seven streams unfinished. No deployment.

[Session estimate after 34](work/2026-12-19-431-part2-estimate.md) · First supervised Part 2 cycle provisionally needs 10–17 more sessions including 35. Codex to verify live delivery and independent scale first. No technical status change.

[Part 2 session 34](work/2026-12-19-430-vivo-streams.md) · Vivo camera-free checks complete. Four rotations passed. Inactive CameraX selected 640 × 480 by default, four larger exact requests accepted. First candidate 1920 × 1440 passed 12/12 on generated scenes. No live frames or production change. Session 35 next for a user-started empty-scene diagnostic. Codex owns implementation. Independent scale, body and fit evidence pending. Five open checks and seven unfinished streams.

[Part 2 session 33](work/2026-12-19-429-camera-geometry.md) · 33 local sessions counted in Part 2 including earlier device work. Grid Probe v5 addresses crop, rotation, large frames and first-view stability. Both APKs built. 48/48 replay cases matched. No authorized phone detected. Codex to run the camera-free check on USB availability, then confirm actual delivery separately in session 34. Five open checks, seven unfinished streams. No deployment.

[Part 2 session 32](work/2026-12-18-426-station-frames.md) · 32 complete. Replayed observations blocked, frame intake and resolution scenarios verified locally. Measurement tests 409/409. [Available tools](work/2026-12-18-427-tools.md) and [190 cm visible range](work/2026-12-18-428-wall-range.md) support planning only. No new live trial or deployment. Session 33 should check the delivered camera stream and geometry path with non-person fixtures. Codex owns local checks. A separate physical survey is still needed. Five open verification areas and seven unfinished streams. Automatic sizing off.

[Part 2 stays active](work/2026-12-18-425-part2-open.md) · 31 sessions complete. Session 32 next for independent scale feasibility and the missing device measurement path. No Part 3 transition. Human capture remains on hold. The verified local manual path is separate from automatic sizing.

[Session 31 decision](work/2026-12-18-424-pilot-decision.md) · Two-session review finished. 533/533 local checks including nine signed-screen visits, late response and draft privacy. Fresh locked ARM64 debug APK checked. Manual fitting verified with synthetic stock locally. Automatic sizing, real fit and deployment remain on hold. No new phone trial. Next separate stream is Part 3 preview work.

[Session 30 scheduled scoring](work/2026-12-18-422-planned-evidence.md) and [India product chart checks](work/2026-12-18-423-india-charts.md) · 4096 missing-record combinations and 1182 chart cases checked offline. Manual fallback retained. One session remains in the owner's requested window. No validated human measurement, store garment fit or deployment.

[Session 29 wall analysis](work/2026-12-18-420-wall-tabs.md) and [historical comparison](work/2026-12-18-421-old-wall.md) complete. 388/388 local tests. Outer top-edge estimates 1197.7 and 1196.5 mm versus nominal 1200 on the same tape. Automatic edge checks refused both. Absolute accuracy and depth remain open. Next audit readiness for independent comparison and fit. No live run or deployment.

[Session 28 diagnostic complete](work/2026-12-18-419-spacing.md) · 110 mm centre spacing, 558/558 model comparisons passed. Neither real estimate met 1%. No correction adopted. Session 29 checks flat control feasibility. Human capture remains on hold.

[Session 28 projection study](work/2026-12-18-416-projection.md) · 672 synthetic cases. [Wall contact](work/2026-12-18-417-wall-contact.md) and [length confirmed](work/2026-12-18-418-thickness.md). Check the physical geometry before adopting a correction.

[Session 27 comparison complete](work/2026-12-18-415-full-span.md) · Owner confirmed full 104 cm. Two assisted estimates averaged 105.76 cm (+1.69%). Physical accuracy unresolved. Session 28 next to isolate reference and depth effects.

[Session 27 plain wall](work/2026-12-18-414-plain-wall.md) · Rod tip check passed. Open comparison 105.81 cm versus reported 104 cm. Full-length reference and depth remain unverified.

[Session 27 mark clarification](work/2026-12-18-413-mark-clarification.md) · Await identification of the red tape markings.

[Session 27 raised rod](work/2026-12-18-412-raised-photo.md) · Real photo, provisional 105.71 cm versus reported 104 cm. Poster edge disrupted the automatic tip audit. Scale and automatic validation pending.

[Session 27 box analysis](work/2026-12-18-410-rod-edges.md) · 371/371 tests. Detected the lost silver tip on the generated scene. No valid metric scale. [Owner preparing a real scene](work/2026-12-18-411-box-setup.md). No human test.

[Session 27 phone compatibility](work/2026-12-18-409-phone-support.md) · Android APK requirements verified locally. Cross-device measurement and physical scale still open.

[Session 27 box placement](work/2026-12-18-408-rod-on-box.md) · AI example saved. Physical verification still open.

[Session 27 synthetic checks](work/2026-12-18-406-room-demo.md) · Rendered control matched 104 cm. Generated room read 101.89 cm. Physical check remains open. Owner can raise only the rod. [Independent judgment preference](work/2026-12-18-407-judgment.md) saved and verified.

[Session 27 attempt 1](work/2026-12-18-405-rod-floor-photo.md) · Missing floor control. No physical estimate issued. Keep the same tape and raise the rod for a second attempt in this session.

[Session 27 floor setup](work/2026-12-18-404-floor.md) · Zero above, printed 204 cm at floor as reported. Shifted reference verified synthetically. Await original scene with visible ticks and tips.

[Session 27 rod position](work/2026-12-18-403-rod-start.md) · Clarified tape direction and visible limits. Object photo pending.

[Session 27 rod suitability](work/2026-12-18-402-rod-length.md) · Nominal length disclosed to reviewer. Owner to send object-only photo. No measurement scored.

[Session 27 in progress](work/2026-12-18-401-blind-rod.md) · [Capture review](work/2026-12-18-395-standing.md), [setup](work/2026-12-18-396-standing-setup.md), [rod protocol](work/2026-12-18-397-rod.md), [availability](work/2026-12-18-398-setup-ready.md), [distance](work/2026-12-18-399-distance.md) and [person hold](work/2026-12-18-400-person.md). Local tests passed. Owner to provide only the empty rod scene. Freeze a prediction before reference disclosure. Physical accuracy and human trial readiness unresolved.

[Session 26 closed](work/2026-12-18-394-paper-close.md) · Owner accepted the exploratory paper result. Independent tape repeat waived. Session 27 next for standing-distance scale and trial readiness.

[Session 26 ruler comparison](work/2026-12-18-393-ruler-result.md) · Zero start confirmed. Width 2.4 mm low (1.62%). Independent tape comparison pending.

[Session 26 provisional comparison](work/2026-12-18-392-provisional-width.md) · Await reading interpretation. No physical pass.

[Session 26 prediction frozen](work/2026-12-18-391-frozen-width.md) · Upper horizontal span 296 mm. Await two lower horizontal readings. No new image needed.

[Session 26 exploratory width](work/2026-12-18-390-width.md) · Apparent width ratio frozen. Await upper sheet width before independent lower sheet readings. Earlier two-axis refusals retained.

[Session 26 blind images](work/2026-12-18-389-blind-images.md) · Known drawing 2/2 dimensions within 2 mm. AI proportions differed from the prompt. Real measurement pending.

[Session 26 purpose](work/2026-12-18-388-paper-purpose.md) · Physical scale check explained. No new measurement.

[Session 26 second tabletop attempt](work/2026-12-18-387-loose-pages.md) · Two rejected frames. Need an intact known reference and straight edges before scoring.

[Session 26 first tabletop attempt](work/2026-12-18-386-paper-attempt.md) · Both outlines failed the edge check. Awaiting flat loose papers.

[Session 26 surface](work/2026-12-18-385-table.md) · Dark tabletop recommended. Awaiting the two-paper image.

[Session 26 in progress](work/2026-12-18-384-flat-object.md) · Flat-object estimator and independent comparison implemented offline. Suite 356/356. Awaiting physical example, no real accuracy claim.

[Session 25 table result](work/2026-12-18-383-table-result.md) · Both 38 cm. Table comparison closed. Camera scale still unverified. Next isolate a rigid target from the scale input.

[Session 25 first reading](work/2026-12-18-382-first-reading.md) · 38 cm matches the [expected mark](work/2026-12-18-381-expected-reading.md). Second alignment pending.

[Session 25 alignment](work/2026-12-18-380-alignment.md) · Waiting for two readings at the same 28 cm mark.

[Session 25 reference photo](work/2026-12-18-379-reference-photo.md) · 5 m and II visible. Photo starts near hook. Await printed-line readings separately.

[Session 25 in progress](work/2026-12-18-378-tape-graduations.md) · [Grid closed](work/2026-12-18-375-grid-closed.md) · [Plan](work/2026-12-18-376-reference-check.md) · [Tape marking](work/2026-12-18-377-tape-class.md). Local suite 350/350 including MediaPipe. Waiting on table observations. No new camera trial or deployment.

[Session 24 Vivo pass](work/2026-12-18-374-vivo-grid-pass.md) · [Diagnostics and tests](work/2026-12-18-373-grid-diagnostics.md). Vertical board 5/5 within, max 0.24%. Physical scale and supplier fit remain open. No additional board repeat requested.

[Session 23 result](work/2026-12-18-372-vertical-result.md) · [Vertical check](work/2026-12-18-371-vertical-grid.md) · [Next step](work/2026-12-18-370-next-check.md). Local target and camera-free Vivo checks passed. Live dots 5/5, scale withheld. Next isolate per-view error before another trial.

[Session 23 saved readings](work/2026-12-18-369-saved-readings.md) · Owner confirmed run changes and unchanged readings. Dot gap screenshot code 98-23AE4F retained. Cross-run reference only. No repeat requested.

[Session 23 switching](work/2026-12-18-367-switching.md) · ChatGPT opened between readings. App switching alone does not reset the guide. Run continuity still unknown.

[Session 23 code](work/2026-12-18-366-dot-code.md) · Dot gap screenshot shows 98-23AE4F. Confirmation of uninterrupted W/H/D run pending.

[Session 23 provisional readings](work/2026-12-18-364-screen-readings.md) · Assuming W=158 mm, H=158 mm and D=174 mm, the gap exceeds the prediction by 1.24 mm (0.72%). Run code and common run pending. No camera accuracy claim.

[Session 23 single-ruler guide](work/2026-12-18-363-guide-height.md) · W/H/D relative geometry check ready. Four offline browser contexts passed. Awaiting same-run readings. Absolute calibration remains open.

[Session 23 one-ruler option](work/2026-12-18-362-single-ruler.md) · Use the transparent ruler for development checks. Physical scale and body accuracy remain open. No new session.

[Session 23 clarification](work/2026-12-18-361-independent-check.md) · A second instrument is useful for an independent check. Unknown accuracy remains unresolved. No new session.

[Session 23 correction](work/2026-12-18-360-yellow-correction.md) · Yellow 0–6 is 20 cm. This supersedes the earlier 30 cm reading for that span. Consistent with 1:30. Accuracy remains unknown.

[Session 23 endpoints confirmed](work/2026-12-18-359-yellow-edge.md) · Yellow 0–6 spans 30 cm by owner report. Printed ratio and uncertainty still unknown.

[Session 23 reading](work/2026-12-18-358-scale-span.md) · Reported 30 cm. Confirm the endpoints before interpreting the yellow scale. No approval or new session.

[Session 23 tool check](work/2026-12-18-357-ruler-marks.md) · Transparent 30 cm ruler and triangular drawing scale. Confirm the physical span of the marked edge before use. Accuracy unknown. No new session.

**[Part 2 session 23 in progress](work/2026-12-18-356-second-reference.md)** · Owner now has a second measuring tool. Check both tools and uncertainty before pairing readings. ADB list empty at preflight. No trial, approval or count change.

**[Part 2 session 22 complete](work/2026-12-18-354-grid-review.md)** · Fixed decimal boundary and paired record precision. Five simulated poses hid a 3% display stretch. 342/342 executed passed, two optional skips. No USB device or independent length. No physical trial or deployment. Seven streams open. [Session 23](SESSIONS.md) needs new physical or supplier evidence.

**[Part 2 session 21 complete](work/2026-12-18-352-pixel-girth.md)** · [Resume verification](work/2026-12-18-353-resume-pixel.md) confirmed the synthetic pixel results. 339/339 executed tests passed, two optional skips. With tight assumed camera limits, 2/3 view schedules met the ±10 mm target on a rigid box. With wider limits, 0/3 did. No live camera, fitting or deployment. Seven streams open. [Session 22](SESSIONS.md) next for delivered-camera feasibility and independent physical reference checks.

**[Part 2 session 20 complete](work/2026-12-18-351-angular-girth.md)** · Added offline multi-angle girth bounds and a perspective comparison. Tight simulated inputs gave 12/12 bounded outlines at 16 directions. Loose inputs gave 0/12. 328/328 executed tests passed, two optional skips. No physical validation, release or human trial. Seven streams open. [Session 21](SESSIONS.md) next for independent scale and pose feasibility on a rigid object. No repeated owner measurements requested.

**[Part 2 session 19 complete](work/2026-12-18-350-fit-tolerance.md)** · Offline ±10 mm girth target, interval matcher and refusal-aware scoring verified. 414/414 executed passed, 2 optional skipped. Two-span estimate within target on 4/12 synthetic contours. Physical accuracy remains unknown. No camera approval, human trial or deployment. Seven streams open. [Session 20](SESSIONS.md) next for independent scale and additional shape evidence or supplier verification. No repeat ruler check requested.

[Second tape clarification](work/2026-12-18-349-tape-purpose.md) · No purchase or repeat requested. Physical accuracy remains unverified. No new session.

[Online chart clarification](work/2026-12-18-348-online-chart.md) · Use official public charts for development where applicable. Physical verification remains separate. No extra session counted.

[Reference status](work/2026-12-18-347-reference-status.md) · Same ruler only. No repeat capture or additional session.

**[Part 2 session 18 complete](work/2026-12-18-346-size-availability.md)** · Corrected stale size availability on device and saved API reads. Flutter now rechecks even without a chart match. Verified locally with disposable PostgreSQL and synthetic products. 540/540 executed passed, 2 optional skipped. Migration 016 and app changes are local. No deployment or human trial. [Session 19](SESSIONS.md) next when reference or supplier evidence is available. Seven streams open.

**[Part 2 session 17 complete](work/2026-12-18-345-girth-study.md)** · Offline comparison started. Identical front and side spans crossed a synthetic trouser size boundary. Manual API refused 4/4 unsupported sources. Local tests 445/445 executed, 2 optional skipped. Physical reference still unverified. No real provider call, human trial or deployment. Seven streams open. [Session 18](SESSIONS.md) next for independent reference and trial readiness.

**[Part 2 session 16 complete](work/2026-12-18-344-integrated-fallback.md)** · Local signed Flutter → API → PostgreSQL checks passed across seven synthetic visits. Camera failure, manual fallback, malformed input, first-frame clearing, lock and cleanup verified. Local checks 436/436 executed, 2 optional skipped. [Session 17](SESSIONS.md) starts with independent reference feasibility. Shared ruler only, physical scale unverified. No human trial, sizing approval or deployment. Seven streams open.

**[Part 2 session 15 complete](work/2026-12-18-343-scale-hold.md)** · [Local tests](work/2026-12-18-342-display-pairing.md) 307/307 executed passed. Physical scale unresolved. [Session 16](SESSIONS.md) next for manual fallback, refusal and cleanup with synthetic inputs. No human trial or release. Seven streams remain open.

[Session 15 guided pair](work/2026-12-18-341-guide-readings.md) · D 174 mm and W 157 mm. Mean discrepancy 1.33%, outside the nominal band. Physical scale unresolved. Next check independent reference accuracy.

[Session 15 ruler guide](work/2026-12-18-340-ruler-guide.md) · Four local Chrome configurations passed. Guide opened on the laptop.

[Session 15 white-cell centres](work/2026-12-18-339-cell-centres.md) · 178 mm used white-cell centres, resolving the [endpoint question](work/2026-12-18-338-full-screen-span.md). Physical dot comparison remains open.

[Session 15 windowed readings](work/2026-12-18-337-windowed.md) · New zero-start pair kept separate. Dot versus cell centre interpretation pending.

[Session 15 dot placement](work/2026-12-18-335-dot-position.md) · Screenshot matches the intended offsets. Check for a display mode change between measurements.

[Session 15 zero confirmed](work/2026-12-18-334-dot-zero.md) · The reported gap is shorter than the board width while the target design predicts a longer gap. Physical verification pending.

[Session 15 instrument correction](work/2026-12-18-333-ruler-only.md) · One ruler used throughout for the [reported dimensions](work/2026-12-18-332-repeat-discrepancy.md).

[Session 15 dot gap](work/2026-12-18-331-dot-discrepancy.md) · One 152 mm report disagrees with the frozen estimate. Physical comparison unresolved. Retain the initial data.

[Session 15 ruler guide](work/2026-12-18-329-ruler-guide.md) supplied. No change to the frozen predictions.

[Session 15 live display](work/2026-12-18-326-display-freeze.md) · 5/5 within grid tolerance. Five span predictions frozen before reference disclosure. Ruler comparison pending.

[Second repeat](work/2026-12-18-325-width-confirmed.md) · Session 15 pre-trial width 157 mm. Separate ruler check pending.

[First offset reading](work/2026-12-18-324-width-repeat.md) · Session 15. Provisional width 157 mm. Second reading pending.

[Width illustration](work/2026-12-18-323-width-guide.md) supplied for session 15. Repeat readings pending.

[Session 15 width](work/2026-12-18-321-display-width.md) provisional. [Possible 5 mm error](work/2026-12-18-322-width-uncertainty.md) exceeds the display test band. Await repeat readings.

**Part 2 session 15 active.** [Display scale check](work/2026-12-18-319-display-scale.md) installed, local checks and synthetic Vivo checks passed. [Tools confirmed](work/2026-12-18-320-tools.md). Independent physical readings pending. No sizing or release.

**[Part 2 session 14 complete](work/2026-12-18-318-grid-close.md).** [Vivo v2 display trial](work/2026-12-18-317-grid-score.md) 5/5 within, max 0.34% of grid. [Focus update](work/2026-12-18-314-grid-focus.md) after [resets](work/2026-12-18-315-grid-reset.md) and [timeout](work/2026-12-18-316-grid-timeout.md). No sizing or release. [Session 15](SESSIONS.md) next for independent physical scale. Seven streams open, 4–7 sessions left for the supervised Part 2 pilot, conditional.

### Earlier session 14 setup

[Request 313](work/2026-12-18-313-grid-movements.md) · Movement illustrations supplied for #2 session 14. Live display result pending at that point.

[Grid Probe](work/2026-12-18-312-grid-probe.md) installed. Synthetic checks passed on Vivo. Original estimate was 4–7 sessions including 14.

[Session 13 Vivo metadata and offline correction](work/2026-12-18-311-vivo-optics.md). The phone exposes calibration values but leaves correction state unknown.

[Request 310](work/2026-12-18-310-remaining.md) reconfirmed the Part 2 estimate. Session count unchanged.

[Session 12 lens and plane experiment](work/2026-12-18-309-lens-plane.md) passed on five public grid views. Physical scale and capture checks remain.

[Request 308](work/2026-12-18-308-session-batching.md) assessed a four-session best case.

[Request 307](work/2026-12-18-307-session-estimate.md) confirmed the estimate without advancing the session count.

[Session 11 rigid target audit](work/2026-12-18-306-station-audit.md) verified locally. Automatic sizing remains disabled.

**Two of eight development gaps verified at the agreed local scope. Six remain, two critical.** The database and first fitting API have executable evidence. The integrated product is still pending. Track one gap at a time.

## Architecture checkpoint

[Request 133](work/2026-12-13-133-architecture.md) delivered a [seven-part end-to-end design](../ARCHITECTURE.md). [Request 134](work/2026-12-13-134-manual-v2.md) implemented the local manual fitting portion. Owner confirmed the offline Vivo flow in [Request 150](work/2026-12-14-150-device-access.md). [Supervised Vivo trial](work/2026-12-14-198-pilot-complete.md) passed. Browser checks remain pending.

| Area | Journey mapped | Detailed design | Remaining release evidence |
| --- | --- | --- | --- |
| Android · 9 pages | Yes | [Draft](../architecture/02-android.md) | [Client logic checked locally](work/2026-12-13-135-android.md). [Page 1 checked in Flutter](work/2026-12-14-139-home.md). [Sign-in, browsing and both end states checked locally](work/2026-12-14-140-collection.md). [Gallery and analysis UI tested](work/2026-12-14-141-gallery.md). [Start and display choice checked](work/2026-12-14-143-capture.md). [Android host and SDK checked locally](work/2026-12-14-145-android-host.md). Supervised Vivo access checks passed. Pending manual size controls, live handoff, camera lifecycle, real fit checks, preview behaviour and integration |
| Staff Windows · 10 proposed | Yes | [Draft](../architecture/03-windows.md) | Windows installation, permissions, import, publishing and checkout recovery |
| Customer site · 4 proposed | Yes | [Draft](../architecture/04-website.md) | Guest routes, profile edits, opted-in auto-save, real OTP, deletion, media and browser recovery |
| QR handoff · part of app and website | Yes | [Transition rules](../architecture/04-website.md) | 14 design examples only. Legacy route retirement, approval, expiry and concurrency still need v2 and browser verification |

## Development gaps

| ID | Priority and status | Work and owner | What will close the gap |
| --- | --- | --- | --- |
| G1 | Verified locally · first fitting | Codex · database and store boundaries | [16 tests passed](../database/TEST_RESULTS.md). Two stores isolated, retry counted once, concurrent sale had one winner, finished fittings hidden. |
| G2 | Verified locally · first fitting | Codex · API and error contracts | [48 API checks and 16 database checks passed](../backend/TEST_RESULTS.md). Versioned store, phone and personal account flows used temporary sessions. No deployed clients or live OTP. |
| G3 | Critical · in progress | Codex + owner · camera measurement and size | [Scale and replay code](../measurement/README.md) tested locally. Manual board trial stopped. A false acceptance remains with a cropped foot mask. Human measurements, clothing and brand fit unverified. Automatic sizing stays off. |
| G4 | Critical · open | Codex + owner · virtual try-on | Choose a renderer suitable for intended use. Check real garment and identity preservation, memory, first image timing and a queue of ten on target hardware. |
| G5 | High · open | Codex · ranking and combinations | Check requested versus suggested pieces, full sets, chart uncertainty, multicolour garments and fewer than ten results. |
| G6 | High · open | Codex · document import and review | Parse an unseen supplier layout and a scan. Verify the named garment, chart and approved publication. Add a women's case. |
| G7 | High · open | Codex · stock synchronisation | Concurrent last-piece sales, retry, return and reconnect produce the correct availability in all clients. |
| G8 | High · open | Codex · private handoff, access and recovery | Explicit single claim within 60 seconds, OTP afterwards, wrong scanner, reissue, session cleanup, deletion and return visit tested across devices. Restore data in an isolated test environment. |

Apply store isolation and private access rules from G1 onwards. Design the QR contract with the mobile app. It is part of G2 and G8, with no extra page or ninth work area.

## Numbered delivery workstreams

After each step, give the remaining session range for the active number and the prerequisites behind it. Announce completion when the relevant checks pass. [Reporting preference](work/2026-12-14-167-android-logout.md)

Seven delivery workstreams remain after the supervised Android pilot. The delivery list tracks the product through release, including pilot and rollout work. The separate engineering gap tally above is still two of eight verified locally and six open. Keep these delivery numbers stable. Report the active number, latest verified result, remaining count, next action and suitable model and effort in updates.

| # | Delivery workstream | Current status and remaining work |
| --- | --- | --- |
| 1 | Android store pilot | **[Supervised pilot complete](work/2026-12-14-198-pilot-complete.md).** One Vivo with temporary backend. Production deployment pending. |
| 2 | Camera measurement and size | **Active.** [SDK checks](work/2026-12-15-200-sdk-boundary.md) verified on Windows. [Depth controls](work/2026-12-15-203-depth-camera.md) exposed two simulated 2.5 cm errors. [Station Probe](work/2026-12-15-204-camera-verification.md) verified locally. [Vivo capture diagnostics](work/2026-12-15-208-vivo-frames.md) reached 30 fps. [Stop and Home](work/2026-12-15-209-vivo-restart.md) passed. [Four empty-scene checks passed](work/2026-12-15-210-vivo-rotation.md). [Height diagnostics and offline inference build](work/2026-12-15-211-height-runtime.md) verified locally. [Vivo synthetic inference passed](work/2026-12-15-213-vivo-inference.md). [Linked Windows reference check](work/2026-12-15-214-linked-pose.md) passed on fixed inputs. [Android linked debug probe](work/2026-12-15-215-android-linked.md) built and verified on the JVM. [Vivo linked check](work/2026-12-15-217-vivo-linked-run.md) passed 3/3 on fixed inputs. [Link Probe](work/2026-12-15-218-camera-link.md) built and installed. [Empty-wall Start and Stop](work/2026-12-15-221-link-stop.md) and [Home return](work/2026-12-15-224-link-home.md) passed on Vivo. [Updated probe](work/2026-12-15-225-link-reopen.md) blocked a possible detection, then recorded a separate manual Stop. The earlier generic error remains unexplained. [Windows wall checks](work/2026-12-15-229-wall-recheck.md) did not reproduce the Vivo detection. [Vivo replay](work/2026-12-15-231-vivo-walls.md) passed 3 × 48 checks. [Cropped RGBA](work/2026-12-15-245-crop-vivo.md) matched all 144 offline observations. [Empty wall](work/2026-12-15-246-even-wall.md) reached 15 s elapsed. [Shadow comparison](work/2026-12-15-247-shaded-wall.md) reached 20 s. Earlier stop unresolved. [Plane comparison](work/2026-12-15-248-plane-study.md) left 322 of 576 simulated results uncertain. [Vivo metadata](work/2026-12-16-250-vivo-depth.md) showed no advertised Camera2 depth output. [ARCore support](work/2026-12-16-253-depth-support.md) confirmed. [Fixed phone](work/2026-12-16-254-depth-fixed.md) had no fresh centre reading. [Second run and updated counters](work/2026-12-16-256-depth-counters.md) confirmed a second empty result and prepared a diagnostic for the cause. [Vivo counters](work/2026-12-16-257-vivo-timing.md) showed 402 advancing depth timestamps behind their camera frames. [Depth Probe v3](work/2026-12-16-261-local-checks.md) built and verified locally. [Still](work/2026-12-16-264-still.md) gave no usable centre. [Comparison and v4](work/2026-12-16-265-comparison.md) recorded no tracking during the second trial and added local rejection counters. [Window checks](work/2026-12-17-266-depth-windows.md) verified locally. [Vivo v6](work/2026-12-17-272-v6-vivo.md) completed despite 42 ahead timestamps. No valid centre patch pixels. [v7 distributed coverage](work/2026-12-17-273-depth-grid.md) verified on synthetic planes. [Vivo v7](work/2026-12-17-277-v7-still.md) found no signal in 14 full searches. [Vivo v8](work/2026-12-17-280-preview-trial.md) confirmed live framing and camera closure. Independent depth is unresolved. [Vivo v10](work/2026-12-17-286-v10-signal.md) showed 50 delayed processed centre hits in 50 final checks and no aligned raw successes. [Vivo 150 cm trials](work/2026-12-17-294-target-choice.md) yielded 0/40 usable readings each, fixed and assisted. Build 12 target selection verified without camera. [Fixed-camera study](work/2026-12-17-295-fixed-station.md) exposed hidden-base and shared endpoint errors. [Manual entry and signed local pilot](work/2026-12-17-297-manual-verification.md) passed separate widget and service checks. [Signed UI through PostgreSQL](work/2026-12-17-298-signed-ui.md) passed locally for two visits. [Manual cleanup](work/2026-12-17-299-manual-cleanup.md) removed stale v2 inputs in local tests. [Offline recovery and retired results](work/2026-12-17-301-expiry-worker.md) verified locally. Worker deployment and historical retention remain open. [Public stereo study](work/2026-12-17-302-scale-benchmark.md) found two accepted depth errors in the target range. [Manual chart checks](work/2026-12-17-303-chart-evidence.md) verified locally. [Offline review](work/2026-12-17-304-supplier-review.md) implemented locally. [Withdrawal on active and saved reads](work/2026-12-18-305-chart-withdrawal.md) verified locally. Real supplier approval and physical scale validation remain pending. Human trials, integrated Android inference and sizing remain open. |
| 3 | Virtual try-on | Compare renderers on approved inputs. Check garment and identity preservation, speed, cost and fallbacks. |
| 4 | Outfit ranking | Validate combinations, sets, size uncertainty and incomplete stock using verified inventory. |
| 5 | Windows staff software | Architecture drafted. Build staff workflows, supplier import, review, publication and checkout. |
| 6 | Stock synchronization | Verify sales, returns, retries and reconnects across clients using real store workflows. |
| 7 | Customer website and QR | Architecture drafted. Build and verify private handoff, guest view, account save, deletion and recovery. |
| 8 | End-to-end release | Exercise the three connected clients, tested recovery and deployment before rollout. |

## Work order and responsibilities

1. **Next · Codex.** [Flutter client and navigation](../mobile/README.md) verified with synthetic data. [Home](../mobile/lib/store_home.dart) and [staff access, browsing and result layouts](work/2026-12-14-140-collection.md) verified as widgets. [Updated gallery and video](work/2026-12-14-141-gallery.md) verified locally. [Capture and choice widgets](work/2026-12-14-143-capture.md) checked with a simulated camera. [Native host and local tools](work/2026-12-14-145-android-host.md) prepared. Owner confirmed the offline demo. [Request 150](work/2026-12-14-150-device-access.md) checked owner listing and revocation locally. [Request 153](work/2026-12-14-153-staff.md) verified local staff token checks and branch selection. [Request 155](work/2026-12-14-155-enrolment.md) verified server-side key proof and a restricted device grant locally. [Request 156](work/2026-12-14-156-renewal.md) verified device session rotation and bounded expiry on the local API. [Request 157](work/2026-12-14-157-android-session.md) added a compiled signing bridge and verified client behaviour with synthetic replies. [Request 160](work/2026-12-14-160-signed-loopback-verified.md) verified the signed client exchange locally. Supervised device checks passed. [SDK review](work/2026-12-15-200-sdk-boundary.md) completed for Windows fixtures. [Depth controls](work/2026-12-15-203-depth-camera.md) exposed two simulated 2.5 cm errors. [Station Probe](work/2026-12-15-204-camera-verification.md) verified locally. [Vivo capture diagnostics](work/2026-12-15-208-vivo-frames.md) reached 30 fps. [Stop and Home](work/2026-12-15-209-vivo-restart.md) passed. [Four empty-scene checks passed](work/2026-12-15-210-vivo-rotation.md). [Height diagnostics and offline inference build](work/2026-12-15-211-height-runtime.md) verified locally. [Vivo synthetic inference passed](work/2026-12-15-213-vivo-inference.md). [Linked Windows reference check](work/2026-12-15-214-linked-pose.md) passed on fixed inputs. [Android linked debug probe](work/2026-12-15-215-android-linked.md) built and verified on the JVM. [Vivo linked check](work/2026-12-15-217-vivo-linked-run.md) passed 3/3 on fixed inputs. [Link Probe](work/2026-12-15-218-camera-link.md) built and installed. [Empty-wall Start and Stop](work/2026-12-15-221-link-stop.md) and [Home return](work/2026-12-15-224-link-home.md) passed on Vivo. [Updated probe](work/2026-12-15-225-link-reopen.md) blocked a possible detection, then recorded a separate manual Stop. The earlier generic error remains unexplained. [Windows wall checks](work/2026-12-15-229-wall-recheck.md) did not reproduce the Vivo detection. [Vivo replay](work/2026-12-15-231-vivo-walls.md) passed 3 × 48 checks. [Cropped RGBA](work/2026-12-15-245-crop-vivo.md) matched all 144 offline observations. [Empty wall](work/2026-12-15-246-even-wall.md) reached 15 s elapsed. [Shadow comparison](work/2026-12-15-247-shaded-wall.md) reached 20 s. Earlier stop unresolved. [Plane comparison](work/2026-12-15-248-plane-study.md) left 322 of 576 simulated results uncertain. [Vivo metadata](work/2026-12-16-250-vivo-depth.md) showed no advertised Camera2 depth output. [ARCore support](work/2026-12-16-253-depth-support.md) confirmed. [Fixed phone](work/2026-12-16-254-depth-fixed.md) had no fresh centre reading. [Second run and updated counters](work/2026-12-16-256-depth-counters.md) confirmed a second empty result and prepared a diagnostic for the cause. [Vivo counters](work/2026-12-16-257-vivo-timing.md) showed 402 advancing depth timestamps behind their camera frames. [Depth Probe v3](work/2026-12-16-261-local-checks.md) built and verified locally. [Still](work/2026-12-16-264-still.md) gave no usable centre. [Comparison and v4](work/2026-12-16-265-comparison.md) recorded no tracking during the second trial and added local rejection counters. [Window checks](work/2026-12-17-266-depth-windows.md) verified locally. [Vivo v6](work/2026-12-17-272-v6-vivo.md) completed despite 42 ahead timestamps. No valid centre patch pixels. [v7 distributed coverage](work/2026-12-17-273-depth-grid.md) verified on synthetic planes. [Vivo v7](work/2026-12-17-277-v7-still.md) found no signal in 14 full searches. [Vivo v8](work/2026-12-17-280-preview-trial.md) confirmed live framing and camera closure. Independent depth is unresolved. [Vivo v10](work/2026-12-17-286-v10-signal.md) showed 50 delayed processed centre hits in 50 final checks and no aligned raw successes. [Vivo 150 cm trials](work/2026-12-17-294-target-choice.md) yielded 0/40 usable readings each, fixed and assisted. Build 12 target selection verified without camera. [Fixed-camera study](work/2026-12-17-295-fixed-station.md) exposed hidden-base and shared endpoint errors. [Manual entry and signed local pilot](work/2026-12-17-297-manual-verification.md) passed separate widget and service checks. [Signed UI through PostgreSQL](work/2026-12-17-298-signed-ui.md) passed locally for two visits. [Manual cleanup](work/2026-12-17-299-manual-cleanup.md) removed stale v2 inputs in local tests. [Offline recovery and retired results](work/2026-12-17-301-expiry-worker.md) verified locally. Worker deployment and historical retention remain open. [Public stereo study](work/2026-12-17-302-scale-benchmark.md) found two accepted depth errors in the target range. [Manual chart checks](work/2026-12-17-303-chart-evidence.md) verified locally. [Offline review](work/2026-12-17-304-supplier-review.md) implemented locally. [Withdrawal on active and saved reads](work/2026-12-18-305-chart-withdrawal.md) verified locally. Real supplier approval and physical scale validation remain pending. Branch selection needs separate rollout validation. Keep page 8 private, test QR outside builds and automatic sizing off. Review [milestone reminders](MILESTONES.md) at transitions.
2. **Now · Owner.** Offline demo confirmed. No credentials, retest or new build needed. Continue mobile visuals when ready.
3. **Early feasibility.** Once capture code is ready, the owner supplies the phone, stand, vertical tape and supervised measurements. Codex compares measured and predicted fit, then runs a renderer evaluation with authorised images. Resolve these before promising accuracy or preview speed.
4. **Integration.** Connect Android to the working backend, follow with Windows publication and inventory, then complete the personal website. Use the same shortlist and variant IDs throughout.

## Dated changes

| Date · IST | What changed | Evidence or limit |
| --- | --- | --- |
| 10–11 Dec 2026 | Catalogue examples, reference documents and earlier prototype work collected. | See [reference pack](../output/data/garment-pdf-references/SOURCES.md) and [historical PDF](../output/pdf/FashionVision-complete-chat-handoff.pdf). |
| 12 Dec 2026 | Confirmed phone and mobile-first sequence. Staff and website page maps moved from missing to drafted. | [Architecture](../ARCHITECTURE.md) lists 9 + 10 + 4 reusable pages. UI work is with the owner. |
| 12 Dec 2026 | Created the project history folder, local transcript and update instructions. Rechecked 109 development variants and separated example inventory from real stock. | [First chat](private/chat-01a25fbb-7c09-7471-b485-ed030a76c721.txt) and [variant map](../output/data/development-variant-map.csv). |
| 12 Dec 2026 | G1 and G2 moved from general architecture to a first fitting data and API draft. | Implementation, executable migrations, model measurements and product tests remain pending. |
| 12 Dec 2026 | G1 moved from draft to verified for the local first fitting. Added two SQL migrations and a disposable PostgreSQL runner. Fixed missing availability enforcement for new outfit items. | [14/14 passed](../database/TEST_RESULTS.md) on an isolated PostgreSQL 16.2 cluster with synthetic data. The test cluster was removed. Production deployment, API authentication and other gaps remain separate. |
| 12 Dec 2026 | G2 started with the first fitting contract. | [Request 082 work note](work/2026-12-12-082-gap-2.md). |
| 12 Dec 2026 | G2 verified locally. Added the FastAPI service, two migrations, OpenAPI export and separate work notes. | [Request 082 results](../backend/TEST_RESULTS.md). Actual clients, identity provider and photos remain outside this test. |
| 12 Dec 2026 | Added project design and HTML collection defaults. | [Request 083](work/2026-12-12-083-repo-defaults.md). Impeccable guidance adapted and the Scrapling core parser checked offline. |
| 12 Dec 2026 | Indexed 41 distinct GitHub repositories from project chats, notes and older research PDFs. Added an offline search and instructions for future chats. | [Request 084](work/2026-12-12-084-repo-register.md) and [register](REPOSITORIES.md). No development gap closed. G3 remains next. |
| 12 Dec 2026 | Rendered a 10-second 9:16 fashion commercial with seven 3D garment transfers, a stereo score and an offline player. | [Request 085](work/2026-12-12-085-fashion-film.md). 600 frames verified. The marketing film is separate from live try-on development. |
| 12 Dec 2026 | [Direct playback](work/2026-12-12-086-playback.md) followed by [owner-requested removal](work/2026-12-12-087-cleanup.md). | Cartoon version rejected. Film folder, ZIP, dedicated cache and temporary video deleted and verified absent. |
| 13 Dec 2026 | [Request 088](work/2026-12-13-088-agent-handoff.md) explored Codex planning and Claude Code implementation. | Options reviewed. No delegation enabled, code shared or paid run made. |
| 13 Dec 2026 | [Request 089](work/2026-12-13-089-claude-login.md) checked Claude CLI login and local archive redaction. | Signed in. Offline mock only. Actual delegation remains untested. |
| 13 Dec 2026 | [Request 090](work/2026-12-13-090-terminal-access.md) checked terminal access while VS Code showed a thread lock. | PowerShell in the project works here. No session switch required. |
| 13 Dec 2026 | [Request 091](work/2026-12-13-091-live-check.md) verified one live Claude Code CLI round trip. | Haiku 4.5 replied OK in one turn. CLI reported $0.000252. No coding task or persistent connection. |
| 13 Dec 2026 | [Request 092](work/2026-12-13-092-balance-check.md) verified the active Claude organization's credits in the refreshed Console. | Read-only check. No model call or billing change. |
| 13 Dec 2026 | [Request 093](work/2026-12-13-093-claude-budget.md) recorded selective Claude Code use and the USD 15 reserve. | Local CLI options and official docs checked. No billable prompt or account change. |
| 13 Dec 2026 | [Request 094](work/2026-12-13-094-advisor.md) checked Serena and dispatched a single Claude project review. | Scoped brief and 14 selected inputs. No implementation or desktop configuration changes. |
| 13 Dec 2026 | [Request 095](work/2026-12-13-095-pause.md) paused the review and assigned balance checks to the owner. | The earlier request finished. No second request. |
| 13 Dec 2026 | [Request 096](work/2026-12-13-096-review.md) checked the partial response against project files and added [master prompts](AI_WORKFLOW.md). | No new model call or account lookup. G3 scale trial proposed. Six gaps still open. |
| 13 Dec 2026 | [Request 098](work/2026-12-13-098-gemini-event.md) checked Gemini workshop benefits. | No guaranteed credits or upgrade in the Gandhinagar listing. No change to the project budget or development gaps. |
| 13 Dec 2026 | [Request 099](work/2026-12-13-099-serena.md) registered the Python backend with Serena and recorded checks for four product risks. | Fresh local MCP session traced three call sites. Four read-only tools, 16 exclusion and visibility checks passed. G3 first. |
| 13 Dec 2026 | [Request 100](work/2026-12-13-100-local-only.md) limited setup to local verification. | No paid call or desktop control. Claude's currently open session was not tested. |
| 13 Dec 2026 | [Request 101](work/2026-12-13-101-selective-claude.md) confirmed paid help only when necessary. | No balance lookup. Codex prepares G3 next. Owner continues mobile UI. |
| 13 Dec 2026 | [Request 102](work/2026-12-13-102-fit-and-try-on.md) reviewed WearAct, fit-aware research, measurement providers and 109 local variants. | Body profile before per-variant fit, colour ranking and photo previews. Two additional repositories registered. No model selected or benchmarked here. |
| 13 Dec 2026 | [Request 103](work/2026-12-13-103-claude-fit-review.md) confirmed review headroom. | One independent Opus review at an estimated USD 0.0371475. Check chart basis and boundary errors before automatic size advice. |
| 13 Dec 2026 | [Request 104](work/2026-12-13-104-engineering.md) saved [engineering criteria](../PLANS.md#applied-ai-engineering) for future builds. | Planning only. G3 remains next for Codex. Owner handles mobile visuals. No deployment or development gap closure. |
| 13 Dec 2026 | [Request 105](work/2026-12-13-105-camera.md) started G3 implementation with a printable reference, image scoring and a two-view replay experiment. | 26 local checks passed. Synthetic depth mismatch produced a 20% width error despite readable codes. Real phone, person, sizing and Android integration remain open. |
| 13 Dec 2026 | [Request 107](work/2026-12-13-107-board-explanation.md) explains the board trial with a [Hinglish diagram](../measurement/G3-guide.pdf). | Setup explanation only. The owner can try the board when ready. Codex can then compare photo estimates with ruler readings. No phone result or change to sizing. |
| 13 Dec 2026 | [Request 108](work/2026-12-13-108-no-print.md) checked a manual alternative using synthetic coordinates. | A flat target and three tape readings can check scale without printing. A clear phone photo and independent comparison are pending. No change to automatic detection or sizing. |
| 13 Dec 2026 | [Request 109](work/2026-12-13-109-no-print-image.md) added the [no-print setup image](../measurement/G3-no-print-setup.png). | The owner sends one front view for point visibility, followed by two repeats if usable. Codex still needs real images to estimate the spans. |
| 13 Dec 2026 | [Request 110](work/2026-12-13-110-standing-line.md) checked the proposed 110 cm position and wall offset. | A 10–15 cm depth mismatch overestimated a synthetic flat width and triggered pose retries. Keep the first board test unchanged. The owner sends one photo, Codex checks visibility. Final station distance pending actual framing. |
| 13 Dec 2026 | [Request 111](work/2026-12-13-111-wall-setup.md) saved a [200 cm wall setup diagram](../measurement/G3-wall-200cm.png). | Owner sends one original front photo of the card first. Codex checks points before comparison. Human depth correction remains unresolved. |
| 13 Dec 2026 | [Request 112](work/2026-12-13-112-yellow-strips.md) saved the [100 cm yellow-strip guide](../measurement/G3-wall-100cm-yellow.png). | Owner sends one original frame. Codex checks seven points. Real framing, contrast and body accuracy are unverified. |
| 13 Dec 2026 | [Request 113](work/2026-12-13-113-top-zero.md) adjusted the manual trial to the top-zero tape and short stand. | Top edges at 80, 140 and 200 cm on the tape. Owner checks framing at 100 cm and actual lens height. Codex awaits the card image. |
| 13 Dec 2026 | [Request 114](work/2026-12-13-114-card-centre.md) recorded the card centre at 94 cm from the top. | Strip positions unchanged. Owner checks all seven points are visible. Codex awaits a photo. |
| 13 Dec 2026 | [Request 115](work/2026-12-13-115-lens-height.md) compared card positions at the estimated 62 cm lens height. | For a centred trial the owner can align the card with the measured rear lens. Codex awaits a photo. No move or physical accuracy confirmed. |
| 13 Dec 2026 | [Request 116](work/2026-12-13-116-final-wall-image.md) added the [current top-zero setup image](../measurement/G3-final-wall-top-zero.png). | Owner measures the mounted lens and sends one front photo. Codex checks the three strip edges and four corners. Physical trial pending. |
| 13 Dec 2026 | [Request 117](work/2026-12-13-117-first-wall-photos.md) checked two phone images. One wide view yielded a manual estimate using the printed cm column. The closer view failed geometry. | Owner supplies independent width and height. Codex compares the saved prediction. No repeated or automated measurement validated. |
| 13 Dec 2026 | [Request 118](work/2026-12-13-118-floor-zero.md) clarified the floor origin. | Printed 54, 114, 174 cm match the intended 150, 90, 30 cm above the floor. The photographed middle strip is near 94 cm. |
| 13 Dec 2026 | [Request 119](work/2026-12-13-119-wall-repeat.md) checked the repeat plan against the prior camera geometry. | Owner checks the three edges, adjusts the middle strip and sends one new wide photo. Codex checks geometry before two repeats. No repositioning confirmed. |
| 13 Dec 2026 | [Request 120](work/2026-12-13-120-board-comparison.md) compared the saved wide estimate with the reported whole-centimetre dimensions. | Owner reports no movement yet. Align the middle strip at printed 114 cm, then send one wide frame. Codex will check geometry. Exact reference precision unknown. |
| 13 Dec 2026 | [Request 121](work/2026-12-13-121-strip-check.md) verified the moved middle strip. Spacing passed, lateral alignment narrowly failed. | One repeat attempt, zero accepted. Owner keeps strips and card, checks the grid and sends one straight wide frame. Codex rechecks before two repeats. |
| 13 Dec 2026 | [Request 122](work/2026-12-13-122-vertical-alignment.md) clarified vertical alignment in the image. | Cause unconfirmed. Owner checks the tape against a vertical grid line and sends one wide retake. |
| 13 Dec 2026 | [Request 123](work/2026-12-13-123-human-measurement-readiness.md) closed the manual retakes at the owner's request. A synthetic 170 cm figure 10 cm forward passed at 175 cm. | Codex to test depth controls before real human height trials. No owner media needed now. Circumference and body accuracy remain unverified. |
| 13 Dec 2026 | [Request 124](work/2026-12-13-124-depth.md) added experimental floor and heel checks plus an optional measured standing line. | The 10 cm synthetic case now retries or returns 170.0 cm with correct distances. A 5 cm offset can still pass with hidden feet. |
| 13 Dec 2026 | [Request 125](work/2026-12-13-125-budget.md) removed the Claude task dollar cap. | The separate reserve and owner-only balance check remain in place. |
| 13 Dec 2026 | [Request 126](work/2026-12-13-126-source-handoff.md) supplied source and research to Claude for an independent implementation choice. Codex integrated and tested the changes. | 44 local tests passed. Investigate independent foot contact and data handling next. No new owner media needed. |
| 13 Dec 2026 | [Request 127](work/2026-12-13-127-tools-and-feet.md) evaluated [project tools](TOOL_CHOICES.md), added six repository records and tested visible forefoot contradictions. 50 local tests passed. | G3 open. Correlated errors still pass. Codex to evaluate a separate floor or depth cue and SDK data handling. No owner retakes. |
| 13 Dec 2026 | [Request 128](work/2026-12-13-128-floor-and-handoff.md) shared the public repository map with Claude, scheduled tool reminders and tested an opt-in floor comparison. 58 local tests passed. | A visible shoe extension can stop an incorrect capture. Matching floor colour can hide it and shadows can trigger false retries. G3 remains experimental. |
| 13 Dec 2026 | [Request 129](work/2026-12-13-129-shadows-and-storage.md) verified the saved text and folder inventory, added a possible-shadow retry and tested patterned floor occlusion. 63 local tests passed. | The flat, colour-matched shoe still evades the check. Codex to compare cue reliability across surfaces and alignment errors. No owner retakes. |
| 13 Dec 2026 | [Request 130](work/2026-12-13-130-floor-study.md) tested an optional patterned-floor check against the earlier empty-frame check. 72 tests passed. | On 936 synthetic cases, wrong-position completions fell from 86 to zero while correct-position retries rose from 136 to 140. No phone validation. Keep experimental mode off by default. |
| 13 Dec 2026 | [Request 131](work/2026-12-13-131-station.md) checked scope across all three clients and added a two-frame station check to optional G3 replay. 77 local tests passed. | Codex to compare the preselected window with actual front and side capture regions under changing conditions. Device validation and automatic sizing pending. Owner continues mobile UI. |
| 13 Dec 2026 | [Request 132](work/2026-12-13-132-architecture-scope.md) explained the system plan, first API and camera experiment. | Proposed next design work for Codex is to map the nine app pages to the common backend, staff inventory and QR recovery before Android integration. No new implementation or testing in this clarification. |
| 13 Dec 2026 | [Request 133](work/2026-12-13-133-architecture.md) divided the system design into seven linked parts. Verified 23 page IDs, 14 v1 operation signatures, 29 local service checks and 10 proposed handoff scenarios. | Reviewed draft only. The new rules need a versioned contract and implementation. No change in closed development gaps. Owner continues mobile UI. |
| 13 Dec 2026 | [Request 134](work/2026-12-13-134-manual-v2.md) implemented eight Android manual fitting operations and migration 005. The 23 API and 15 database tests passed locally. | No new development gap closed. Next is the Android client. Ask for the UI at screen integration. No real QR v2, OTP, phone trial or media. |
| 13 Dec 2026 | [Request 135](work/2026-12-13-135-android.md) added typed Dart, nine route states and Flutter lifecycle handling. 22 Flutter tests and one real loopback HTTP exercise passed with synthetic stock. | Flutter doctor found no Android SDK. No APK or vivo trial. Next prepare native setup and first screens. No new gap closed. |
| 14 Dec 2026 | [Request 137](work/2026-12-14-137-store-login.md) clarified that Page 9 is staff login accessed from Home. | No scope change. Owner supplies the two designs when ready. Codex continues native setup next. |
| 14 Dec 2026 | [Request 138](work/2026-12-14-138-separate-clients.md) confirmed Android Page 9 and Windows S01 are distinct screens in separate products connected to the same store. | Existing design retained. Owner continues mobile Home. Native setup remains next for Codex. |
| 14 Dec 2026 | [Request 139](work/2026-12-14-139-home.md) saved the owner’s Home without the top status icons. Flutter Home and access controls verified in 29 tests plus one loopback exercise. | Native Android run, Page 9 visuals and actual device authorization remain pending. No new gap closed. |
| 14 Dec 2026 | [Request 140](work/2026-12-14-140-collection.md) polished 15 references and added two result renders. Verified 38 Flutter tests, a local loopback and two offline QR decodes. | Native installation, secure staff access, pages 4–6, protected QR and real previews remain open. No new gap closed. |
| 14 Dec 2026 | [Request 141](work/2026-12-14-141-gallery.md) revised the full-screen gallery and private instructions. Saved the ten-second clip and added playback during ranking. 44 Flutter tests and the loopback passed. | Device trials, real protected media and AI latency measurements remain open. No new gap closed. |
| 14 Dec 2026 | [Request 142](work/2026-12-14-142-interrupted.md) interrupted. | Resumed in request 143. |
| 14 Dec 2026 | [Request 143](work/2026-12-14-143-capture.md) added capture and display choice widgets, an edited timing demo and an approved guest design. Flutter 52, loopback 1, handoff design 14 passed. | Native capture, guest service, profiles, private renders and device tests pending. No new gap closed. |
| 14 Dec 2026 | [Request 144](work/2026-12-14-144-status.md) reviewed architecture, code and production status. Confirmed 23 page IDs, 22 operations and 14 passing design examples. | Two of eight gaps verified locally. No change to scope or build order. |
| 14 Dec 2026 | [Request 145](work/2026-12-14-145-android-host.md) built and verified separate locked store and offline demo ARM64 debug APKs. Flutter 59/59, local loopback 1/1 passed. | No new gap closed. Staff enrolment, revocation, vivo trial and camera remain pending. |
| 14 Dec 2026 | [Request 147](work/2026-12-14-147-install.md) verified the demo file hash and documented USB installation. | Owner to try on vivo. Device result pending. |
| 14 Dec 2026 | [Request 148](work/2026-12-14-148-demo-selection.md) identified the second APK as the offline demo. | Owner to test on vivo. |
| 14 Dec 2026 | [Request 149](work/2026-12-14-149-vivo.md) recorded owner confirmation that the Vivo demo works. | Codex next connects staff and device access. Detailed display checks pending. |
| 14 Dec 2026 | [Request 150](work/2026-12-14-150-device-access.md) recorded Vivo demo feedback and the research workflow. Added owner list and revoke APIs. 27 API and 16 database tests passed. | No new gap closed. Codex next connects verified staff identity and device enrolment. |
| 14 Dec 2026 | [Request 151](work/2026-12-14-151-authorship.md) clarified who wrote the previous API. | Historical attribution only. |
| 14 Dec 2026 | [Request 152](work/2026-12-14-152-claude-code.md) assigned all coding to Claude Code at High effort. | Codex researches, reviews and verifies. |
| 14 Dec 2026 | [Request 153](work/2026-12-14-153-staff.md) added staff membership lookup and branch session issuance. Claude Opus and Fable authored code and tests. 33 API, 16 DB and one manual fitting loopback passed locally. | No new gap closed. Live provider, installation proof, device credential and Android integration pending. |
| 14 Dec 2026 | [Request 155](work/2026-12-14-155-enrolment.md) added initial owner-authorised device setup with signed proof. 40 API and 16 database checks passed. | No new gap closed. Codex next verifies renewal and expiry. Android Keystore, live identity and phone tests remain pending. |
| 14 Dec 2026 | [Request 156](work/2026-12-14-156-renewal.md) added signed device renewal with bounded recovery. 48 API, 16 database and one synthetic fitting loopback passed locally. | No new gap closed. Codex next coordinates Android Keystore and client session integration. Live provider and handset trial pending. |
| 14 Dec 2026 | [Request 157](work/2026-12-14-157-android-session.md) built Android Keystore support and injected Flutter session handling. Analyzer clean, 74 Flutter tests and one fitting loopback passed. Debug APK verified. | No new gap closed. Codex next checks signed client-server exchange. Live provider and physical trial pending. |
| 14 Dec 2026 | [Request 158](work/2026-12-14-158-signed-loopback.md) started a signed Flutter-to-local-API test with a synthetic owner. | Codex to check signature rejection, rotation, recovery, fitting continuity and revocation. |
| 14 Dec 2026 | [Request 160](work/2026-12-14-160-signed-loopback-verified.md) completed two signed Flutter-to-API runs. Invalid proof, renewal recovery, same fitting deadlines and revocation verified. | Codex next validates provider integration and branch selection. Physical Vivo trial pending. |
| 14 Dec 2026 | [Request 162](work/2026-12-14-162-project-status.md) reconciled completed local work and pending releases. | Two development gaps verified locally and six open. Next verify live staff provider and branch selection. |
| 14 Dec 2026 | [Request 163](work/2026-12-14-163-staff-sign-in.md) added the opt-in Android staff sign-in and owner branch adapter. Analyzer, 85 Flutter tests, manual fitting loopback, 48 API and 16 PostgreSQL baseline tests passed. | Next wire the pilot branch chooser and trusted logout path. Live staff issuer and Vivo trial pending. |
| 14 Dec 2026 | [Request 164](work/2026-12-14-164-branch-chooser.md) established the numbered delivery tracker and verified the opt-in Android owner branch chooser. Analyzer, 91 Flutter tests and manual fitting loopback passed. | Workstream 1 active. Next wire the configured pilot provider and trusted logout. Live issuer and Vivo checks remain. |
| 14 Dec 2026 | [Request 166](work/2026-12-14-166-workstream-count.md) clarified how the delivery count works. | Eight workstreams open. Android pilot remains active across multiple steps. |
| 14 Dec 2026 | [Request 167](work/2026-12-14-167-android-logout.md) verified the logout fix. All three new tests failed before the fix. All 94 Flutter tests, analyzer and both local loopbacks passed after it. | Workstream 1 active. Codex next coordinates pilot logout and abandoned setup cleanup. Live provider, Vivo and deployment pending. |
| 14 Dec 2026 | [Request 168](work/2026-12-14-168-android-pilot.md) passed 109 Flutter, 49 API, 16 database checks, both local loopbacks and the ARM64 debug bundle build. The new Mumbai Supabase project returned a compatible ES256 public key. | All eight workstreams open. Codex next configures the HTTPS pilot backend and linked test owner for a supervised Vivo trial. |
| 14 Dec 2026 | [Request 172](work/2026-12-14-172-usb-pilot.md) verified local HTTPS on loopback, rejection of unauthenticated membership lookup, analyzer, 109 Flutter tests, signed and manual fitting loopbacks and the USB entry ARM64 debug bundle. | #1 active, eight open. Await USB authorization and confirmed test owner approval. Codex next runs the supervised trial. No backend deployment. |
| 14 Dec 2026 | [Request 173](work/2026-12-14-173-developer-options.md) Owner located Developer options. ADB returned no devices. | #1 active. Owner enables USB debugging and authorizes the laptop. Codex rechecks the connection. |
| 14 Dec 2026 | [Request 174](work/2026-12-14-174-usb-detection.md) ADB briefly detected one unauthorized device. Staff project still had zero confirmed accounts. | #1 active. Recheck device authorization after approval. |
| 14 Dec 2026 | [Request 175](work/2026-12-14-175-usb-recheck.md) File transfer and Allow confirmed by owner. ADB returned no devices during the follow-up checks. | #1 active, eight open. Try another port or cable. Codex verifies stable connection next. |
| 14 Dec 2026 | [Request 176](work/2026-12-14-176-vivo-authorized.md) Vivo USB authorized and temporary reverse mapping verified and removed. No app changes. Staff project still empty. | #1 active, eight open. Await approved confirmed test login before supervised phone trial. |
| 14 Dec 2026 | [177](work/2026-12-14-177-dashboard.md) and [178](work/2026-12-14-178-account-check.md) confirmed one staff test account after dashboard setup. [179](work/2026-12-14-179-vivo-trial.md) Owner confirmed local pilot identity. Temporary APK installed and launched on Vivo alongside the walkthrough. | #1 active, eight open. Verify login, branch access, logout and recovery. No production deployment. |
| 14 Dec 2026 | [180](work/2026-12-14-180-live-login.md) Live staff sign-in succeeded. [181](work/2026-12-14-181-connection.md) and [182](work/2026-12-14-182-retry.md) recorded USB loss and uninformative retry. [183](work/2026-12-14-183-reopen.md) reopened the app. [184](work/2026-12-14-184-shirt.md) Shirt recovered. [185](work/2026-12-14-185-logout.md) Cancel and confirmed owner sign-out passed on Vivo. | #1 active. Verify restart, pause, retry feedback and remaining expiry and revocation checks. |
| 14 Dec 2026 | [186](work/2026-12-14-186-vivo-lock.md) Owner confirmed locked collections after cold restart and after leaving a signed-in menu. | #1 active, eight open. On-device expiry, remote revocation and abandoned enrolment remain. |
| 14 Dec 2026 | [Retry update](work/2026-12-14-182-retry.md) After the Vivo trial, analyzer, 111 Flutter tests and both local loopbacks passed, including remote denial and signed renewal. [Cleanup](work/2026-12-14-186-vivo-lock.md) verified. | #1 active of eight open. Rebuild for the next supervised device checks, including new retry feedback. No production deployment. |
| 14 Dec 2026 | [187](work/2026-12-14-187-session-estimate.md) Two pilot sessions completed. | #1 active, eight open. Estimate one more supervised session if checks pass. |
| 14 Dec 2026 | [188](work/2026-12-14-188-pilot-sessions.md) Owner allows extra pilot sessions when needed. Phone can be disconnected. | #1 active. Target one more supervised trial for four checks, with further sessions as needed. |
| 14 Dec 2026 | [189](work/2026-12-14-189-supervised-checks.md) Session 3 started. Preparing controlled expiry, abandonment, revoke and retry scenarios. | #1 active, eight open. Codex verifies the laptop controls before the supervised phone trial. |
| 14 Dec 2026 | [189 local results](work/2026-12-14-189-supervised-checks.md#local-results) 84 checks passed, updated signed debug APK built. ADB showed zero devices. | #1 active. Await Vivo USB connection, then update the temporary pilot and run four physical checks. No deployment. |
| 14 Dec 2026 | [190](work/2026-12-14-190-trial-install.md) Vivo connected and updated. [191](work/2026-12-14-191-late-home.md) First Home action happened after login. [192](work/2026-12-14-192-resume.md) Resumed with a fresh host and matching signed APK. | #1 active. Verify each phone outcome against the trial events. |
| 14 Dec 2026 | [193](work/2026-12-14-193-abandon.md) Interrupted setup revoked. [194](work/2026-12-14-194-expiry.md) Expired response kept phone locked. [195](work/2026-12-14-195-retry-again.md) and [196](work/2026-12-14-196-restart-trial.md) restored pilot after host interruption. | #1 active. Retry and remote denial pending. |
| 14 Dec 2026 | [197](work/2026-12-14-197-retry.md) Retry count verified. [198](work/2026-12-14-198-pilot-complete.md) Recovery, remote denial and cleanup verified. | #1 pilot complete. Seven remain. Codex next reviews #2 camera and sizing evidence. |
| 15 Dec 2026 | [199](work/2026-12-15-199-station-window.md) Station window enforced across both views in optional replay. 87 local tests passed. | #2 active. Seven remain. Codex next reviews SDK data handling. |
| 15 Dec 2026 | [200](work/2026-12-15-200-sdk-boundary.md) Default tests avoided MediaPipe import. Explicit integration passed 91 tests with Clearcut failures. | #2 active, seven remain. Codex next reviews synthetic depth errors. No deployment. |
| 15 Dec 2026 | [201](work/2026-12-15-201-part2-estimate.md) Part 2 pilot estimate of 6–9 more sessions after two completed. | #2 active, seven remain. Next check depth errors. |
| 15 Dec 2026 | [202](work/2026-12-15-202-part2-batching.md) Proposed two longer sessions subject to trial results and credits. | #2 active, seven remain. Next check depth errors. |
| 15 Dec 2026 | [203](work/2026-12-15-203-depth-camera.md) Tested 17 synthetic cases. Two biased results. Added a height scorer and separate empty-scene app. | #2 active, seven remain. Codex to verify the final build. |
| 15 Dec 2026 | [204](work/2026-12-15-204-camera-verification.md) Verified the debug APK locally, 13 JVM tests and 116 opt-in measurement tests. No device connected or deployment. | #2 active, seven remain. Owner to connect Vivo when available. Codex to check live preview and investigate hidden foot contact. |
| 15 Dec 2026 | [205](work/2026-12-15-205-usb-mode.md) Guided Vivo USB setup. | #2 active, seven remain. Check the device connection. |
| 15 Dec 2026 | [206](work/2026-12-15-206-vivo-camera.md) Installed Station Probe on Vivo. Denial check passed. | #2 active, seven remain. Verify live frames and teardown. |
| 15 Dec 2026 | [207](work/2026-12-15-207-vivo-denial.md) Owner confirmed closed preview on permission denial. | #2 active, seven remain. Check frame flow. |
| 15 Dec 2026 | [208](work/2026-12-15-208-vivo-frames.md) Live probe displayed 2,688 frames at 30.0 fps. | #2 active, seven remain. Check restart and foreground return. |
| 15 Dec 2026 | [209](work/2026-12-15-209-vivo-restart.md) Owner verified Stop, fresh counters and no automatic camera restart after Home. Android confirmed disconnect. | #2 active, seven remain. Check low light and rotation. |
| 15 Dec 2026 | [210](work/2026-12-15-210-vivo-rotation.md) Four live empty-scene checks passed on Vivo, including low light and rotation. No human trial or deployment. | #2 active, seven remain. Codex to evaluate independent foot-plane evidence and Android runtime privacy. Phone may disconnect. |
| 15 Dec 2026 | [211](work/2026-12-15-211-height-runtime.md) Default replay hides unverified heights. Windows 128/128 opt-in and Android 26/26 JVM checks passed. Offline probe APK verified locally with zero permissions. | #2 active, seven remain. Owner to connect Vivo when available. Codex to run the synthetic inference check. |
| 15 Dec 2026 | [212](work/2026-12-15-212-vivo-resume.md) Initial start interrupted before device evidence. | #2 active, seven remain. Resumed under 213. |
| 15 Dec 2026 | [213](work/2026-12-15-213-vivo-inference.md) Both LiteRT networks passed three synthetic Vivo verification runs. Zero requested permissions. No human trial or deployment. | #2 active, seven remain. Codex to verify the linked pose pipeline on public and synthetic fixtures. |
| 15 Dec 2026 | [214](work/2026-12-15-214-linked-pose.md) Linked Windows pose path passed 5/5 checks twice. Four orientations of one public image gave max XY difference 0.0233 px. Blank rejected. | #2 active, seven remain. Claude Code to port the linked path to the isolated Android probe and Codex to verify against the reference. No device trial or deployment this step. Manual height still required. |
| 15 Dec 2026 | [215](work/2026-12-15-215-android-linked.md) Android linked probe built. 49 JVM tests and 143 opt-in measurement tests passed. Java with Windows LiteRT matched the reference twice. | #2 active, seven remain. Codex to verify on Vivo once connected. No deployment. |
| 15 Dec 2026 | [216](work/2026-12-15-216-vivo-linked.md) APK preflight verified. USB initially offline. | #2 active, seven remain. Notify owner before any human testing. |
| 15 Dec 2026 | [217](work/2026-12-15-217-vivo-linked-run.md) Vivo reconnected. Restored project debug signer. Linked probe passed 3/3 on pinned public and blank inputs. | #2 active, seven remain. Next verify camera conversion and lifecycle on synthetic inputs and an empty scene. No deployment. |
| 15 Dec 2026 | [218](work/2026-12-15-218-camera-link.md) Audited sources. Link Probe built with 29 new tests and 62 regression tests passing. | #2 active, seven remain. No production deployment. |
| 15 Dec 2026 | [219](work/2026-12-15-219-link-install.md) Vivo installed the verified Link Probe APK and launched it. | #2 active, seven remain. Empty wall only. |
| 15 Dec 2026 | [220](work/2026-12-15-220-link-resume.md) Resumed on the same installed APK. Camera permission initially off. | #2 active, seven remain. Verify empty-scene run and teardown with the owner. |
| 15 Dec 2026 | [221](work/2026-12-15-221-link-stop.md) Owner confirmed advancing empty-wall checks and Stop clearing preview. Android camera operation ended. | #2 active, seven remain. Verify sustained run and Home return. |
| 15 Dec 2026 | [222](work/2026-12-15-222-link-pending.md) Matched the installed probe digest and checked camera state. | #2 active, seven remain. Resume the empty-wall trial. |
| 15 Dec 2026 | [223](work/2026-12-15-223-link-launch.md) Reopened the verified camera probe after the owner could not launch it. | #2 active, seven remain. Check Home return. |
| 15 Dec 2026 | [224](work/2026-12-15-224-link-home.md) Home return passed on original probe after 10.730 s of camera access. Separate analyzer stop unexplained. Updated debug probe installed. 99 JVM and 143 measurement checks passed. | #2 active, seven remain. Check updated probe against empty wall, then assess independent depth and foot visibility. |
| 15 Dec 2026 | [225](work/2026-12-15-225-link-reopen.md) Updated probe cold-started and focused on Vivo. Camera stayed off at launch. | #2 active, seven remain. Verify fresh empty-wall run. |
| 15 Dec 2026 | [226](work/2026-12-15-226-wall-guard.md) Owner confirmed empty wall during FV-G3-04. Guard stopped before live landmarks. Separate 10.005 s manual stop recorded. | #2 active, seven remain. Characterise false positives with synthetic negatives and fixed public positive. Phone may disconnect. |
| 15 Dec 2026 | [227](work/2026-12-15-227-wall-review.md) Supplied wall photo is a valid empty-scene example. The triggering frame is unavailable. | #2 active, seven remain. Compare synthetic controls with and without shadows and texture. |
| 15 Dec 2026 | [228](work/2026-12-15-228-wall-study.md) No threshold crossings on 96 synthetic walls or 512 additional patterned scenes on Windows. | #2 active, seven remain. Verify repeated results. |
| 15 Dec 2026 | [229](work/2026-12-15-229-wall-recheck.md) Repeated sweep matched. 190 measurement tests passed. Vivo event unresolved. | #2 active, seven remain. Prepare camera-free Android replay with paired synthetic inputs. |
| 18 Dec 2026 | [312](work/2026-12-18-312-grid-probe.md) Session 14. Standalone grid diagnostic on Vivo. 302/302 local checks executed, two skipped. Synthetic phone checks passed. | #2 active, seven open. Owner can run the display-only trial. No human test or deployment. |
| 18 Dec 2026 | [311](work/2026-12-18-311-vivo-optics.md) Session 13. Camera-free Vivo inventory repeated. Offline correction baseline 4/5, revised 5/5. Local tests 318/318 executed, two skipped. | #2 active, seven open. Check delivered stream geometry and physical reference. No human trial or deployment. |
| 18 Dec 2026 | [309](work/2026-12-18-309-lens-plane.md) Session 12. Five public grid views, 18 simulated station cases, Android metadata test built. 304/304 executed passed, two skipped. | #2 active, seven open. Codex to verify device and stream geometry. No human trial or deployment. |
| 18 Dec 2026 | [306](work/2026-12-18-306-station-audit.md) Session 11. Independent endpoint audit caught 12/12 simulated 50 mm shifts. 268/268 executed, two optional checks skipped. | #2 active, seven open. Codex to check available independent physical reference evidence in session 12. No human trial or deployment. |
| 18 Dec 2026 | [305](work/2026-12-18-305-chart-withdrawal.md) Session 10. Withdrew unsupported sizes on active and saved reads. Five signed visits. 475/475 executed passed, two skipped. | #2 active, seven open. Codex to prepare independent scale and endpoint checks. No human trial or deployment. |
| 17 Dec 2026 | [304](work/2026-12-17-304-supplier-review.md) Session 9. Offline supplier review and market checks verified on new rankings. Withdrawal changed the fourth signed visit. 468/468 executed, two skipped. | #2 active, seven open. Codex to address withdrawal for active and retained results. No live supplier chart, human trial or deployment. |
| 17 Dec 2026 | [303](work/2026-12-17-303-chart-evidence.md) Session 8. Checked chart sources, conversion and competing labels. 30 public chart examples and 1,200 numerical comparisons passed. 463/463 executed, two skipped. | #2 active, seven open. Codex to check supplier publication and market identity. No live measurements or deployment. |
| 17 Dec 2026 | [302](work/2026-12-17-302-scale-benchmark.md) Session 7. Two public scenes, 60/95 depth points within ±20 mm at 1.5–2 m. Two accepted errors. A 3% baseline bias fooled the agreement test. | #2 active, seven open. Codex to verify manual brand chart boundaries and avoid automatic sizing. Physical scale and endpoints unresolved. |
| 17 Dec 2026 | [301](work/2026-12-17-301-expiry-worker.md) Session 6. Retired v2 recommendations and measurement hashes. Restricted expiry worker recovered without phone traffic. 444/444 executed passed, two skipped. | #2 active, seven open. Codex to assess independent scale with a non-human target. Worker deployment and human trials pending. |
| 17 Dec 2026 | [300](work/2026-12-17-300-session-estimate.md) Reviewed five sessions. | #2 active. Codex to check retention and scale feasibility within the next two planned sessions. Full duration uncertain. |
| 17 Dec 2026 | [299](work/2026-12-17-299-manual-cleanup.md) Stored v2 manual inputs after both visits fell from four to zero. Offline expiry batch tested locally. 441/441 executed passed, 2 optional skipped. | #2 active, seven open. Codex to review derived data, retry hashes and offline scheduling. No real inputs or deployment. |
| 17 Dec 2026 | [298](work/2026-12-17-298-signed-ui.md) Two local signed UI visits verified against PostgreSQL. 5/5 stale reads denied. Four synthetic observations still stored after Finish. | #2 active. Review unsaved data retention. No live trial or deployment. |
| 17 Dec 2026 | [297](work/2026-12-17-297-manual-verification.md) Manual fallback and signed local pilot verified. 371/373 planned checks passed, two optional SDK skips. | #2 active. Next join the pilot UI and local API with synthetic inputs. Device trial and automatic sizing pending. |
| 17 Dec 2026 | [296](work/2026-12-17-296-manual-entry.md) Added optional manual inputs before camera or browse. Unsupported result claims blocked. | #2 active. Focused checks passed 29/29. |
| 17 Dec 2026 | [295](work/2026-12-17-295-fixed-station.md) Fixed-camera simulation 180/180 clean within ±2 cm, 19/24 cropped cases wrong. Paired cameras admitted 75/180 biased attempts. Local checks 245/247 passed, two skipped. | #2 active. Next verify manual fallback through the pilot. Automatic sizing off. |
| 17 Dec 2026 | [294](work/2026-12-17-294-target-choice.md) Assisted 150 cm 0/40 usable. v12 requires selection. Vivo camera-off controls 3/3 passed. | #2 active. Next review fixed scale fallback, no automatic sizing. |
| 17 Dec 2026 | [293](work/2026-12-17-293-assisted-untargeted.md) Confirmed straight horizontal tape. Assisted run 49/50 final signals but no target record. | #2 distance error unavailable. |
| 17 Dec 2026 | [292](work/2026-12-17-292-reference-caution.md) Owner flagged a bent tape. | #2 preserve signal counts, qualify physical reference. |
| 17 Dec 2026 | [291](work/2026-12-17-291-fixed-150.md) Fixed Vivo 150 cm completed 40/40 planned checks, 0/40 usable. | #2 active. Distance error unknown. Compare movement separately. |
| 17 Dec 2026 | [290](work/2026-12-17-290-target-geometry.md) Clarified that 150 cm is the axial target distance, with about 110 cm lens height suggested. | #2 physical reference still unconfirmed. |
| 17 Dec 2026 | [289](work/2026-12-17-289-v11-ready.md) Owner confirmed 3/3 target choices and tape setup. | #2 fixed 150 cm run pending. |
| 17 Dec 2026 | [288](work/2026-12-17-288-v11-install.md) Vivo v11 verified, launched with camera closed. Local checks 21/21. | #2 active. Physical check next. |
| 17 Dec 2026 | [287](work/2026-12-17-287-target-check.md) Built and signed v11. Local checks passed 386/388 planned (99.5%), two skipped. | #2 active. Physical accuracy unmeasured. Next verify fixed 150 cm target and camera lifecycle. |
| 17 Dec 2026 | [286](work/2026-12-17-286-v10-signal.md) Vivo v10 showed delayed processed centre signal on all 50 final checks. Zero aligned raw successes. | #2 active. Next validate against known distances. Automatic sizing disabled. |
| 17 Dec 2026 | [285](work/2026-12-17-285-v9-trial.md) Vivo v9 excluded 403 of 410 tracked raw timestamps and 67 of 69 processed attempts as ahead. | #2 active. Investigate time bases without scoring rejected data. |
| 17 Dec 2026 | [284](work/2026-12-17-284-v9-installed.md) Vivo updated to depth comparison v9. | #2 active. Confirmed idle launch and camera closed. |
| 17 Dec 2026 | [283](work/2026-12-17-283-depth-control.md) Verified local v9 dual depth diagnostic and aggregate checker. | #2 active. USB unavailable. Controlled Vivo comparison pending. No deployment. |
| 17 Dec 2026 | [282](work/2026-12-17-282-session-plan.md) Confirmed archive refresh and revised Part 2 pilot estimate to 5–8 focused sessions. | #2 active. Next compare depth acquisition with a control and revisit the estimate. No deployment. |
| 17 Dec 2026 | [281](work/2026-12-17-281-status.md) Clarified pilot completion and release scope. | #2 active, seven streams open. |
| 17 Dec 2026 | [280](work/2026-12-17-280-preview-trial.md) Vivo live image and guide confirmed, both cleared on completion. 143 preview submissions, camera closed. | #2 active. No usable depth in 118 paired updates. Next check raw acquisition against a control. No deployment. |
| 17 Dec 2026 | [279](work/2026-12-17-279-v7-assisted.md) v7 movement run reached 419 tracked frames with 8 pairs, zero signal. | Framing unconfirmed in v7. |
| 17 Dec 2026 | [278](work/2026-12-17-278-preview.md) Colour preview and guide for Depth Probe only. Build 8 verified and installed. | #2 active. No release deployment. |
| 17 Dec 2026 | [277](work/2026-12-17-277-v7-still.md) 416/431 tracked, 395 grids and 14 whole planes with no positive pair. | #2 active. No usable stationary depth. |
| 17 Dec 2026 | [276](work/2026-12-17-276-vivo-v7.md) Verified v7 installation on Vivo with camera off. | #2 active. Isolated debug build only. |
| 17 Dec 2026 | [275](work/2026-12-17-275-framing.md) Reviewed headboard framing. | #2 active. Vivo v7 installation and trial pending. |
| 17 Dec 2026 | [274](work/2026-12-17-274-target.md) Selected detailed furniture for the empty-scene baseline. | #2 active. No new trial. |
| 17 Dec 2026 | [273](work/2026-12-17-273-depth-grid.md) v7 distributed coverage built and tested on synthetic data. 26 JVM, 229 measurement, 111 Flutter and one loopback passed. | #2 active. One later empty-scene Vivo check pending. No deployment. |
| 17 Dec 2026 | [272](work/2026-12-17-272-v6-vivo.md) Vivo completed after excluding 42 ahead observations. 419 frames tracked, zero usable centre pixels. | #2 active. [v7 distributed coverage](work/2026-12-17-273-depth-grid.md) verified on synthetic planes. Next check v7 on Vivo in a later non-human session. No sizing or deployment. |
| 17 Dec 2026 | [271](work/2026-12-17-271-v6.md) v5 furniture run tracked 419/434, no valid pixels. Separate timing abort identified. v6 locally verified and installed. | #2 active. Ahead samples excluded. No sizing. |
| 17 Dec 2026 | [270](work/2026-12-17-270-v5-wall.md) v5 wall run completed, 434 waiting and zero tracked frames. | INSUFFICIENT_FEATURES. No depth samples. |
| 17 Dec 2026 | [269](work/2026-12-17-269-v5.md) Added safe error codes, verified 19 JVM tests, Flutter checks, loopback and Vivo debug install. | #2 active. Generic v4 cause unresolved. |
| 17 Dec 2026 | [268](work/2026-12-17-268-v4-short.md) Short camera activity and generic v4 failure. | No completed depth report. |
| 17 Dec 2026 | [267](work/2026-12-17-267-vivo-v4.md) Verified the APK, updated Vivo to Depth Probe v4 and launched with camera closed. | #2 active. Owner-controlled trial pending. |
| 17 Dec 2026 | [266](work/2026-12-17-266-depth-windows.md) Verified v4 APK locally. Window summaries distinguish tracking and pairing failures. All 226 measurement tests passed. | #2 active. Vivo absent on USB. No new trial or deployment. |
| 16 Dec 2026 | [265](work/2026-12-16-265-comparison.md) All 434 frames waited for tracking. v4 separates rejection reasons locally. | #2 active. Test v4 on a detailed non-human target next. No deployment. |
| 16 Dec 2026 | [264](work/2026-12-16-264-still.md) v3 still trial, 433 frames and zero usable centres. | 37 unpaired updates. No height evidence. |
| 16 Dec 2026 | [263](work/2026-12-16-263-vivo-ready.md) Vivo reconnected, verified v3 idle. | Owner-controlled start only. |
| 16 Dec 2026 | [262](work/2026-12-16-262-depth-checker.md) Local lag and overlap checks, 222 measurement tests passed. | No acceptance change. |
| 16 Dec 2026 | [261](work/2026-12-16-261-local-checks.md) v3 debug build verified locally. 16 JVM, 218 measurement, 111 Flutter tests and one loopback passed. | #2 active. No phone use. Future Vivo trial pending owner return. |
| 16 Dec 2026 | [260](work/2026-12-16-260-depth-timing.md) Added separate timing, historical matches and paired 5 × 5 coverage diagnostics. | No threshold relaxation or automatic size. |
| 16 Dec 2026 | [259](work/2026-12-16-259-scene-review.md) Reviewed low centre texture and off-centre detail. | No attribution of timing mismatch to the wall. Measure lag and coverage next. |
| 16 Dec 2026 | [258](work/2026-12-16-258-depth-verdict.md) Clarified device trial verdict. | Runtime support confirmed. No usable distance. |
| 16 Dec 2026 | [257](work/2026-12-16-257-vivo-timing.md) Vivo reported 433 frames, 29 waiting, 402 advancing but late and two invalid. No usable centre reading. All cameras closed. | #2 active. Measure lag and confidence coverage separately from frame alignment. |
| 16 Dec 2026 | [256](work/2026-12-16-256-depth-counters.md) Second run also returned no fresh centre reading. Added temporary diagnostic counters. Eight JVM tests passed. | Updated separate debug APK installed. No measurement claim. |
| 16 Dec 2026 | [255](work/2026-12-16-255-depth-repeat.md) Second camera operation ended after 14.929 s. | Camera lifecycle evidence. Duration cannot establish depth quality. |
| 16 Dec 2026 | [254](work/2026-12-16-254-depth-fixed.md) Fixed Vivo test gave zero fresh centre observations. Camera closed after 14.989 s. | #2 active. Compare with movement-assisted initialization. |
| 16 Dec 2026 | [253](work/2026-12-16-253-depth-support.md) Owner confirmed raw depth supported with camera off. | Runtime configuration passed. Accuracy unknown. |
| 16 Dec 2026 | [252](work/2026-12-16-252-depth-install.md) Separate Vivo debug APK installed and launched. | No production deployment. |
| 16 Dec 2026 | [251](work/2026-12-16-251-depth-probe.md) Depth Probe built. Six JVM tests, 111 Flutter tests, loopback and 215 measurement tests passed. | Local evidence only. Four lint warnings. |
| 16 Dec 2026 | [250](work/2026-12-16-250-vivo-depth.md) Vivo metadata showed no Camera2 depth output. AR services enabled. 215 local tests passed. | #2 active. Isolated ARCore runtime check next. No capture or deployment. |
| 15 Dec 2026 | [248](work/2026-12-15-248-plane-study.md) Compared marker geometry locally. 322/576 simulated results uncertain. 209 tests passed. | #2 active. No ADB device attached. Check Vivo depth capabilities without capture when connected. |
| 15 Dec 2026 | [247](work/2026-12-15-247-shaded-wall.md) Owner reported 20 s followed by manual stop. Camera inactive. | #2 active. Next test independent scale constraints on synthetic inputs. |
| 15 Dec 2026 | [246](work/2026-12-15-246-even-wall.md) Even-light run reached 15 s elapsed, owner stopped manually. | #2 active. Live cause remains open. |
| 15 Dec 2026 | [245](work/2026-12-15-245-crop-vivo.md) 3 × 48 offline checks on Vivo matched the direct RGB baseline. | No production deployment. |
| 15 Dec 2026 | [244](work/2026-12-15-244-crop.md) Verified cropped RGBA and orientation locally, 306 tests passed. | #2 active, seven open. |
| 15 Dec 2026 | [243](work/2026-12-15-243-codex.md) Codex owns all coding. Claude stopped. | No account work required. |
| 15 Dec 2026 | [242](work/2026-12-15-242-conversion-dialog.md) Reviewed conversion dialog and credit eligibility. | #2 active, seven open. Sending owner checks credit type. |
| 15 Dec 2026 | [241](work/2026-12-15-241-coding-review.md) Reviewed coding roles using offline results. | #2 active, seven open. Workflow unchanged. |
| 15 Dec 2026 | [240](work/2026-12-15-240-members-page.md) Reviewed missing Members page. | #2 active, seven open. Invite pending on sender side. |
| 15 Dec 2026 | [239](work/2026-12-15-239-invite-screen.md) Reviewed individual organization screen. | #2 active. Inviting owner checks membership options. |
| 15 Dec 2026 | [238](work/2026-12-15-238-invite.md) Checked Console invite and role guidance. | No changes or spend. |
| 15 Dec 2026 | [237](work/2026-12-15-237-managed-key.md) Corrected 236. CLI already reports a login-managed API key. | #2 active, seven remain. Second organization unconfirmed. |
| 15 Dec 2026 | [236](work/2026-12-15-236-cli-status.md) Local Claude CLI reported claude.ai. API-only setup pending. | #2 active, seven remain. No paid inference. |
| 15 Dec 2026 | [235](work/2026-12-15-235-api-only.md) Recorded API-key-only preference. | #2 active, seven remain. No authentication or billing changes. |
| 15 Dec 2026 | [234](work/2026-12-15-234-personal-key.md) Shared personal key excluded from project use. No switch or spend. | #2 active, seven remain. Separate access pending. |
| 15 Dec 2026 | [233](work/2026-12-15-233-existing-key.md) Clarified authorized project access versus a shared personal key. | #2 active, seven remain. No account change. |
| 15 Dec 2026 | [232](work/2026-12-15-232-console-access.md) Reviewed authorized Claude Code access. No billing or login changes. | #2 active, seven remain. Check billing selection before paid work. |
| 15 Dec 2026 | [231](work/2026-12-15-231-vivo-walls.md) Vivo passed 3 × 48 offline checks. | #2 active, seven remain. Check live frame conversion with synthetic inputs next. |
| 15 Dec 2026 | [230](work/2026-12-15-230-android-walls.md) Android wall replay built and audited. 202 Python and 63 JVM tests passed. | Local verification complete. |


25 December · [Architecture readiness review](work/2026-12-25-692-readiness.md). Contract table reconciled. Part 3 planning remains active.

25 December · [695 · ML workflow comparison](work/2026-12-25-695-ml-review.md). Advisory only. Next remains the Part 3 synthetic adapter.

25 December · [698 · Latest architecture PDF](work/2026-12-25-698-pdf.md). 21 pages, ML proposals distinguished from current features. Part 3 synthetic adapter remains next.

25 December · [699 · Repository inventory](work/2026-12-25-699-repos.md). 66 unique entries exported. No delivery change.
