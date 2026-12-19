# Optional Google Office copies

The user authorized this optional online addition on 2026-11-15. Local Office
handoffs remain offline and prefer ONLYOFFICE, with LibreOffice and the relevant
installed Microsoft application offered separately. No Google request occurs
on startup, catalog browsing, local opening or status checks.

[Use the Google-copy procedure](APP_INTEGRATIONS.md#microsoft-alternatives-and-google-copies)
for supported formats, confirmation, duplicate avoidance and account revocation.

## One-time setup

[Configure the optional Google client](APP_INTEGRATIONS.md#set-up-the-optional-google-connection).

The connection uses a random loopback callback port on `127.0.0.1`, a five-minute
state timeout and PKCE S256. Only `https://www.googleapis.com/auth/drive.file` is
requested. The callback does not log query strings. Tokens and the connected
account exist in process memory only; restart, expiration or **Disconnect
Google** requires signing in again. Disconnect forgets local authorization; it
does not remove Google's account grant or delete cloud copies. Account-grant revocation is separate from local disconnection.

Existing same-origin, CSRF, mount identity and no-follow file protections apply
to upload preparation and submission. A SHA-256 from the reviewed content must
still match at upload. Changing accounts or expiration invalidates the operation.
Google API failures do not fall back to another account or hosted service. HTTP
redirects are refused when credentials are attached.

Official protocol references:
- [Desktop OAuth with PKCE](https://developers.google.com/identity/protocols/oauth2/native-app)
- [Drive uploads and conversion](https://developers.google.com/workspace/drive/api/guides/manage-uploads)
- [File-specific scope](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)

## Acceptance

Synthetic tests cover type mapping, separate copy creation, byte limits, account
changes, expiration, CSRF, confirmation, changed content, source preservation,
OAuth state and PKCE, token non-disclosure and malformed result links. These do
not establish real-account upload acceptance; record that separately after the
user grants Google access and approves a specific upload.
