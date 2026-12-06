"""Scan-derived, two-piece navigation bezel in millimetres."""

import json
from pathlib import Path

import build123d as bd
from cad import model


PROFILE = Path(__file__).resolve().parent / "smooth" / "smooth-profile.json"
WIDTH = model.param("window_width", 191.0, min=184, max=191, unit="mm")
HEIGHT = model.param("window_height", 61.0, min=56, max=61, unit="mm")
THICKNESS = model.param("bezel_thickness", 3.2, min=2.4, max=3.2, unit="mm")
SEAM = model.param("bond_clearance", 0.20, min=0.15, max=0.35, unit="mm")


def polygon_face(points, z):
    return bd.Face(bd.Wire.make_polygon([(x, y, z) for x, y in points]))


def extrude_polygon(points, face_z, thickness):
    return bd.extrude(polygon_face(points, face_z), amount=thickness, dir=(0, 0, 1))


def outer_face(spans, center, z, scale=1):
    center_x, center_y = center
    edges = [
        bd.Edge.make_bezier(*[
            (center_x + (x - center_x) * scale, center_y + (y - center_y) * scale, z)
            for x, y in span
        ])
        for span in spans
    ]
    return bd.Face(bd.Wire(edges))


def key_profile(hand, y, extra):
    """A through-height dovetail that assembles perpendicular to the bezel face."""
    outline = [
        (-1.2, -1.85 - extra),
        (1.8 - extra, -1.85 - extra),
        (3.9 - extra, -2.75 - extra),
        (7.5 + extra, -2.75 - extra),
        (7.5 + extra, 2.75 + extra),
        (3.9 - extra, 2.75 + extra),
        (1.8 - extra, 1.85 + extra),
        (-1.2, 1.85 + extra),
    ]
    return [(hand * x, y + dy) for x, dy in outline]


def bezel_half(hand):
    profile = json.loads(PROFILE.read_text(encoding="utf-8"))
    center_x, center_y = profile["window_center"]
    top, bottom = profile["seam_outer_limits"]
    upper_joint = (top + center_y + HEIGHT / 2) / 2
    lower_joint = (bottom + center_y - HEIGHT / 2) / 2

    # The visible face sits on the print bed. The outer walls taper towards the car.
    spans = profile["outer_spline"]
    center = profile["taper_center"]
    front_land = profile["front_edge_land_mm"]
    rear_scale = 1 - (THICKNESS - front_land) * profile["taper_fraction_per_mm"]
    blank = bd.loft([
        outer_face(spans, center, 0),
        outer_face(spans, center, front_land),
        outer_face(spans, center, THICKNESS, scale=rear_scale),
    ], ruled=True)
    window = bd.Pos(center_x, center_y, THICKNESS / 2) * bd.Box(
        WIDTH, HEIGHT, THICKNESS + 2
    )
    frame = blank - window

    half_space = bd.Pos(hand * (100 + SEAM / 2), 0, THICKNESS / 2) * bd.Box(
        200, 300, THICKNESS + 2
    )
    half = frame & half_space
    tab_y, socket_y = (upper_joint, lower_joint) if hand == -1 else (lower_joint, upper_joint)
    tab = extrude_polygon(key_profile(-hand, tab_y, 0), 0, THICKNESS)
    socket = extrude_polygon(key_profile(hand, socket_y, SEAM), -1, THICKNESS + 2)
    half = ((half + tab) & frame) - socket
    solids = half.solids()
    if len(solids) != 1 or not solids[0].is_valid:
        raise ValueError("The bezel half must be a single valid printable solid.")
    return solids[0]


@model
def left_print():
    part = bezel_half(-1)
    part.label = "Left bezel half"
    part.color = bd.Color(0.16, 0.21, 0.26)
    return part


@model
def right_print():
    part = bezel_half(1)
    part.label = "Right bezel half"
    part.color = bd.Color(0.23, 0.29, 0.34)
    return part


@model
def inset_bezel():
    left = left_print().shape
    right = right_print().shape
    return bd.Compound(children=[left, right], label="191 x 61 inset bezel")


if __name__ == "__main__":
    left_print()
    right_print()
    inset_bezel()
