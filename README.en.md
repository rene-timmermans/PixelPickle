# PixelPickle

[Nederlands](README.md) · **English**

<img src="pixelpickle/data/icons/pixelpickle-256.png" width="64" alt="PixelPickle icon">

A photo editor for Linux and Windows with a clear, familiar tool layout. Menus,
tools and keyboard shortcuts have fixed, logical places, so you can get started
without having to search.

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
- Link sets, transparency locking and colour tagging for layers; quickly show or hide layers through Layers > View.
- Layer groups work as a whole: move, scale, rotate, mirror, align, distribute and apply adjustments
  and effects to every layer in the group at once.

**Adjustments and effects**

- 142 adjustments and effects with a zoomable, pannable Before/After preview, a preview on the image
  itself and presets. The preview is calculated at full resolution and exactly matches the final result.
- Browse effects with side-by-side previews, and quick photo corrections through Adjust > Photo Fix.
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

### Ubuntu 24.04 LTS (including a virtual machine on a Mac)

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
for images. Uninstall it through **Settings > Apps**.

Prefer not to install? Extract `pixelpickle-<version>-windows-x64.zip` and run `PixelPickle.exe`.

The program is not digitally signed (yet), so Windows SmartScreen may warn on first launch; choose
**More info > Run anyway**. Settings are stored in the registry under `HKEY_CURRENT_USER\Software\PixelPickle`;
your own brushes, shapes and recovery copies in `%LOCALAPPDATA%\PixelPickle`.

For package builders: `tools\build_windows.ps1` builds the program, the zip and the installer on Windows with
Python 3.13 and Inno Setup 6. The release workflow installs the installer as a regular user, starts PixelPickle
(`--selftest`) and uninstalls it again. The bundled versions are pinned in `packaging/windows/requirements.txt`.

## Language

PixelPickle is available in English, Dutch, German, French, Spanish, Italian, Russian, Chinese and
Arabic (right to left). The language on first launch is English. Choose another language through
**File > Preferences > General Program Preferences**; the user manual is available in every language.

## What's new

**1.13.3** PixelPickle now warns before layers, animations or extra pages get lost when saving, closing or using Batch
Process. The Pen, the airbrush, the Clone Brush and undo also work better in a number of places.

**1.13.2** Security update, recommended for everyone. It also closes several ways in which work could get lost, makes
effect presets work in every language and needs less memory for large photos.

**1.13.1** On Debian and Ubuntu, support for HEIC and AVIF now always comes along with the package. If your system still
cannot open such a file, PixelPickle tells you which package is missing.

**1.13.0** Open and save HEIC and AVIF like any other format, also in Batch Process, and open JPEG XL. Photo data (EXIF)
and the color profile are kept, without the location if you like. Batch Process shows its progress per file and can
move the originals to the trash.

**1.12.2** The windows for opening, saving and exporting files now show their title and file types in the chosen
language. The same goes for choosing a folder and for Batch Process.

**1.12.1** Open and Batch Process now show HEIC and HEIF photos by default under All images, and you can drag them
onto the window as well. This works on systems that can read HEIC.

**1.12.0** The print preview has centimeter rulers above and to the left of the sheet. While you drag or resize,
the edges of the image light up on them in the accent color, so you see right away where it ends up. Digital
Camera Noise Removal and One Step Noise Removal compute almost three times as fast, and blurring is a quarter
faster in every effect and brush that uses it.

**1.11.1** Paste a larger image as a new layer and all of it is kept: Pick shows the full box with every corner
handle, also beyond the canvas, so you can scale and move it right away. Smart Photo Fix and One Step Photo Fix
compute many times faster, also with Preview on image. The print preview picks up the current size after cropping
or resizing. Click an object with Move and its layer becomes active right away, just like with Pick; this also
works from the background layer.

**1.11.0** Faster, leaner work with layers. Undo keeps only what changed in each step, so even large photos
with many layers stay light, and the history keeps to a fixed memory limit. Layers are only computed where they
have content, so blend modes such as Hue, Color and Luminosity, masks and layer groups refresh many times faster.
Pick and Move always work from the original pixels of the layer: scale in steps without softening the image, and
whatever you move past the canvas edge comes back in full when you bring it back in.

