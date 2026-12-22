Name:           pixelpickle
Version:        %{pp_version}
Release:        1%{?dist}
Summary:        Photo editor for Linux with a clear, familiar tool layout
License:        GPL-3.0-or-later
URL:            https://github.com/rene-timmermans/PixelPickle
Source0:        pixelpickle-%{version}.tar.gz
BuildArch:      noarch
Requires:       python3 >= 3.11
Requires:       python3-pyside6
Requires:       python3-numpy
Requires:       python3-pillow
Requires:       python3-cups
Recommends:     google-noto-sans-fonts
Recommends:     google-noto-sans-cjk-fonts
Recommends:     google-noto-sans-arabic-fonts
# AVIF and JPEG XL, and HEIC with libheif-freeworld. That is only in RPM Fusion: dnf installs it along when that
# source is enabled and skips it otherwise (a hard requirement would block the installation there)
Recommends:     kf6-kimageformats
Recommends:     libheif-freeworld
# The Python files live outside site-packages: do not byte-compile them or derive dependencies from them
%global __brp_python_bytecompile %{nil}
%global __requires_exclude_from ^%{_datadir}/pixelpickle/.*$

%description
PixelPickle is a photo editor for Linux with a clear, familiar layout of menus, tools and
shortcuts: layers, masks, adjustment layers, selections, retouching and more than 140 effects.

%prep
%setup -q

%install
sh packaging/stage.sh %{buildroot}

%files
%license LICENSE
%{_bindir}/pixelpickle
%{_datadir}/pixelpickle/
%{_datadir}/applications/pixelpickle.desktop
%{_datadir}/icons/hicolor/*/apps/pixelpickle.png
%{_docdir}/pixelpickle/README.md
%{_datadir}/licenses/pixelpickle/LICENSE
