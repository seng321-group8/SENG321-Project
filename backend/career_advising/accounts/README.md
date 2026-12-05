# accounts: registration, verification, login and roles (#87)

Endpoints (see `openapi.yaml`, tag Auth). All return the standard error body.

| Operation | Method and path | Success |
|---|---|---|
| `registerStudent` | `POST /api/v1/auth/register` | 201 `{email, verificationRequired}` |
| `verifyEmail` | `POST /api/v1/auth/verify-email` | 200 `{verified}` |
| `resendVerification` | `POST /api/v1/auth/resend-verification` | 202 (same answer for any address) |
| `login` | `POST /api/v1/auth/login` | 200 `{token, user}` |

## Using it in other modules

```python
from rest_framework.permissions import IsAuthenticated
from career_advising.accounts.permissions import IsStudent, IsAdmin, roles_required

class MyView(APIView):
    permission_classes = [IsAuthenticated, IsAdmin]                      # one role
    # permission_classes = [IsAuthenticated, roles_required("ADVISOR", "ADMIN")]   # several
```

* Wrong role -> 403 `FORBIDDEN`; missing, malformed, invalid or expired token -> 401 `UNAUTHORIZED`.
* Ownership checks ("only my own advisor's slots") stay in your service: raise `Forbidden()` from `career_advising.domain.errors`.
* Errors: raise a `DomainError` subclass from `domain/errors.py`; the handler returns
  `{"code": "...", "message": "...", "details": [{"field", "message"}]}`. Codes are upper-case and must match `openapi.yaml`.
* `request.user` is `career_advising.accounts.models.User` (`id` is a UUID, `role` is `STUDENT`, `ADVISOR` or `ADMIN`, `student_no` is derived from the e-mail).
* Advisor and admin accounts are not self-registered: create them in the admin API (#129) or the seed loader (#97) with `role` set and `email_verified=True`.

## Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `AUTH_TOKEN_SECRET` | `DJANGO_SECRET_KEY` | HS256 signing key; set a long random value outside local development |
| `ACCESS_TOKEN_TTL_SECONDS` | 28800 (8 h) | bearer token lifetime |
| `VERIFICATION_TOKEN_TTL_SECONDS` | 86400 (24 h) | verification link lifetime |
| `RESEND_VERIFICATION_LIMIT` / `_WINDOW_SECONDS` | 3 / 3600 | resend requests allowed per address per window (429 afterwards) |
| `FRONTEND_URL` | `http://localhost:5173` | base of the link in the verification e-mail (printed to the console in development) |

Notes: the rate limit uses Django's cache (per process in development). The User table has no migration yet; #86 creates the migrations for all models, User included.