**1.10.0** The print preview now includes **Advanced settings**. On Linux, choose from the paper types,
quality settings and resolutions offered by your printer. On Windows, you can open the printer properties
when printing. The sheet previews grayscale, brightness, contrast and saturation for both print and PDF.

**1.9.1** More precise work: points only snap to the grid while the grid is visible. Before, snap to grid could be
on while the grid was hidden, so selections and other tools jumped to lines you could not see. The grid now applies
to all images and is remembered. Hold Alt to place a point without snapping.

**1.9.0** Printing in a window where what you see is what you get: drag and resize the image on the paper, type
the position and size in mm or fill the paper. Unlock the aspect ratio to set width and height independently.
Choose paper from A3 to Legal, portrait or landscape, borderless printing on printers that support it, or save as
PDF. Print and the old Print Preview are now one. With documents in tabs, closing an image no longer shows the
next one as a loose window.

**1.8.2** The menu entry and the package descriptions are in English, with a Dutch translation in the menu. The
Windows files now have lowercase names, like the other packages.

**1.8.1** Less memory use during long sessions: closed windows (such as effect windows with their preview) and the
options of previously chosen tools stayed in memory until exit.

**1.8.0** PixelPickle is now also available for Windows 10 and 11: an installer that needs no administrator rights,
and a zip to use without installing. Among other things, the default font on Windows is now a real outline font, so
text, text to curves and patterns in text work properly. The pickle in About PixelPickle has its eyes, eyebrows and
mouth back; they disappeared on a light theme.

**1.7.2** Selections > From Vector Object now also works on vector objects with a stroke; previously nothing happened.

**1.7.1** The exact preview in effect dialogs works on every Python version, including Fedora with Python 3.15.
Every release now passes the full test suite on Arch and Fedora before packages are published.

**1.7.0** Drag and drop: drag images from your file manager, a screenshot or a browser into the window
to open them immediately. Hold Ctrl when dropping over an open image to add the image as a new layer,
centred exactly where you drop it.

**1.6.0** A calmer standard toolbar with icons only and a new Full Screen Edit button.
Photo Fix is now a submenu at the top of Adjust; View has separate submenus with checkmarks for toolbars and palettes.

**1.5.0** Preview on Image shows the true colours, even while an effect dialog is open. The After preview
in effect dialogs is calculated at full resolution and therefore matches the final result,
and the image always follows the latest settings.

**1.4.3** The Undo and Redo buttons indicate whether a step backwards or forwards is available.

**1.4.2** Colour swatches in effect dialogs (such as Buttonize) show the chosen colour uniformly and exactly,
and the colour picker always opens in your theme's familiar colours.

**1.4.1** The user manual is a separate window: it can sit behind the main window, has its own taskbar entry
and closes with PixelPickle.

**1.4.0** Renewed user manual (F1): numbered chapters with a clickable table of contents, a search bar
highlighting every match and Contents, Previous and Next buttons. The window can stay open alongside your work.

**1.3.2** Clicking a step in the History palette is now immediate, even with large images and many steps.

**1.3.1** Mirroring and flipping a layer group operates on the whole group, in place. In the Layers palette,
the eye and expand arrow are now always visible on the selected row too, in any theme.

**1.3.0** Adjustments and effects work on layer groups: when a group is active, each raster layer in it is
processed and the preview shows the whole group. Choosing another layer in the Layers palette immediately
moves the Pick tool's frame to that layer.

**1.2.0** The Pick tool works on layer groups: moving, scaling and rotating affect the whole group as one.
Align, Distribute and Make Same Size also work on layers in a group. Clicking something on another layer
with Pick immediately activates that layer so you can drag it directly.

