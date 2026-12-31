"""
Builds the game's fonts (assets/fonts) from the free originals. Only needed to change the fonts.

    python tools/make_fonts.py Archivo[wdth,wght].ttf LibreFranklin[wght].ttf Inter[opsz,wght].ttf

They come from github.com/google/fonts (ofl/archivo, ofl/librefranklin, ofl/inter, SIL Open Font License); needs
`pip install fonttools`. Gridiron Text is Archivo for reading, Gridiron Display the same design set wider
for titles. The digits are Libre Franklin's (a plain closed 4), equal-width so columns
line up; arrows and stars Archivo lacks come from Inter; lines are as tall as they were with Inter so no screen moves.
"""
import os
import sys

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
SYMBOLS = "▲►▼◄◆●★☆"
LINE_HEIGHT = 1.21
FONTS = (("Gridiron Text", "Regular", 400, 100), ("Gridiron Text", "Bold", 650, 100),
         ("Gridiron Display", "Regular", 500, 112), ("Gridiron Display", "Bold", 800, 112))


def equal_width_digits(font):
    gsub = font["GSUB"].table
    lookups = {i for r in gsub.FeatureList.FeatureRecord if r.FeatureTag == "tnum"
               for i in r.Feature.LookupListIndex}
    swap = {}
    for i in lookups:
        for sub in gsub.LookupList.Lookup[i].SubTable:
            swap.update(getattr(getattr(sub, "ExtSubTable", sub), "mapping", {}))
    for table in font["cmap"].tables:
        for digit in map(ord, "0123456789"):
            if table.cmap.get(digit) in swap:
                table.cmap[digit] = swap[table.cmap[digit]]


def outline(source, name, across, up, shift=0):
    """One glyph of another font, scaled to fit this one."""
    glyphs = source.getGlyphSet()
    shape = DecomposingRecordingPen(glyphs)
    glyphs[name].draw(shape)
    pen = TTGlyphPen(None)
    shape.replay(TransformPen(pen, (across, 0, 0, up, shift, 0)))
    return pen.glyph(), glyphs[name].width


def swap_digits(font, source):
    """Put the other font's digits in, as tall and as wide as the ones they replace."""
    equal_width_digits(source)
    ours, theirs = font.getBestCmap(), source.getBestCmap()
    up = font["glyf"][ours[ord("1")]].yMax / source["glyf"][theirs[ord("1")]].yMax
    for digit in map(ord, "0123456789"):
        room = font["hmtx"][ours[digit]][0]
        across = min(up * 1.08, room / source["hmtx"][theirs[digit]][0])
        glyph, width = outline(source, theirs[digit], across, up,
                               (room - across * source["hmtx"][theirs[digit]][0]) / 2)
        font["glyf"][ours[digit]] = glyph
        glyph.recalcBounds(font["glyf"])
        font["hmtx"][ours[digit]] = (room, glyph.xMin)


def add_symbols(font, source):
    scale = font["head"].unitsPerEm / source["head"].unitsPerEm
    names = source.getBestCmap()
    for ch in SYMBOLS:
        glyph, width = outline(source, names[ord(ch)], scale, scale)
        name = f"uni{ord(ch):04X}"
        font["glyf"][name] = glyph
        glyph.recalcBounds(font["glyf"])
        font["hmtx"][name] = (round(width * scale), glyph.xMin)
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[ord(ch)] = name


def set_line_height(font):
    hhea, os2, em = font["hhea"], font["OS/2"], font["head"].unitsPerEm
    extra = LINE_HEIGHT * em - (hhea.ascent - hhea.descent)
    up, down = round(hhea.ascent + extra / 2), round(-hhea.descent + extra / 2)
    hhea.ascent = os2.sTypoAscender = os2.usWinAscent = up
    hhea.descent = os2.sTypoDescender = -down
    os2.usWinDescent = down
    hhea.lineGap = os2.sTypoLineGap = 0


def set_names(font, family, style):
    full = family.replace(" ", "") + "-" + style
    names = font["name"]
    names.names = [n for n in names.names if n.nameID in (0, 13, 14)]
    for name_id, text in ((1, family), (2, style), (3, full), (4, f"{family} {style}"), (6, full)):
        names.setName(text, name_id, 3, 1, 0x409)
        names.setName(text, name_id, 1, 0, 0)
    bold = style == "Bold"
    font["OS/2"].usWeightClass = 700 if bold else 400
    font["OS/2"].usWidthClass = 5
    font["OS/2"].fsSelection = 0x20 if bold else 0x40
    font["head"].macStyle = 1 if bold else 0
    if "STAT" in font:
        del font["STAT"]


def main(archivo, franklin, inter):
    for family, style, weight, width in FONTS:
        font = instantiateVariableFont(TTFont(archivo), {"wght": weight, "wdth": width})
        source = instantiateVariableFont(TTFont(inter), {"wght": 700 if style == "Bold" else 400, "opsz": 14})
        equal_width_digits(font)
        digits = instantiateVariableFont(TTFont(franklin), {"wght": weight})
        swap_digits(font, digits)
        add_symbols(font, source)
        set_line_height(font)
        set_names(font, family, style)
        path = os.path.join(OUT, f"{family.replace(' ', '')}-{style}.ttf")
        font.save(path)
        print(path, os.path.getsize(path))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
