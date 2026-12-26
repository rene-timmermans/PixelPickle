# PixelPickle

[Nederlands](README.md) · **English**

<img src="pixelpickle/data/icons/pixelpickle-256.png" width="64" alt="PixelPickle icon">

A photo editor for Linux and Windows with a clear, familiar tool layout. Menus,
tools and keyboard shortcuts have fixed, logical places, so you can get started
without having to search.

![PixelPickle with a photo open, tools on the left and the colour and layers panels on the right](docs/screenshots/mainwindow.png)

## What it does

**Workspace**

- A menu bar, standard toolbar and tools toolbar with flyout groups.
- An options bar with settings for the selected tool: the same height and neatly aligned for
  every tool, with its own presets. Each input field has a slider for making large changes quickly.
- Materials, Layers, History, Histogram, Overview and Brush Variance palettes that can be detached
  and placed freely; Standard, Tools, Effects and Photo toolbars.
- Rulers, guides (drag them from the rulers), a grid and snapping to the grid or guides; a magnifier
  and a full-screen preview.
- Multiple images at once, as tabs or separate windows.
- Right-click menus on the image, empty workspace, tabs, layers, Pen and vector objects.
- Drag images from your file manager, a screenshot or a browser into the window to open them;
  hold Ctrl to add them as a new layer in the image you drop them onto.
- An uncluttered standard toolbar with icons only, including Full Screen Edit; toggle toolbars
  and palettes through View.
- Clean line icons in your own theme's accent colour, suited to both light and dark themes.
- Scrollbars around large images; configurable checkerboard and shading in preferences.
- Nine languages: English, Dutch, German, French, Spanish, Italian, Russian, Chinese and Arabic.

**Tools**

- Pan and zoom, select and move.
- Selections: rectangle, ellipse and other shapes, freehand (including point-to-point and Smart Edge)
  and a magic wand with match modes and tolerance. The Selections menu has everything to refine a
  selection: colour range, similar colour, feathering inwards or outwards, anti-aliasing, removing specks
  and holes, selection borders, floating, saving to alpha channels or disk, and Edit Selection (paint the
  selection itself, with a red overlay for unselected areas). Point-to-point selection automatically
  scrolls near the window edge. Move a selection pixel by pixel with the arrow keys (Shift: 10 pixels,
  Ctrl: outline only); holding a key accelerates movement.
- Crop with an adjustable frame: corner and edge handles, fixed proportions, typed dimensions and
  alignment to the layer or image. Double-click inside the frame to crop.
- Straightening, perspective correction, red-eye removal, cloning and scratch removal.
- Makeover for portraits (blemish removal, tooth whitening, brighter eye whites, suntan and slimming)
  and Object Remover: outline something, choose a source and remove it seamlessly.
- Paintbrush, airbrush, eraser, flood fill and colour changer; create custom brushes from a selection
  or image, and use brush variance for natural strokes. Hold Ctrl while painting to pick a colour
  immediately with the dropper.
- Retouching brushes: lighten/darken, dodge, burn, smudge, push, soften, sharpen, emboss,
  saturation, hue and more.
- Art media: oil brush, palette knife, chalk, pastel, crayon, coloured pencil and marker, each with its own stroke.
- Warping with a brush (push, expand, contract, twist, smooth) and with a mesh.
- Pen with straight lines, Bézier curves and freehand lines; select, join, merge and break nodes,
  change node types and transform paths.
- Shapes (rectangle, ellipse, symmetric shapes, basic shapes and custom shapes).
- Editable text with formatting per word, gradients or patterns inside letters, text along a path
  and conversion of text to curves.
- An Objects menu for vector objects: selection, alignment, distribution, matching size, ordering,
  grouping and properties.
- Click something in the image with Pick to activate its layer immediately; drag, scale and rotate it directly.

**Materials**

- Colour, gradient (linear, rectangular, sunburst, radial; with angle, repeats and centre) and
  pattern (with angle and scale; including an open image or your own file).
