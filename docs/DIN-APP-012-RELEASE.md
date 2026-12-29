# DIN-APP-012 — Admin release record
Date: 2026-12-29. Approved scope: separate Android and iOS Admin wrappers. No HR, kiosk, employee or vendor feature changes.
## Role roadmap
DIN-APP-012 Admin (/); DIN-APP-013 HR (/hr); DIN-APP-014 Kiosk (/kiosk); DIN-APP-015 Employee (/kiosk with daily lock). Later roles require separate approval.
## Identity and architecture
Jayalakshmi Dining Admin; Android application ID and iOS bundle ID in.jayalakshmi.dining.admin; version 0.0.1, build 1. HTTPS https://dining.jayalakshmi.in/ only for top-level navigation. Android existing WebView and mandatory updater, independent admin-v prefix and dining-admin APK asset; existing signing secrets reused. iOS UIKit/WKWebView, iOS 16+, persistent default data store, safe area, retry and pull refresh. Navigation restriction is not server authorization.
## Source evidence
Android workflow commit 7b49d48e387cca78b38eb70e9e3a45e13f37ece2; iOS workflow commit 35de6022a7fc3fc1ec3b904d88b57f304f5fc45a; PRD/roadmap commit 57f317e9f1f6189387138d20989a219d6e180df8.
Android build: https://github.com/binesheb/dining.jayalakshmi.in/actions/runs/52549228568
iOS build: https://github.com/binesheb/dining.jayalakshmi.in/actions/runs/52549302537
## Build and distribution
Android: existing workflow compiles debug, signs release using persistent configured secrets, verifies signature and version, generates SHA256, publishes admin-v0.0.1 if absent. Do not replace existing releases. Expected asset dining-admin.apk. iOS: xcodegen generate --spec ios/admin/project.yml; xcodebuild -project ios/admin/DiningAdmin.xcodeproj -scheme DiningAdmin -configuration Release -sdk iphoneos -derivedDataPath build-ios CODE_SIGNING_ALLOWED=NO build. Workflow packages unsigned IPA for build verification only; not installable. No signing credentials stored in repository.
## Release acceptance checklist
- [ ] Android workflow successful; APK asset, checksum, package ID, version and signing identity verified.
- [ ] iOS workflow successful; unsigned artifact verified.
- [ ] Apple signing/provisioning and application icon configured; signed distribution artifact produced.
- [ ] Real Android/iOS device tests: startup, authentication, theme, navigation restrictions, connectivity recovery, refresh, safe areas, update behavior where applicable.
- [ ] Server-side role access verified before staff distribution.
- [ ] Android native pull-to-refresh and dedicated retry screen implemented or explicitly deferred; existing automatic retry retained.
- [ ] Record final build evidence and operator acceptance before marking stable.
## Status
Source implementation committed. Build and release acceptance pending. Do not claim installable iOS or verified Android until evidence exists. Existing Android workflow matrix may rebuild other flavors; published releases are not overwritten. No production deployment performed.

## Build status update
Android run 52549228568 completed successfully. Release exists; assets: dining-admin.apk (17848 bytes), dining-admin.apk.sha256 (83 bytes). Workflow signature/version/checksum gates completed; independent device verification pending. iOS run 52549302537 was queued at last check.

2026-12-29 — DIN-APP-012: Android Admin auto-update worked, confirmed by operator Binesh. Mark auto-update functional device check passed (operator-reported); exact source/target versions and device model not supplied. Other device, authorization and iOS release gates remain open.
