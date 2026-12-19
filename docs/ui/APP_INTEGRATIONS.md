# Open files in other Mac apps

In Library or Search, select a file and choose an available **Open** action. The application runs on your Mac and opens the local file. Check that the app and any assets it needs are installed before disconnecting.

## Current application choices

| File or task | Application |
| --- | --- |
| ZIM archive | Kiwix |
| Code | VS Code |
| Office document | ONLYOFFICE, LibreOffice or the matching installed Microsoft app |
| Audio or video | VLC |
| PDF | Preview |
| EPUB or MOBI | Built-in reader or Calibre |

Office handoffs prefer ONLYOFFICE, then LibreOffice and the relevant Microsoft app. A successful local launch does not prove every format will retain its layout. Test a copy of an important file, save it and reopen it offline.

## Missing app setup

Open **Library → Apps**. An **App needed** row offers **Install app**. The panel shows information, publisher links and any associated staged installer. Opening it does not install anything.

If the app is already installed, expand **Already installed? Find the app** and choose **Browse files**. Select its app bundle, then choose **Save app path** and confirm. Refresh detection with **Check again**. **View in Finder** reveals a detected app without launching it.

A staged installer is a file awaiting review. Check the publisher and compatibility before following the normal macOS installation prompts. Keep security checks enabled. Online download links need a connection.

## Read and edit safely

Calibre is an alternative for supported ebooks. For a custom path, select `calibre.app/Contents/ebook-viewer.app`. Calibre can write annotations into an ebook, changing its checksum. Review that setting when you need to preserve the original.

Use Kiwix to search within installed ZIM archives. The kit’s catalog may only contain their filenames and metadata. For media, test playback while disconnected. An available app cannot decode every file or remove protection from a recording.

## Microsoft alternatives and Google copies

Google Docs, Sheets and Slides copies require a connection and a configured Google client. For DOC/DOCX/ODT, XLS/XLSX/ODS or PPT/PPTX/ODP in a project or repository, choose **Open → Google**. The current upload limit is 5,000,000 bytes.

Sign in, then choose the action again. Review the filename, size, account and destination before confirming that the file may leave the drive. A successful upload creates a new converted copy named `<original stem> (OFFLINE-KIT copy)` in My Drive and opens it in the current tab. The original remains on the drive. Formatting can change, and Google edits do not synchronize back. Existing cloud files and sharing permissions are unchanged.

Each confirmation creates a new copy. If a transfer fails ambiguously, check Drive before retrying. **Disconnect Google** forgets local authorization but leaves the account grant and uploaded copies in Google. Review account permissions separately.

## Set up the optional Google connection

Create a dedicated Google Cloud project, enable the Drive API and configure the
OAuth audience for the intended accounts. For an External/Testing client, add
the intended account as a test user. Create a **Desktop app** OAuth client. Put the downloaded client JSON at `runtime/google-client.json` with owner-only permissions. Keep it out of Git and do not put access or refresh tokens in that JSON. The client requests the file-specific `drive.file` scope and uses a local callback. The sign-in attempt expires after five minutes. Tokens are held in process memory, so restart or expiration requires another sign-in. If you need to revoke the account grant, use Google account permissions; Disconnect Google alone does not revoke it.

The [integration reference](APP_INTEGRATIONS.reference.md) and [Google reference](GOOGLE_DRIVE.reference.md) retain developer contracts and recorded tests. Real account uploads and actual disconnected app behavior need separate validation. [Contributor instructions](../contributing.md#add-a-mac-application) cover registering, staging and validating another app.

## If a handoff fails

Keep the selected file. Check the app path in Library → Apps, confirm the drive is connected and retry with a supported file. Use [troubleshooting](../troubleshooting.md) for a missing runtime or ended session. Check [privacy](../privacy.md) before sending a file to another service.

<a id="shared-contract"></a>

<a id="implemented-handoffs-and-verification-status"></a>

<a id="add-a-new-application"></a>

<a id="onlyoffice-selection--2026-11-15"></a>

<a id="libreoffice-fallback-check--2026-11-15"></a>

<a id="metadata-validation-and-source-review--2026-11-27"></a>

<a id="install-action-for-missing-apps"></a>
