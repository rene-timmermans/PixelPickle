# Security

## Report a vulnerability

Please do not open a public issue. Use **Report a vulnerability** on the
[Security tab](https://github.com/rene-timmermans/PixelPickle/security/advisories/new).
Reports in Dutch or English are welcome. Describe the version, the operating system, the steps and,
if you may share it, the file that causes the problem.

Only the [latest release](https://github.com/rene-timmermans/PixelPickle/releases/latest) receives fixes.
The Windows program and the Ubuntu 24.04 package contain their own copy of Qt, so its fixes arrive
through a new PixelPickle release.

## Check a download

Releases after 1.13.2 carry a signed statement of the workflow and commit that built them:

```sh
gh attestation verify FILE --repo rene-timmermans/PixelPickle
```

`SHA256SUMS` in each release from 1.13.2 on detects damaged downloads: `sha256sum --ignore-missing -c SHA256SUMS`.

## Good to know

- Photos and project files from someone else are untrusted input.
- Saving keeps the photo data (EXIF) by default, including the location if the camera recorded it.
  The preferences offer saving without the location or without any photo data.
- Recovery copies are not encrypted. They are stored in your own user folder.
