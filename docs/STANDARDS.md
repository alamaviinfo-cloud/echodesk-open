# Standards and good practice

This page lists the open standards that the software uses and the principles that we follow. We have no outside certificate for any of them.

## Technical standards

| Area | Standard | Where |
|---|---|---|
| API | [OpenAPI](https://spec.openapis.org/oas/latest.html), [JSON (RFC 8259)](https://www.rfc-editor.org/rfc/rfc8259) | The API between the server and the web app |
| Spreadsheets | [Office Open XML (ISO/IEC 29500)](https://www.iso.org/standard/71691.html), [CSV (RFC 4180)](https://www.rfc-editor.org/rfc/rfc4180) | Imports and exports |
| Calendars | [iCalendar (RFC 5545)](https://www.rfc-editor.org/rfc/rfc5545) | Task calendars |
| Dates | [ISO 8601](https://www.iso.org/iso-8601-date-and-time-format.html) | Dates in the API |
| Currencies | [ISO 4217](https://www.iso.org/iso-4217-currency-codes.html) | Currency codes |
| Text | [Unicode](https://home.unicode.org/), UTF-8 | Turkish, Arabic and other scripts, with right-to-left layout |
| Two-factor codes | [TOTP (RFC 6238)](https://www.rfc-editor.org/rfc/rfc6238) | Sign-in, works with common authenticator apps |
| Sessions | [JSON Web Token (RFC 7519)](https://www.rfc-editor.org/rfc/rfc7519) | Short-lived access tokens |
| Phone app | [Web App Manifest](https://www.w3.org/TR/appmanifest/), [Service Workers](https://www.w3.org/TR/service-workers/) | Installable web app, forms without a connection |
| Database | SQL on [PostgreSQL](https://www.postgresql.org/) | Storage |

## Principles

- **[Principles for Digital Development](https://digitalprinciples.org/).** Forms work offline and on paper, the code is open, and a person keeps the decision.
- **[Minimum Standards for Child Protection in Humanitarian Action](https://alliancecpha.org/en/cpms).** Protection concerns are sealed, access follows need, and a child from age 12 gives their own assent. The software supports this work. It does not replace trained staff or your own procedures.
- **[OWASP Top Ten](https://owasp.org/www-project-top-ten/).** We use it as a checklist: permissions are checked on every request, sign-in attempts are limited, and uploads are scanned.
- **[Web Content Accessibility Guidelines (WCAG)](https://www.w3.org/WAI/standards-guidelines/wcag/).** We use them as a guide. We have not tested the web app against a conformance level.

## Working without closed components

The software runs on open-source components: Python, Django, FastAPI, Nuxt, PostgreSQL, Caddy, and ClamAV for scanning uploads.

One optional feature uses a closed service. Photo import sends pages to Anthropic's Claude API. It is off by default. Without it, people type the form in, fill it in on a phone or import a spreadsheet, and every other part works the same. An option to use a model on your own server is on the [roadmap](../README.md#roadmap).
