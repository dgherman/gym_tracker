# gym_tracker
Simple gym sessions tracker

## Features

- **Session Logging**: Log gym sessions against purchased packages with duration, trainer, and optional partner sharing.
- **Package Management**: Buy personal or shared 2-person packages; automatic partner linking via email.
- **Activity Tracking**: Optionally log structured activities per session, grouped by admin-managed categories (Strength, Cardio, Mobility, Other) with category-defined metric fields (e.g. reps, weight in lbs, duration). A global activity library lets any user create activities that everyone can use; log at session-create time or edit retroactively.
- **Reports & History**: Session history, analytics by trainer/duration/partner, and remaining-session summaries.
- **Admin Tools**: Manage trainers, packages, and the activity library (categories, metric fields, deactivation).

## Changelog
### 2026-12-27 - Safer client invites
- Invite links stop working after 7 days. Use "Resend invite" to send a new one.
- Opening an invite link now shows a Confirm button. Before, opening the link was enough, so an email scanner could confirm the account.

### 2026-12-27 - Docs: remove personal email addresses
- Planning docs now use placeholder addresses instead of real ones.

### 2026-12-27 - Security hardening
- Trainer, package, category and field names are escaped everywhere, so text saved in the app cannot run as code in someone's browser.
- New Content Security Policy: only the app's own scripts run. Inline handlers were replaced, CDN files are checked by hash, and Chart.js is pinned to 4.6.4.
- With an `https://` `BASE_URL`, the app refuses to start unless `SESSION_SECRET` has at least 32 characters. Before, a missing secret silently fell back to a public default.
- The container runs as an unprivileged user, without compilers. `.dockerignore` keeps `.env` files and git history out of the image.

### 2026-12-27 - Safer automatic updates
- The weekly rebuild still picks up new versions by itself, but only installs Python packages that are at least 7 days old, so a compromised release has time to be found and removed. OS patches from the base image still arrive immediately.
- The image now installs exactly the package versions that passed the tests, verified by hash.
- CI checks the installed packages for known vulnerabilities and fails the run if it finds one, without blocking the image.
- For an urgent fix, run the workflow by hand with `min_package_age_days` set to `0`.
- GitHub Actions are pinned to exact commits, with monthly Dependabot update PRs.

### 2026-12-27 - Fix: server errors when deleting or editing purchases
- Deleting a purchase that still has logged sessions now shows a message asking to delete them first, instead of failing with a server error.
- Editing a purchase through the API keeps omitted fields and rejects empty, negative or inconsistent session counts. Before, an omitted count was saved as empty and broke the history and summary for the owner and partner.
- A purchase with an empty session count is shown as 0 instead of causing an error. No database change.

### 2026-12-27 - Security: HTTPS-only session cookie and HSTS
- When `BASE_URL` starts with `https://`, the session cookie is marked `Secure` and responses carry `Strict-Transport-Security: max-age=86400` (one day, this host only). Existing sessions keep working.
- Local runs with an `http://` `BASE_URL` are unchanged.
- Fixed a regression from the Starlette upgrade: active users were logged out 14 days after login. The 14 days count from the last request again.

### 2026-12-27 - Security fix: unverified Google emails cannot sign in
- Sign-in is refused with `403` unless Google reports the account's email as verified. Before, someone with an unverified Google account could claim an invited client's account before that client first signed in.

### 2026-12-27 - Fix: logout signed you straight back in
- Logging out now ends on a "You are signed out" page. Before, it went to the home page, which redirected to Google, and Google signed the user back in without asking.
- "Sign in with Google" on that page asks which Google account to use.

### 2026-12-26 - Security update: FastAPI and Starlette
- FastAPI goes from 0.115 to 0.168 and Starlette from 0.46 to 1.x, which clears all known security advisories for Starlette 0.46.2. No app code or database change.
- `requirements.txt` now sets a minimum Starlette version, so an older vulnerable release cannot be installed.
- JSON requests with a body must now send a JSON `Content-Type` header. The web pages already do; custom scripts may need it.

### 2026-12-26 - Security fix: disabled users lose access immediately
- Every request now re-checks that the logged-in user is still `active`. Disabling a user ends their existing sessions on the next request, instead of only blocking new logins.

### 2026-12-26 - Security fix: login bypass
- Requests sending `Accept: application/json` no longer skip the login check. Without a session they now get `401`; browsers are still redirected to `/login`.
- Session, purchase, history, summary, trainer, package, category and activity handlers now also require a login themselves (`require_login`), so they cannot run without a user.
- The login check uses the raw request path, so a forged `Host` header cannot make a private path look public.

### 2026-11-20 - Weekly image rebuild
- CI now also runs every Monday (and on demand) and rebuilds `gym-tracker-app:latest` from `main` with a freshly pulled `python:3.11-slim` base, so OS security patches reach the image without a code change.


### 2026-09-07 – Client “Last Seen” Activity Timestamp