- Works with flood fill, brushes, shapes and text; create custom gradients with the gradient editor.
- 45 gradients and 43 patterns included: from metal, neon and landscapes to wood, marble,
  fabrics and animal prints.

**Layers**

- 21 blend modes, opacity, layer groups, mask layers, adjustment layers and vector layers.
- Vector layers: lines and shapes stay editable while you work on the image (and in .ora files).
- Blend ranges: control where a layer is visible per channel, based on the layer itself and what lies beneath.
- Link sets, transparency locking and colour tagging for layers; quickly show or hide layers through Layers → View.
- Layer groups work as a whole: move, scale, rotate, mirror, align, distribute and apply adjustments
  and effects to every layer in the group at once.

**Adjustments and effects**

- 142 adjustments and effects with a zoomable, pannable Before/After preview, a preview on the image
  itself and presets. The preview is calculated at full resolution and exactly matches the final result.
- Browse effects with side-by-side previews, and quick photo corrections through Adjust → Photo Fix.
- Image: reduce colour depth, split and combine channels (RGB, HSL, CMYK), calculations between
  two images and picture frames.

**Files and safety**

- Open and save PNG, JPEG, TIFF, BMP, WebP, HEIC, AVIF, GIF (including transparency through GIF optimisation),
  OpenRaster (.ora, the open standard preserving layers and vectors) and .pspimage
  (opening existing files, with saving as an additional option).
- Photo data (EXIF, such as date and camera) and the color profile are kept, without the location if you like.
- PNG optimisation, image maps (HTML) and screen capture.
- Printing through a what-you-see-is-what-you-get print view: drag and resize the image on the paper (A3 to Legal,
  portrait or landscape), type position and size in mm or fill the paper; unlock the aspect ratio to set
  width and height independently. Centimeter rulers show where the image ends up while you drag. Borderless
  printing on printers that support it, or save as PDF.
- Batch processing (conversion and resizing, with progress and optionally moving the originals to the trash) and batch renaming.
- Undo and redo, with every step in the History palette (click a step to go straight to it);
  revert to the previous version.
- Autosave to a recovery folder at a configurable interval.

**Help**

- An extensive user manual in nine languages (F1), with a chapter for each tool, every menu command
  and every effect with all its settings. Numbered chapters, a clickable table of contents, search
  highlighting every match, and Contents, Previous and Next buttons; the window stays open alongside
  your work. Plus an overview of all keyboard shortcuts (Help menu).

## Installation

### Linux

