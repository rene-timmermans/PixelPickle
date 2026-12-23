# Security policy

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use **Report a vulnerability** on the
[Security tab](https://github.com/rene-timmermans/PixelPickle/security) of this repository; only the maintainer
can read that report.

Helpful to include: the version (Help > About), your system, the steps, and the file that causes the problem if you
are allowed to share it.

## Supported versions

Only the latest release gets security fixes. The Windows program and the Ubuntu 24.04 package contain their own copy
of Qt, so fixes in Qt reach those through a new PixelPickle release as well.

## Checking a download

Every release from 1.13.2 on has a `SHA256SUMS` file:

    sha256sum --ignore-missing -c SHA256SUMS
