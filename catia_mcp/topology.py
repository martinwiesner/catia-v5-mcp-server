"""Edge/face enumeration and array-valued measurements for Part Design tools.

Findings from live CATIA validation (03.10.2026):
- Selection.Search needs the "Topology.CGMEdge" / "Topology.CGMFace" types; the
  older "Topology.Edge" / "Topology.Face" raise a COM error.
- Late-bound pywin32 cannot fill COM out-arrays (GetCOG, GetPlane, ...). Evaluating a
  tiny VBScript through SystemService.Evaluate does.
- Edge/face "names" are positional indices of the current geometry only. Call
  catia_list_edges / catia_list_faces right before using them.
"""

from __future__ import annotations

import math
from typing import Any

from catia_mcp.reliability import CADFailure, work_body

AXES = {'x': (1.0, 0.0, 0.0), 'y': (0.0, 1.0, 0.0), 'z': (0.0, 0.0, 1.0)}
AXIS_PLANE = {'x': 'PlaneYZ', 'y': 'PlaneZX', 'z': 'PlaneXY'}
PULLING_AXIS = {'xy': 'z', 'yz': 'x', 'zx': 'y'}


def vbs_array(conn, obj: Any, method: str, size: int) -> list[float]:
    """Call obj.<method>(array) through VBScript and return the filled array."""
    name = 'f_' + method
    code = f"Function {name}(m)\n  Dim a({size - 1})\n  m.{method} a\n  {name} = a\nEnd Function\n"
    values = [float(x) for x in conn.app.SystemService.Evaluate(code, 0, name, [obj])]
    if len(values) != size or not all(math.isfinite(x) for x in values):
        raise CADFailure('MEASUREMENT_FAILED', f'{method} returned an incomplete array.')
    return values


def _scope_shape(conn):
    body = work_body(conn)
    shapes = body.Shapes
    if shapes.Count == 0:
        raise CADFailure('NO_SOLID', 'The active body has no features yet; create a pad first.')
    return shapes.Item(shapes.Count)


def enumerate_topology(conn, kind: str) -> list[dict[str, Any]]:
    """kind is 'Edge' or 'Face'. Returns dicts with index, name, reference, center, size."""
    if kind not in ('Edge', 'Face'):
        raise ValueError("kind must be 'Edge' or 'Face'")
    doc = conn.active_document
    spa = doc.GetWorkbench('SPAWorkbench')
    sel = doc.Selection
    sel.Clear()
    try:
        sel.Add(_scope_shape(conn))
        sel.Search(f'Topology.CGM{kind},sel')
        refs = [sel.Item(i).Reference for i in range(1, sel.Count + 1)]
    finally:
        sel.Clear()
    result = []
    for i, ref in enumerate(refs, 1):
        measurable = spa.GetMeasurable(ref)
        try:
            if kind == 'Face':
                center = vbs_array(conn, measurable, 'GetCOG', 3)
            else:
                # GetCOG is unavailable for curves; the middle point of GetPointsOnCurve is the edge midpoint.
                center = vbs_array(conn, measurable, 'GetPointsOnCurve', 9)[3:6]
        except Exception:
            center = None
        try:
            # Length is returned in mm, Area in m^2.
            size = float(measurable.Length) if kind == 'Edge' else float(measurable.Area) * 1e6
        except Exception:
            size = None
        result.append({'index': i, 'name': f'{kind}.{i}', 'reference': ref,
                       'center': center, 'size': size, 'measurable': measurable})
    return result


def public(items: list[dict[str, Any]], kind: str) -> list[dict[str, Any]]:
    key = 'length_mm' if kind == 'Edge' else 'area_mm2'
    return [{'name': x['name'], 'center_mm': [round(c, 4) for c in x['center']] if x['center'] else None,
             key: round(x['size'], 4) if x['size'] is not None else None}
            for x in items]


def pick(items: list[dict[str, Any]], selector: str) -> dict[str, Any]:
    """Resolve 'Edge.N'/'Face.N' to an item."""
    matches = [x for x in items if x['name'] == selector]
    if len(matches) != 1:
        raise CADFailure('OBJECT_NOT_FOUND',
                         f"'{selector}' does not exist in the current geometry; list it again first.")
    return matches[0]


def pick_at(items: list[dict[str, Any]], point, tolerance: float = 1.0) -> dict[str, Any]:
    """Nearest item whose center lies within tolerance mm of point."""
    best, dist = None, None
    for x in items:
        if x['center'] is None:
            continue
        d = math.dist(x['center'], point)
        if dist is None or d < dist:
            best, dist = x, d
    if best is None or dist > tolerance:
        raise CADFailure('OBJECT_NOT_FOUND', f'No element has its center within {tolerance} mm of {list(point)}.')
    return best


def planar_face_info(conn, face: dict[str, Any]):
    """Return (origin, normal) of a planar face or None."""
    try:
        v = vbs_array(conn, face['measurable'], 'GetPlane', 9)
    except Exception:
        return None
    o, a, b = v[0:3], v[3:6], v[6:9]
    n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    length = math.sqrt(sum(c * c for c in n))
    if length < 1e-12:
        return None
    return o, tuple(c / length for c in n)


def axis_ref(conn, axis: str):
    """Reference of the origin plane whose normal is the given world axis."""
    part = conn.get_active_part()
    return part.CreateReferenceFromObject(getattr(part.OriginElements, AXIS_PLANE[axis]))
