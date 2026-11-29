---
title: "HTTP security"
---

<span id="http-security"></span>

Incoming request values and external responses are untrusted. Use typed
request accessors, enforce domain validation, and bound the amount of input
the application consumes. Request body and multipart limits are configured
at application startup. Uploaded filenames are display metadata only; choose
an application-owned destination path when storing an upload.

Response header names and values reject malformed tokens and line breaks.
Cookie values and attributes are validated, with `Secure`, `HttpOnly`, and
`SameSite=Lax` defaults. Redirects are local by default; external redirects
require explicit permission. File downloads require a trusted application
path.

Outgoing TLS verification is enabled by default. Set finite timeouts and
bounded connection limits. Redirect following is disabled by default. Direct
outbound destinations reject non-HTTP(S) schemes, embedded credentials,
protocol-relative URLs, control characters, and backslashes. Relative paths
must resolve against a configured HTTP(S) base URL. Retry policy respects
idempotency: unsafe methods are not retried without an `Idempotency-Key`.
Transport and status errors omit credentials, URLs, and response payloads
from their default messages.

Do not log full request or response bodies, authorization headers, cookies,
tokens, or sensitive query values. The outbound URL checks are practical
input restrictions. They do not resolve DNS, reject private or link-local
addresses, validate redirect targets, or prevent DNS rebinding. They do not
provide comprehensive SSRF protection. Applications accepting user-selected
destinations need an egress policy at the connection boundary.

Use `CorsMiddleware`, `TrustedHostMiddleware`, and
`HttpsRedirectMiddleware` for their documented Starlette behavior. Set
`http.server.trusted_proxies` to explicit IP addresses or networks before
accepting forwarded client, host, port, protocol, or prefix metadata. The
default is empty and ignores forwarded values. A wildcard trusts every peer
and is safe only behind a network boundary that blocks direct untrusted
access.

Maintenance mode rejects requests before endpoint execution and accepts only
validated absolute path patterns as exceptions. The secure response headers
remain present on maintenance responses. Console `down` and `up` commands
persist runtime state per application. Optional bypass paths issue a signed,
HTTP-only, secure cookie with a bounded lifetime; invalid or expired cookies
do not bypass maintenance mode.

The canonical `ApplicationBuilder` adds response security headers by default:
`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, a strict referrer
policy, cross-domain policy denial, and disabled legacy XSS filtering. The
application can override or remove these through `http.server.security_headers`;
explicit response headers take precedence. Configure Content Security Policy
for the assets the application serves. Configure HSTS only at a deployment
boundary that trusts the HTTPS termination path.

Authentication, authorization, session, CSRF, and distributed rate-limit
policies require their owning components.