- **Admin Client Management now shows a “Last seen” column** (`/admin/clients`, after Invited/Confirmed) with the last time each client made an authenticated request, at date and `HH:MM:SS` precision. The value renders in the viewer's browser-local timezone (`YYYY-MM-DD HH:MM:SS`); a plain `… UTC` string is shown when JavaScript is disabled, and an em dash when the client has not been seen since this shipped.
- New nullable `users.last_seen_at` column (migration `lastseen01`, `down_revision = onboard01`), stored as naive UTC. No backfill — `NULL` until a user's next authenticated request after upgrade.
- `LoginRequiredMiddleware` records activity for any request carrying a valid session (including authenticated JSON API calls), and skips unauthenticated requests, `PUBLIC_PATHS`, and `/static/`. Writes are throttled to at most one per user per 5 minutes via a single atomic conditional `UPDATE`, with the clock floored to whole seconds so MySQL's fractional-second-less `DATETIME` cannot shorten the interval. A failure in the activity write is swallowed and logged, and never turns a page into a `500`.
- Because logged-in sessions are long-lived, `last_seen_at` reflects genuine site activity rather than login time — an active user who never signs out still updates it.
- Deploy code and `alembic upgrade head` together, once.

### 2026-09-06 – First-Login Onboarding Tour, Retroactive Session Dating, BASE_URL Consolidation

- **Guided onboarding tour**: the first login shows an interactive driver.js walkthrough of the dashboard — purchase a package, then log a session field by field (date/time, package, trainer, activities), then Reports and History. New nullable `users.onboarded_at` column (migration `onboard01`, `down_revision = clientmgmt01`) records completion; existing users are backfilled on upgrade so only genuinely new accounts see the tour. Replay anytime via the "Show tips again" menu link or `/?tour=1`. New endpoint `POST /api/onboarding/complete` (login required, idempotent, returns 204) is the only writer of `onboarded_at` — the OAuth callback and `/dev/login` never set it.
- **Retroactive session date/time**: the Log Session form has a date/time picker defaulting to the current local time, so sessions can be logged for past dates. `POST /sessions/` accepts an optional `session_date` (client sends a UTC ISO string); it is stored as naive UTC. Timestamps more than 5 minutes in the future are rejected with `422` and no row is created.
- **History / Reports navigation**: the bottom "Back" button moved to the top of both pages and is relabelled "Home" (spaced below the header banner); History's redundant page-local title link was removed.
- **`APP_BASE_URL` removed**: invite and confirmation links now build from the existing `BASE_URL` setting, falling back to the incoming request host. Remove the `APP_BASE_URL` line from deployment env after upgrading.

### 2026-09-06 – Branch Test Images in CI

- Pushing any non-`main` branch now builds and publishes an `arm64` test image to `ghcr.io/<owner>/gym-tracker-app:branch-<sanitized-ref>` (plus a commit-SHA tag), so a feature branch can be deployed and verified before it is merged. `main` still publishes the multi-arch `latest` and SHA tags unchanged. A non-blocking retention job prunes untagged and older `branch-*` image versions while protecting `latest` and released images.

### 2026-09-05 – Client Management (Admin-Managed Access)

- **Replaced the `ALLOWED_EMAILS` allowlist with an admin-managed invite system.** Admin Console → Client Management (`/admin/clients`, admin only) adds and removes users. Adding a client creates a `pending` account and emails a tokened confirmation link; clicking it (`GET /invite/confirm`) activates the account, after which the user signs in with Google. Removal is a soft disable that revokes login but keeps the user's purchases, sessions, and progress history.
- Schema (migration `clientmgmt01`, `down_revision = pe01standalone`): `users` gains `status` (`pending`/`active`/`disabled`), `invite_token_hash` (SHA-256 of the raw token; the raw token exists only in the email link), `invited_by_id`, `invited_at`, and `confirmed_at`; `google_sub` is now nullable (a pending invite has none until first login). The migration backfills existing rows to `active`, seeds a row per current `ALLOWED_EMAILS` entry, and aborts without changes if any pre-existing emails collide case-insensitively. Case-insensitive email uniqueness is enforced at the database level and via a fail-closed lookup helper across OAuth login, client creation, partner matching, and `/dev/login`.
- Admin API (all admin only): `POST /api/admin/clients` (add + send invite), `POST /api/admin/clients/{id}/resend`, `POST /api/admin/clients/{id}/disable`, `POST /api/admin/clients/{id}/reinvite`. Invite tokens do not expire; admins can resend a fresh token or re-invite a disabled user. Concurrent creates resolve to `409`, not `500`.
- New `gym_tracker/email.py`: outbound email behind a small provider abstraction, with a Resend transport (`RESEND_API_KEY`). With `EMAIL_ENABLED` unset or false (the default for local runs and tests) the confirmation URL is logged instead of sent. Env: `EMAIL_ENABLED`, `EMAIL_PROVIDER`, `RESEND_API_KEY`, `EMAIL_FROM`, `EMAIL_REPLY_TO`, `BASE_URL`.
- Deploy code and `alembic upgrade head` together, once; then remove `ALLOWED_EMAILS` from deployment env.

