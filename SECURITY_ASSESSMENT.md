# NetPulse Security Assessment

Assessment of the current FastAPI and React workspace. Findings describe observed
behavior; unverified deployment behavior is marked for review.

| Area | Finding | Evidence |
| --- | --- | --- |
| Authentication | Confirmed issue before Hands-on 9: API routes had no user authentication. | No login route, user model, or credential dependency existed. |
| Authorization | Confirmed issue before Hands-on 9: writes and reads had no role checks. | Device registration and status update were public. |
| Validation | Already protected in reviewed API inputs. | Pydantic models constrain device fields, IPv4 values, status, and list pagination. |
| SQL queries | Already protected in reviewed repository paths. | SQLAlchemy expressions and ORM operations are used; no interpolated SQL was found in the reviewed paths. |
| XSS | Already protected in the reviewed React views. | Device and alert fields render as React text; no unsafe HTML rendering was found. |
| Error handling | Already protected in reviewed API handlers. | Unexpected errors return a generic 500 response; domain errors use explicit status codes. |
| Secrets | Requires deployment review. | No signing secret or environment configuration existed in the application. Ensure local `.env` is ignored and production secrets are injected securely. |
| Logging | Already protected in reviewed application logging. | Request URLs/bodies are not logged, and top-level sensitive fields are redacted. |
| CORS | Requires deployment review. | No CORS middleware or explicit origin policy existed. |

## Hands-on 9 Verification

Verified in code and isolated tests: passwords use Argon2; unknown usernames
perform dummy-hash verification; malformed hashes fail closed; HS256 tokens
require `sub`, `iat`, and `exp`; active users and current roles are loaded from
SQLite for every protected request; generic 401 responses include a Bearer
challenge; viewers receive 403 for write routes; and user profiles omit the
password hash. Device creation and status changes are admin-only. Existing
device, alert, and analytics reads require authentication but are available to
both roles.

The API restricts CORS to configured frontend origins, omits credentialed
cookies, and adds `nosniff`, `DENY`, and `strict-origin-when-cross-origin`
headers. Validation responses omit submitted input values. The user seeder is
idempotent and reads passwords only from local environment configuration.

Verification outcome: 50 backend tests passed, including login, 401/403,
expired/tampered tokens, live role changes, validation redaction, CORS, headers,
and seed idempotency. The frontend production build succeeded. Admin and Viewer
sign-in and role controls were verified in a browser using a disposable
isolated SQLite database; the four screenshots in `submission-evidence/`
contain no credentials, hashes, or tokens. The learner database retained its
17 devices and 4 alerts; no persistent demo users were seeded. The existing
Starlette/httpx deprecation warning remains.

The local demo uses HTTP and is not production-ready without HTTPS and managed
signing secrets. MFA, refresh tokens, token revocation, password reset, and
production rate limiting remain out of scope. Refresh-to-login behavior follows
from in-memory token storage but was not captured as a separate browser check.