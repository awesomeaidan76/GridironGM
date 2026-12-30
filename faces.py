"""
faces.py — a drawn face for every person, worked out from who they are. No UI code and nothing saved:
the same player always gets the same face, he ages, and his jersey follows his club.

The art in assets/faces is from facesjs (Apache License 2.0, see the README there). `svg()` returns the
picture as SVG text; ui_art.py turns it into pixels.
"""
import functools
import json
import os
import random
import zlib

PARTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "faces", "parts.json")
# (skin tones, hair colors, share of players)
LOOKS = [(("#5c3937", "#74453d", "#ad6453"), ("#272421", "#1c1008"), 50),
         (("#f2d6cb", "#ddb7a0"), ("#272421", "#3d2314", "#5a3825", "#2c1608", "#cc9966", "#b55239", "#d7bf91"), 30),
         (("#bb876f", "#aa816f", "#a67358"), ("#272421", "#1c1008"), 14),
         (("#fedac7", "#f0c5a3", "#eab687"), ("#272421", "#0f0902"), 6)]
GRAY = ("#8b8783", "#a9a5a1", "#c9c6c2")
# feature, where it goes (None = drawn in place), stretched with the width of the face
ORDER = [("hairBg", [None], True), ("body", [None], False), ("jersey", [None], False),
         ("ear", [(55, 325), (345, 325)], True), ("head", [None], True), ("eyeLine", [None], False),
         ("smileLine", [(150, 435), (250, 435)], False), ("miscLine", [None], False), ("facialHair", [None], True),
         ("eye", [(140, 310), (260, 310)], False), ("eyebrow", [(140, 270), (260, 270)], False),
         ("mouth", [(200, 440)], False), ("nose", [(200, 370)], False), ("hair", [None], True),
         ("glasses", [None], True), ("accessories", [None], True)]
VIEW = "-50 85 500 500"           # the square of the picture that is shown: hair to shoulders


@functools.lru_cache(maxsize=1)
def parts():
    with open(PARTS_FILE, encoding="utf-8") as f:
        return json.load(f)


def features(seed, age=25, bulk=0.5, coach=False):
    """What this person looks like: {feature: (name, size, angle, flipped)} plus colors. `bulk` is 0 to 1."""
    rng = random.Random(zlib.crc32(str(seed).encode("utf-8")))
    art = parts()

    def pick(kind, chance=1.0):
        name, roll = rng.choice(sorted(art[kind])), rng.random()     # always two draws, so nothing shifts
        return name if roll < chance else None
    skins, hairs, _ = rng.choices(LOOKS, [share for _, _, share in LOOKS])[0]
    skin, hair, gray = rng.choice(skins), rng.choice(hairs), rng.choice(GRAY)
    gray_at, bald_at = rng.gauss(52, 6), rng.gauss(58, 14)
    out = {"skin": skin, "hair_color": gray if age >= gray_at else hair,
           "shave": rng.uniform(0.05, 0.2) if rng.random() < 0.3 else 0,
           "fatness": min(1.0, max(0.0, bulk + rng.uniform(-0.2, 0.2)))}
    look = {"hairBg": (pick("hairBg", 0.06), 1, 0, False), "body": (pick("body"), rng.uniform(0.95, 1.05), 0, False),
            "jersey": (pick("jersey"), 1, 0, False), "ear": (pick("ear"), rng.uniform(0.6, 1.3), 0, False),
            "head": (pick("head"), 1, 0, False), "eyeLine": (pick("eyeLine", 0.6 if age < 32 else 0.95), 1, 0, False),
            "smileLine": (pick("smileLine", 0.6 if age < 32 else 0.95), rng.uniform(0.4, 1.7), 0, False),
            "miscLine": (pick("miscLine", 0.25 if age < 32 else 0.5), 1, 0, False),
            "facialHair": (pick("facialHair", 0.55), 1, 0, False),
            "eye": (pick("eye"), 1, rng.randint(-8, 12), False),
            "eyebrow": (pick("eyebrow"), 1, rng.randint(-12, 16), False),
            "mouth": (pick("mouth"), 1, 0, rng.random() < 0.5),
            "nose": (pick("nose"), rng.uniform(0.6, 1.15), 0, rng.random() < 0.5),
            "hair": (pick("hair"), 1, 0, rng.random() < 0.5),
            "glasses": (pick("glasses", 0.3 if coach else 0.03), 1, 0, False),
            "accessories": (pick("accessories", 0 if coach else 0.18), 1, 0, False)}
    if age >= bald_at:
        look["hair"] = ("short-bald", 1, 0, False)
        look["hairBg"] = (None, 1, 0, False)
    out["look"] = look
    return out


def svg(seed, colors=("#4b5563", "#cbd5e1"), age=25, bulk=0.5, coach=False):
    """The face as SVG text, in a jersey of these colors."""
    f = features(seed, age, bulk, coach)
    art = parts()
    swap = {"$[skinColor]": f["skin"], "$[hairColor]": f["hair_color"], "$[primary]": colors[0],
            "$[secondary]": colors[1], "$[accent]": colors[1],
            # Qt's SVG has no rgba(): the shadow of a shaved beard is black with an opacity
            'fill="$[faceShave]"': f'fill="#000" fill-opacity="{f["shave"]:.2f}"',
            'fill="$[headShave]"': f'fill="#000" fill-opacity="{f["shave"]:.2f}"'}
    wide = 0.8 + 0.2 * f["fatness"]
    out = []
    for kind, places, stretch in ORDER:
        name, size, angle, flip = f["look"][kind]
        if name is None or name not in art[kind]:
            continue
        shape, (x0, y0, x1, y1) = art[kind][name]
        for key, value in swap.items():
            shape = shape.replace(key, value)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for i, place in enumerate(places):
            moves = []
            if place is not None:
                ax = (x1 if flip else x0) if name == "nose4" else cx
                moves.append(f"translate({place[0] - ax:.2f} {place[1] - cy:.2f})")
            if angle:
                moves.append(f"rotate({angle if i == 0 else -angle} {cx:.2f} {cy:.2f})")
            sx, sy = (size, 1) if kind == "body" else (-size if flip or i == 1 else size, size)
            if stretch and place is None:
                sx *= wide
            if (sx, sy) != (1, 1):
                moves.append(f"translate({cx:.2f} {cy:.2f}) scale({sx:.3f} {sy:.3f}) translate({-cx:.2f} {-cy:.2f})")
            if stretch and place is not None:              # ears follow the edge of a narrower head
                moves.insert(0, f"translate({(31 if i == 0 else -31) * (1 - f['fatness']):.2f} 0)")
            out.append(f'<g transform="{" ".join(moves)}">{shape}</g>' if moves else f"<g>{shape}</g>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" version="1.2" '
            f'baseProfile="tiny" viewBox="{VIEW}">{"".join(out)}</svg>')


def seed_of(person):
    """Players are told apart by id, coaches by name."""
    return f"{getattr(person, 'id', '')}|{person.name}"


def bulk_of(person):
    """How heavily built he is, 0 (a slight receiver) to 1 (a nose tackle)."""
    height, weight = getattr(person, "height", 0), getattr(person, "weight", 0)
    if not height or not weight:
        return 0.55
    return min(1.0, max(0.0, (703.0 * weight / height ** 2 - 25.0) / 15.0))