### 2026-06-12 – Standalone Progress Entries

- **Standalone progress entries**: record activity progress for any past date without a session (Reports → Progress → "+ Add progress"). Admins and trainers can log entries on behalf of other users. New `progress_entries` table (migration `pe01standalone`); entries merge seamlessly into Progress charts.

### 2026-06-11 – Person-Slot Semantics Fix, History Display, Multi-Field Trend Charts

- **Fixed swapped per-person activity attribution in couples sessions.** The frontend sent `person_slot` relative to the logged-in user (1=me) while the backend stored/displayed it as absolute (1=purchase owner), so activities logged by the purchase *partner* showed under the wrong person. The wire contract is now explicitly requester-relative (1=me, 2=the other person) and the backend translates to/from absolute storage (`activities.user_slot_in_session` / `relative_to_stored_slot` on write; viewer-relative `person_slot` in `SessionActivityRead` via `person_slot_for_viewer` on read). Stored slots remain absolute; progress attribution is unchanged.
- **Data migration `4093faf32ea1`** (data-only, no schema change) repairs rows written inverted before the fix: swaps slots 1↔2 on couples-session activity rows whose creator is not the purchase owner. Deploy code + `alembic upgrade head` together, once.
- History: couples sessions now render activities with the same per-category grouping as solo sessions (uppercase category header per person) instead of inline category badges.
- Reports → Progress: trend chart and per-category mini charts now plot **all numeric fields** of an activity in one graph (e.g. weight + reps), with the category's primary field on the left y-axis and remaining fields on a right y-axis; the single-field selector is gone. Points are aligned per logged entry (new `rid` row id in `/reports/progress/data` series), so multiple entries on the same day stay distinct.
- New `scripts/restore_prod_backup.sh`: pulls the latest prod S3 dump into the local Docker DB (drop + reload + `alembic upgrade head`).

### 2026-06-09 – Reports Tabs + Progress (Per-User Activity Stats)

- Reorganized the Reports page into three tabs: **Sessions** (training-minute charts), **Billing** (total cost + sessions-remaining per package), and a new **Progress** tab.
- **Progress** shows the logged-in user's own activity stats — a summary table (Times / Best / Total / Latest per activity) plus a trend chart of any numeric field over time. Attribution is per `person_slot`: solo sessions and the user's tagged rows in couples sessions count; the other person's rows do not. `weight` totals are omitted (Σweight is meaningless); additive fields (reps/distance/duration) are summed.
- New endpoint `GET /reports/progress/data` (login required) backed by `crud.user_activity_rows` + a pure `gym_tracker/progress.py` aggregator.
- Progress summary table sorts by Category (ascending/descending), and each category can expand to show a grid of mini trend charts (one per activity, primary field over time).
- Added a **Custom** date range (from/to) to a shared range control now used by both Reports and History; range is page-level and drives all tabs.
- Mobile-responsive: scrollable tabs, wrapped pills, horizontally-scrollable tables, fluid charts. Numeric values trim trailing `.0`.

### 2026-06-03 – Per-Person Activity Tracking & Couples Edit-Auth

- Added per-person activity recording for couples sessions via `person_slot` field on `session_activities` (1=owner/Person A, 2=partner/Person B, null=Both/Shared for legacy rows).
- Log/edit UI renders separate add-activity sections for each person in couples sessions; legacy shared rows display read-only.
- Either participant (owner or partner) can now edit or delete a couples session; previously restricted to the user who logged the session.
- Pack reallocation on duration change is always scoped to the purchase owner, regardless of which participant edits.
- Activity value display now shows units consistently in the log/edit modal (previously raw `key: value`); duration fields render as whole minutes (`N min`) instead of an ambiguous `mm:ss`, and the `min` unit is seeded on duration fields so the entry form hints minutes.

### 2026-06-02 – Activity Tracking

- Added optional structured activity logging to sessions with category-based metric schemas (Strength, Cardio, Mobility, Other).
- New tables: `activity_categories`, `category_fields` (admin-defined metric schema), `activities` (global, deduplicated library), `session_activities` (one JSON `values` row per activity per session).
- Global activity library: any user creates activities; deduplicated case-insensitively per category; soft-deleted by admin.
- Log at session-create time and add/edit/remove retroactively on existing sessions; values validated server-side against the category's active fields; reconciliation upserts by id and deletes omitted rows. Activities cascade-delete with their session.
- Admin page `/admin/activities` for managing categories, fields, and the activity library.
- Dev-only `GET /dev/login` (gated by `DEV_LOGIN` env) for local UI testing without Google OAuth.
