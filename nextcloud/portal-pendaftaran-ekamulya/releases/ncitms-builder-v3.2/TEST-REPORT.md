# Test report — NCITMS Builder V3.2

## Environment and evidence

- Fixture: source V3.0 extracted from supplied GitHub guide, V3.1 patch/module and V3.1.1 hotfix patch; synthetic SQLite data, no production credentials or records. Existing theme `navy` and PNG logo seeded before upgrade.
- Local Python HTTP backend + real Nginx proxy on loopback 8096/8095. Python 3.13 + Pillow 12.3.0. Actual HTTP GET, URL-encoded POST and multipart requests. Test uses simulated HTTPS Origin header, not a real TLS connection.
- Final reproducible run: `python3 tests/test_integration.py`: **50 assertions passed**. Full output in `tests/test-output.txt`.
- Python compile and shell syntax checked. Candidate Nginx config tested with real `nginx -t` on the fixture.

## Coverage

| Group | Local result |
|---|---|
| Portal rendering, existing theme/logo, dashboard, 12 builder menus | Pass |
| Existing login, anonymous access, CSRF, cross-origin, revision guard | Pass |
| Multipart PNG (~720 KB), rejected SVG, draft media private, referenced media deletion blocked | Pass |
| Draft, authenticated preview, escaped malicious text, publishing | Pass |
| Hero/slide configuration, style/favicon, profile/WhatsApp, nav/FAQ, SEO, announcements | Pass |
| Form schedule, category, search, canonical redirect | Pass |
| Analytics/audit, snapshot, restore to draft, maintenance | Pass |
| Existing account/password hash, form URL and original logo preserved; legacy theme change and new legacy logo upload | Pass |
| SQLite quick_check | Pass |
| Chromium visual test | Blocked: `net::ERR_BLOCKED_BY_ADMINISTRATOR` on loopback navigation. No visual pass claimed. |
| systemd installer/rollback on VPS, public HTTPS, Cloudflare, actual Forms/Tables sync | Not run; requires production acceptance. |

The optional Chromium test in the repository is a separate path, not included in the 50 passing assertions. No performance/load, full accessibility, cross-browser or independent penetration testing performed. UI is responsive by CSS design, not yet visually certified. Test results do not prove production compatibility. Installer stops on unrecognized anchors; user must inspect the terminal output.