Download the package for your distribution from the latest
[release](https://github.com/rene-timmermans/PixelPickle/releases/latest). Your package manager automatically
installs everything PixelPickle needs. Then open PixelPickle from the Graphics menu
or run `pixelpickle`.

| Distribution | Install | Uninstall |
|---|---|---|
| Arch, SteamOS, Manjaro, EndeavourOS | `sudo pacman -U pixelpickle-<version>-1-any.pkg.tar.zst` | `sudo pacman -R pixelpickle` |
| Debian 13 or newer, Ubuntu 26.04 | `sudo apt install ./pixelpickle_<version>-1_all.deb` | `sudo apt remove pixelpickle` |
| Ubuntu 24.04 LTS | Open `pixelpickle_<version>-2ubuntu24.04_amd64.deb` or `…_arm64.deb` with App Center | Through App Center, or `sudo apt remove pixelpickle` |
| Fedora | `sudo dnf install ./pixelpickle-<version>-1.*.noarch.rpm` | `sudo dnf remove pixelpickle` |

Opening and saving HEIC and AVIF (and opening JPEG XL) works when your system supports those formats; PixelPickle
only shows what is possible on yours. On Windows, Arch, Debian and Ubuntu 26.04 HEIC and AVIF are
included. On Fedora that goes for AVIF, and for HEIC when RPM Fusion is enabled (otherwise install
`libheif-freeworld` from there later). The package for Ubuntu 24.04 does not support these formats.

Every package is automatically built, installed and tested on its distribution for each release.

#### Ubuntu 24.04 LTS (including a virtual machine on a Mac)

Download the package with **ubuntu24.04** in its name. Choose **arm64** for an Ubuntu
ARM virtual machine on a Mac with Apple Silicon (M1/M2/M3/M4 or newer), and
**amd64** for an Ubuntu Intel/AMD virtual machine. The Ubuntu architecture determines
the choice, even when using emulation.

Open the downloaded file (if necessary, right-click → Open With → App Center),
click **Install** and enter your Ubuntu password. Then open PixelPickle from the
applications menu. Internet access is needed for the standard Ubuntu dependencies.
You do not need to configure Python, pip or an extra package repository yourself.

This package includes Qt/PySide6 in its own directory. Ubuntu 24.04 does not provide the PySide6
packages needed by the regular `…_all.deb`. Use the special package on 24.04;
it replaces an earlier PixelPickle installation if necessary.

For troubleshooting: if the old package was partially installed with `dpkg -i` and APT
already reports broken dependencies, repair it with
`sudo apt --fix-broken install ./pixelpickle_<version>-2ubuntu24.04_<architecture>.deb`.
The new package replaces the old one and repairs the package state.

For package builders: run `bash tools/build_ubuntu2404_deb.sh` on Ubuntu 24.04
with `python3-pip` and `ca-certificates`. The release workflow builds and tests both architectures
on Ubuntu 24.04, including startup with an X11 display. The bundled Qt version is pinned in
`packaging/ubuntu24.04/requirements.txt`; rebuild when updating Qt.

### Windows 10 and 11

Download `pixelpickle-<version>-windows-x64-setup.exe` and run it. No administrator rights are needed:
by default PixelPickle is installed for your account only, in `%LOCALAPPDATA%\Programs\PixelPickle`; the first
page also offers installing for all users. PixelPickle then appears in the Start menu and under **Open with**
for images. Uninstall it through **Settings → Apps**.

Prefer not to install? Extract `pixelpickle-<version>-windows-x64.zip` and run `PixelPickle.exe`.

The program is not digitally signed (yet), so Windows SmartScreen may warn on first launch; choose
**More info → Run anyway**. Settings are stored in the registry under `HKEY_CURRENT_USER\Software\PixelPickle`;
your own brushes, shapes and recovery copies in `%LOCALAPPDATA%\PixelPickle`.

For package builders: `tools\build_windows.ps1` builds the program, the zip and the installer on Windows with
Python 3.13 and Inno Setup 6. The release workflow installs the installer as a regular user, starts PixelPickle
(`--selftest`) and uninstalls it again. The bundled versions are pinned in `packaging/windows/requirements.txt`.

## Language

PixelPickle is available in English, Dutch, German, French, Spanish, Italian, Russian, Chinese and
Arabic (right to left). The language on first launch is English. Choose another language through
**File → Preferences → General Program Preferences**; the user manual is available in every language.

## What's new

**[1.13.4](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.4)** Paper types and print quality now have readable names when printing, in the chosen language where
possible and straight from the printer.

**[1.13.3](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.3)** PixelPickle now warns before layers, animations or extra pages get lost when saving, closing or using Batch
Process. The Pen, the airbrush, the Clone Brush and undo also work better in a number of places.

**[1.13.2](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.2)** Security update, recommended for everyone. It also closes several ways in which work could get lost, makes
effect presets work in every language and needs less memory for large photos.

**[1.13.1](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.1)** On Debian and Ubuntu, support for HEIC and AVIF now always comes along with the package. If your system still
cannot open such a file, PixelPickle tells you which package is missing.

**[1.13.0](https://github.com/rene-timmermans/PixelPickle/releases/tag/v1.13.0)** Open and save HEIC and AVIF like any other format, also in Batch Process, and open JPEG XL. Photo data (EXIF)
and the color profile are kept, without the location if you like. Batch Process shows its progress per file and can
move the originals to the trash.

All versions are listed under [releases](https://github.com/rene-timmermans/PixelPickle/releases).

## License

PixelPickle is free software under the [GNU General Public License v3.0 or later](LICENSE).

---

[Explore all apps and downloads on OddWare](https://oddware.homelinux.com/)
