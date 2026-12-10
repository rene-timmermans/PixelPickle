"""Tools, laid out compatibly with the Paint Shop Pro XI toolbar (see psplayout.py).

Each module holds one group of tools; this package registers them and re-exports the names
the rest of the application uses."""
from .base import DEFAULT_OPTS, PlaceholderTool, SliderDoubleSpinBox, SliderSpinBox, recorded_keys
from .view import DropperTool, PanTool, ZoomTool
from .move import LayerMover, MoveTool, PickTool
from .selection import LassoTool, SelectionBase, SelectTool, WandTool
from .paint import AirbrushTool, EraserTool, PaintBrushTool
from .warp import MeshWarpTool, WarpBrushTool
from .artmedia import (ChalkTool, ColoredPencilTool, CrayonTool, MarkerTool, OilBrushTool, PaletteKnifeTool,
                       PastelTool)
from .retouch import (BackgroundEraserTool, BurnTool, ChangeToTargetTool, CloneTool, ColorReplacerTool,
                      DodgeTool, EmbossTool, HueTool, LightenDarkenTool, PushTool, SaturationTool,
                      ScratchRemoverTool, SharpenTool, SmudgeTool, SoftenTool)
from .fill import ColorChangerTool, FillTool
from .photo import MakeoverTool, ObjectRemoverTool, RedEyeTool
from .geometry import CropTool, PerspectiveTool, StraightenTool
from .shapes import EllipseTool, PresetShapeTool, RectangleTool, SymmetricShapeTool
from .pen import PenTool
from .text import TextTool

__all__ = [
    "AirbrushTool", "BackgroundEraserTool", "BurnTool", "ChalkTool", "ChangeToTargetTool", "CloneTool",
    "ColorChangerTool", "ColorReplacerTool", "ColoredPencilTool", "CrayonTool", "CropTool", "DEFAULT_OPTS",
    "DodgeTool", "DropperTool", "EllipseTool", "EmbossTool", "EraserTool", "FillTool", "HueTool",
    "IMPLEMENTED", "LassoTool", "LayerMover", "LightenDarkenTool", "MakeoverTool", "MarkerTool",
    "MeshWarpTool", "MoveTool", "ObjectRemoverTool", "OilBrushTool", "PLACEHOLDER_GLYPHS", "PaintBrushTool",
    "PaletteKnifeTool", "PanTool", "PastelTool", "PenTool", "PerspectiveTool", "PickTool", "PlaceholderTool",
    "PresetShapeTool", "PushTool", "RectangleTool", "RedEyeTool", "SaturationTool", "ScratchRemoverTool",
    "SelectTool", "SelectionBase", "SharpenTool", "SliderDoubleSpinBox", "SliderSpinBox", "SmudgeTool", "SoftenTool",
    "StraightenTool", "SymmetricShapeTool", "TextTool", "WandTool", "WarpBrushTool", "ZoomTool",
    "create_tools", "recorded_keys",
]


IMPLEMENTED = [PanTool, ZoomTool, PickTool, MoveTool, SelectTool, LassoTool, WandTool, DropperTool,
               CropTool, StraightenTool, PerspectiveTool, RedEyeTool, MakeoverTool, CloneTool, ScratchRemoverTool,
               ObjectRemoverTool, PaintBrushTool, AirbrushTool, OilBrushTool, MarkerTool, PaletteKnifeTool, ChalkTool, PastelTool, CrayonTool, ColoredPencilTool, WarpBrushTool, MeshWarpTool,
               LightenDarkenTool, DodgeTool, BurnTool, SmudgeTool, PushTool, SoftenTool, SharpenTool,
               EmbossTool, SaturationTool, HueTool, ChangeToTargetTool, ColorReplacerTool, EraserTool,
               BackgroundEraserTool, FillTool, ColorChangerTool, TextTool, PresetShapeTool, RectangleTool,
               EllipseTool, SymmetricShapeTool, PenTool]

PLACEHOLDER_GLYPHS = {0xd0e0: "🌸", 0xd138: "☝", 0xd139: "⌫"}


def create_tools(main):
    tools = {cls.cid: cls(main) for cls in IMPLEMENTED}
    for cid, glyph in PLACEHOLDER_GLYPHS.items():
        tools[cid] = PlaceholderTool(main, cid, glyph)
    return tools
