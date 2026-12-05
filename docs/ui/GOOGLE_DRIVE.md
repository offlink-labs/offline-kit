# Optional Google Office copies

The user authorized this optional online addition on 2026-11-15. Local Office
handoffs remain offline and prefer ONLYOFFICE, with LibreOffice and the relevant
installed Microsoft application offered separately. No Google request occurs
on startup, catalog browsing, local opening or status checks.

For a supported project/repository DOC/DOCX/ODT, XLS/XLSX/ODS or PPT/PPTX/ODP,
The item details panel offers **Open → Google** to create a Docs, Sheets or Slides copy. Files are limited
to 5,000,000 bytes for this first multipart-upload implementation.

1. Choose **Open → Google**. If disconnected, confirm connecting to Google.
2. Follow **Sign in to Google**. Choose your account and grant the file-specific
   Drive scope. Return to the kit and choose **Open → Google** again.
3. Review the exact name, byte count, account and destination editor. Confirm
   only if this file should leave the SSD.
4. After a successful upload, the current tab opens the returned Google document. The SSD original remains unchanged. Conversion
   may change formatting; Google edits do not sync back.

Each confirmed operation creates a new file named `<original stem> (OFFLINE-KIT
copy)` in the account's My Drive, converted to the corresponding Google type.
No existing cloud file is replaced and no sharing permission is added. On an
ambiguous network failure, check Drive before retrying to avoid duplicate copies.

## One-time setup

Create a dedicated Google Cloud project (no billing linkage required by this
implementation), enable the Google Drive API, configure an External/Testing
OAuth audience and add the intended account as a test user. Create a **Desktop
app** OAuth client. Place its downloaded JSON at `runtime/google-client.json`
with owner-only permissions. This folder is ignored by Git. Do not put access
or refresh tokens in this file or commit credentials.

The connection uses a random loopback callback port on `127.0.0.1`, a five-minute
state timeout and PKCE S256. Only `https://www.googleapis.com/auth/drive.file` is
requested. The callback does not log query strings. Tokens and the connected
account exist in process memory only; restart, expiration or **Disconnect
Google** requires signing in again. Disconnect forgets local authorization; it
does not remove Google's account grant or delete cloud copies. Revoke grants
through your Google account if desired.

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