**1.1.0** Hold Ctrl with the paintbrush, Color Replacer and Change to Target tools to pick a colour
immediately with the dropper. Mirroring without a selection mirrors a layer in place. Change to Target
does not become stronger when passing over the same spot twice. Selections one pixel wide or high always
work. Also: a slider for layer opacity, narrower tabs above the colour picker and the pickle in the About dialog.

**1.0.4** The right-hand column with Materials and Layers can be resized much narrower.

**1.0.3** Colour swatches in the Materials palette align exactly with the colour spectrum beside them.

**1.0.2** A neater Materials palette: the buttons below the colour swatches sit together, and the palette can be narrower.

**1.0.1** Each tool has its own letter shortcut, and Ctrl+F4 and Ctrl+W are available. General Program
Preferences now includes Transparency and Shading (the checkerboard behind transparent areas and crop
shading) and Fonts, which downloads and installs the Microsoft core fonts with one click.
Large images have scrollbars around them.

**1.0.0** Complete: all tools and menu commands are available. New features include formatting per word,
gradients and patterns in text, text along a path and text to curves; the Objects menu for vector objects;
extended pen editing; alpha channels; the complete Selections menu (including colour range, floating and
Edit Selection); rulers, guides and snapping; Histogram, Overview and Brush Variance palettes; Effects
and Photo toolbars; colour depth reduction, splitting and combining channels, calculations and picture
frames; custom brushes, shapes, frames and gradients; printing, screen capture, batch processing
and familiar context menus.

**0.10.0** All tools are available: Makeover (blemish removal, tooth whitening, brighter eye whites,
suntan and slimming), Object Remover, Marker and Palette Knife. Color Changer changes similar colours
while preserving shading. Options bar input fields have sliders, arrow keys accelerate when held,
mirroring with a selection happens in place, and the Warp Brush tapers smoothly towards its edge.

**0.9.0** Nine languages (English, Dutch, German, French, Spanish, Italian, Russian, Chinese, Arabic) and
an extensive manual covering every tool, menu and effect. Move selections with the arrow keys,
a cloning source circle, .ora as the default format and improved blur and grain effects.

**0.8.0** Renewed options bar: the same height and neatly aligned for every tool, with a large icon
instead of the name at the front, smaller checkboxes in the same font as the labels and a narrower bar.

**0.7.0** Vector layers: pen lines and shapes stay editable while you work on the image.
Return to them later with the Pen in Edit mode to adjust nodes, colour and stroke.

**0.6.1** Renewed Pen: lines and polylines, point-to-point Bézier curves, freehand drawing and node editing,
with line styles, joins and mitres. The line stays editable until Apply.

**0.6.0** Nine new tools: Perspective Correction, Scratch Remover, Warp Brush, Mesh Warp and the art media
Oil Brush, Chalk, Pastel, Crayon and Colored Pencil. Retouching brushes such as Sharpen and Emboss now
work once per stroke, with a Continuous option to build up the effect.

**0.5.5** The image scrolls near the edge during point-to-point selection and stays still with brushes
and other tools. A neater colour palette and a checkmark for Tool Options.

**0.5.4** Removing from or adding to a selection with Remove or Add mode also works when clicking inside the existing selection.

**0.5.3** 45 gradients and 43 patterns, available directly in the application.

**0.5.2** A new application description in packages and the menu.

**0.5.1** The effect dialog indicates when it applies to a selection, and the preview shows that exact area.

**0.5.0** Mostly cosmetic: custom line icons in the theme accent colour for all toolbars, palettes and
mouse cursors, and a neatly aligned options bar. New: blend ranges in Layer Properties.

**0.4.0** Cropping with an adjustable frame, gradients and patterns as materials, autosave, a user manual
and a new About dialog. The last-used tool is ready immediately when opening an image.

**0.3** English as a second language, packages for Debian, Ubuntu and Fedora, a dedicated application icon,
zooming and panning in the effect preview, and automatic scrolling near the edge during selection.

**0.2** A dedicated mouse cursor for each tool; free software under the GPL.

**0.1** First version: menus, tools, layers and effects.

## License

PixelPickle is free software under the [GNU General Public License v3.0 or later](LICENSE).
