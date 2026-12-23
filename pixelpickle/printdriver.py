"""Read the selected CUPS queue's media and quality choices in a separate process.

CUPS may contact a remote server. The print dialog can cancel this lookup without
blocking the UI. Only option discovery happens here; Qt submits the print job.
"""
import http.client
import json
import locale
import os
import re
import sys
import threading

# Standard IPP paper names, as media_key() writes them; printsettings.paper_label() translates them.
STANDARD_MEDIA = {"auto", "stationery", "photographic", "photographicglossy", "photographicmatte",
                  "photographicsemigloss", "photographicsatin", "envelope"}


def option_kind(key):
    key = key.lower()
    if "mediatype" in key or key == "media-type" or "papertype" in key:
        return "media-type"
    if "resolution" in key:
        return "printer-resolution"
    if "quality" in key or key == "outputmode":
        return "print-quality"
    return None


def ipp_value(key, value):
    if key == "printer-resolution":
        if not isinstance(value, (tuple, list)) or len(value) != 3:
            return None
        x, y, unit = value
        if unit not in (3, 4) or x <= 0 or y <= 0:
            return None
        size = str(x) if x == y else f"{x}x{y}"
        return size + ("dpi" if unit == 3 else "dpcm")
    return str(value) if value is not None else None


def media_key(name):
    """CUPS spells the IPP name photographic-glossy as PhotographicGlossy in a generated PPD."""
    return name.lower().replace("-", "").replace(" ", "")


def ppd_media_names(text):
    """The English paper names that CUPS puts in the PPD of a driverless queue."""
    return {media_key(value): name.strip() for value, name in
            re.findall(r"^\*en(?:_US)?\.MediaType ([^/:\n]+)/([^:\n]+):", text, re.M) if name.strip()}


def strings_uri(text, lang):
    """The printer's own list of names in the UI language, if it has one."""
    uris = {code.lower().replace("_", "-"): uri for code, uri in
            re.findall(r'^\*cupsStringsURI ([\w-]+): "(https?://[^"\s]+)"', text, re.M)}
    for code in (lang, {"zh": "zh-cn", "en": "en-us"}.get(lang)):
        if code in uris:
            return uris[code]
    return next((uri for code, uri in uris.items() if code.startswith(lang + "-")), None)


def strings_media_names(text):
    return {media_key(value): re.sub(r"\\(.)", r"\1", name).strip() for value, name in
            re.findall(r'^\s*"media-type\.([^"]+)"\s*=\s*"((?:[^"\\]|\\.)+)"', text, re.M)}


def fetch_strings(uri, seconds=2):
    """Read a small text file from the printer. A slow printer must not cost the other options."""
    result = []

    def read():
        import urllib.request
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(uri, timeout=seconds) as reply:
                result.append(reply.read(256 * 1024).decode("utf-8-sig", "replace"))
        except (OSError, ValueError, http.client.HTTPException):
            pass

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    thread.join(seconds)
    return result[0] if result else ""


def name_media(options, ppd_text, lang):
    """Replace bare codes such as Com.canon.mtglossy by the name of the paper."""
    def is_code(key, text, value):
        return option_kind(key) == "media-type" and text == value

    if not any(is_code(key, *choice) for key, _, choices, _ in options for choice in choices):
        return options
    names = ppd_media_names(ppd_text)
    uri = strings_uri(ppd_text, lang)
    if uri:
        names.update(strings_media_names(fetch_strings(uri)))
    # The print dialog translates the standard names itself.
    return [(key, label, [(names.get(media_key(value), text)
                           if is_code(key, text, value) and media_key(value) not in STANDARD_MEDIA else text, value)
                          for text, value in choices], default)
            for key, label, choices, default in options]


def ppd_options(ppd):
    """Retain the driver's option keywords and values, including combined media/quality modes."""
    options = []
    groups = list(ppd.optionGroups)
    for group in groups:
        groups.extend(group.subgroups)
        for option in group.options:
            key = option.keyword.lower()
            kind = option_kind(key)
            if not kind:
                continue
            choices = [(c["text"], c["choice"]) for c in option.choices if c["choice"] != "Custom"]
            if choices:
                options.append((option.keyword, option.text, choices, option.defchoice))
    return options


def queue_options(name, lang="en"):
    import cups
    connection = cups.Connection()
    queue = name.split("/", 1)[0]
    options = []
    try:
        path = connection.getPPD(queue)
    except (AttributeError, cups.IPPError, cups.HTTPError, RuntimeError):
        pass  # A driverless queue can expose IPP attributes without providing a PPD.
    else:
        try:
            ppd = cups.PPD(path)
            ppd.localize()
            options = ppd_options(ppd)
            with open(path, encoding="utf-8", errors="replace") as file:
                options = name_media(options, file.read(), lang)
        except (OSError, RuntimeError, ValueError):
            pass
        finally:
            os.unlink(path)
    # Some queues have a media PPD option but advertise print quality only through IPP.
    kinds = {option_kind(key) for key, _, _, _ in options}
    keys = [k for k in ("media-type", "print-quality", "printer-resolution") if k not in kinds]
    if not keys:
        return options
    try:
        attrs = connection.getPrinterAttributes(queue, requested_attributes=[
            k + suffix for k in keys for suffix in ("-supported", "-default")])
    except (cups.IPPError, cups.HTTPError, RuntimeError):
        return options
    for key in keys:
        values = attrs.get(key + "-supported", [])
        if not isinstance(values, list):
            values = [values]
        choices = []
        for raw in values:
            value = ipp_value(key, raw)
            if value and (value, value) not in choices:
                choices.append((value, value))
        if choices:
            options.append((key, key, choices, ipp_value(key, attrs.get(key + "-default"))))
    return options


if __name__ == "__main__":
    # Use driver translations in the UI language when that locale is installed.
    lang = sys.argv[2]
    region = {"en": "US", "zh": "CN", "ar": "EG"}.get(lang, lang.upper())
    try:
        lang_locale = locale.setlocale(locale.LC_ALL, f"{lang}_{region}.UTF-8")
    except locale.Error:
        pass
    else:
        os.environ["LC_ALL"] = lang_locale
    print(json.dumps(queue_options(sys.argv[1], lang)))
