# Audit V3.3.2

Production log V3.3.1 confirms 3 published banners, autoplay enabled at 5 seconds, SQLite ok. Screenshots show all three posters in vertical layout. Source V3.3.1 disables rotation when reduced motion is enabled and stacks every poster when JS fails to initialize. The exact client-side trigger is not proven; both pathways addressed. No Nginx or Cloudflare policy change is required by this hotfix.

- HTTP/Nginx local: 96 completed checks.
- Chromium: 41 distinct completed public slideshow checks, including 3 posters, blocked JS desktop/HP, reduced motion and pause/resume lightbox. Desktop and HP checks completed within a run that later timed out; other cases completed separately. See raw case results.
- Admin Chromium: 20 completed checks.
- Browser test uses captured full HTML and exact script hash, small stand-in media, not a live connection to production. No claims of verified production behavior.
- CSS fallback opens direct image URL, not modal, when JS is unavailable; hyperlink target verified, navigation to a real production image not tested.
- Installer and rollback use existing systemd design; Bash syntax and Python syntax validated, not executed on production.
