"""Read the selected CUPS queue's media and quality choices in a separate process.

CUPS may contact a remote server. The print dialog can cancel this lookup without
blocking the UI. Only option discovery happens here; Qt submits the print job.
"""
import json
import locale
import os
import sys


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


def queue_options(name):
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
        except (RuntimeError, ValueError):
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
    print(json.dumps(queue_options(sys.argv[1])))
