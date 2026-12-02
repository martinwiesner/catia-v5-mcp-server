"""Part Design tools for CATIA V5.

3D feature creation: Pad, Pocket, Fillet, Chamfer, Shaft, Groove, Hole,
RectPattern, CircPattern, Mirror, Rib, Slot, Shell, Thickness, Draft.
"""

from __future__ import annotations

import json
import math
from typing import Any

from catia_mcp.connection import CATIAConnection
from catia_mcp.reliability import work_body, update_feature, volume, com_type, CADFailure


class PartDesignTools:
    """Tools for 3D Part Design features in CATIA V5."""

    def __init__(self, connection: CATIAConnection) -> None:
        self.conn = connection

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        definitions = [
            {
                "name": "catia_pad",
                "description": (
                    "Create a Pad (extrusion) from the last sketch. "
                    "Extrudes a 2D profile into a 3D solid along the normal to the sketch plane."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "height": {
                            "type": "number",
                            "description": "Extrusion height/depth in mm",
                        },
                        "direction": {
                            "type": "string",
                            "description": "Extrusion direction: 'normal' (default), 'reverse', 'both'",
                            "enum": ["normal", "reverse", "both"],
                            "default": "normal",
                        },
                        "symmetric": {
                            "type": "boolean",
                            "description": "If true, extrude equally on both sides (total = height)",
                            "default": False,
                        },
                        "sketch_name": {
                            "type": "string",
                            "description": "Name of sketch to use. If not specified, uses the last created sketch.",
                        },
                    },
                    "required": ["height"],
                },
            },
            {
                "name": "catia_pocket",
                "description": (
                    "Create a Pocket (cut extrusion) from the last sketch. "
                    "Removes material by extruding a 2D profile inward."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "depth": {
                            "type": "number",
                            "description": "Cut depth in mm",
                        },
                        "direction": {
                            "type": "string",
                            "description": "Cut direction: 'normal' (default), 'reverse'",
                            "enum": ["normal", "reverse"],
                            "default": "normal",
                        },
                        "sketch_name": {
                            "type": "string",
                            "description": "Name of sketch to use. If not specified, uses the last sketch.",
                        },
                    },
                    "required": ["depth"],
                },
            },
            {
                "name": "catia_shaft",
                "description": (
                    "Create a Shaft (revolution) from the last sketch. "
                    "Revolves a 2D profile around an axis to create a solid of revolution. "
                    "The sketch must contain a line to use as the revolution axis."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "angle": {
                            "type": "number",
                            "description": "Revolution angle in degrees (default: 360 for full revolution)",
                            "default": 360,
                        },
                        "sketch_name": {
                            "type": "string",
                            "description": "Name of sketch to use.",
                        },
                    },
                },
            },
            {
                "name": "catia_groove",
                "description": (
                    "Create a Groove (revolution cut). "
                    "Removes material by revolving a 2D profile around an axis."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "angle": {
                            "type": "number",
                            "description": "Revolution angle in degrees (default: 360)",
                            "default": 360,
                        },
                        "sketch_name": {
                            "type": "string",
                            "description": "Name of sketch to use.",
                        },
                    },
                },
            },
            {
                "name": "catia_fillet",
                "description": (
                    "Fillet explicitly selected edges of the current solid with a constant radius. "
                    "Select edges by name from catia_list_edges (call it immediately before; names are positional), "
                    "by edge_at center points, or all_edges. No default target is guessed."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "radius": {"type": "number", "exclusiveMinimum": 0, "description": "Fillet radius in mm"},
                        "edge_name": {"type": "string", "description": "One edge name, e.g. 'Edge.5', from catia_list_edges."},
                        "edge_names": {"type": "array", "items": {"type": "string"}, "description": "Several edge names."},
                        "edge_at": {"type": "array", "items": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                                    "description": "Edge center points [x,y,z] in mm; the edge whose center is within 1 mm is used."},
                        "all_edges": {"type": "boolean", "default": False, "description": "Fillet every edge of the solid."},
                    },
                    "required": ["radius"],
                },
            },
            {
                "name": "catia_chamfer",
                "description": (
                    "Chamfer explicitly selected edges (length and angle). Edge selection works as in catia_fillet."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "length": {"type": "number", "exclusiveMinimum": 0, "description": "Chamfer length in mm"},
                        "angle": {"type": "number", "default": 45, "description": "Chamfer angle in degrees, in (0, 90)"},
                        "edge_name": {"type": "string", "description": "One edge name from catia_list_edges."},
                        "edge_names": {"type": "array", "items": {"type": "string"}, "description": "Several edge names."},
                        "edge_at": {"type": "array", "items": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                                    "description": "Edge center points [x,y,z] in mm."},
                        "all_edges": {"type": "boolean", "default": False, "description": "Chamfer every edge of the solid."},
                    },
                    "required": ["length"],
                },
            },
            {
                "name": "catia_hole",
                "description": (
                    "Create a simple (smooth, flat-bottom) hole at a position. The position is either position=[x,y,z] "
                    "in world mm or the single point of a sketch (sketch_name, default last sketch). The support face is the "
                    "planar face containing the position (or face_name). The hole goes into the material. "
                    "Counterbore, countersink, tapered and threaded holes are not supported."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "diameter": {"type": "number", "exclusiveMinimum": 0, "description": "Hole diameter in mm"},
                        "depth": {"type": "number", "exclusiveMinimum": 0, "description": "Hole depth in mm"},
                        "position": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3,
                                     "description": "World position [x,y,z] in mm on a planar face."},
                        "sketch_name": {"type": "string", "description": "Sketch with exactly one point as hole center (used if position is omitted)."},
                        "face_name": {"type": "string", "description": "Optional support face name from catia_list_faces."},
                        "type": {"type": "string", "enum": ["simple"], "default": "simple", "description": "Only 'simple' is supported."},
                        "threaded": {"type": "boolean", "default": False, "description": "Not supported; true is rejected."},
                    },
                    "required": ["diameter", "depth"],
                },
            },
            {
                "name": "catia_rect_pattern",
                "description": (
                    "Rectangular pattern of a feature along two world axes. Directions are the positive world axes "
                    "unless reversed. Spacing is center to center in mm. The result must change the volume, otherwise FEATURE_NO_EFFECT is raised."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "dir1_count": {"type": "integer", "minimum": 1, "description": "Instances in direction 1 (including the original)"},
                        "dir1_spacing": {"type": "number", "description": "Spacing in direction 1 (mm)"},
                        "dir2_count": {"type": "integer", "minimum": 1, "default": 1, "description": "Instances in direction 2"},
                        "dir2_spacing": {"type": "number", "default": 0, "description": "Spacing in direction 2 (mm)"},
                        "direction1": {"type": "string", "enum": ["x", "y", "z"], "default": "x"},
                        "direction2": {"type": "string", "enum": ["x", "y", "z"], "description": "Default: the first of x, y, z that differs from direction1."},
                        "reverse1": {"type": "boolean", "default": False},
                        "reverse2": {"type": "boolean", "default": False},
                        "feature_name": {"type": "string", "description": "Feature to pattern. Defaults to last feature."},
                    },
                    "required": ["dir1_count", "dir1_spacing"],
                },
            },
            {
                "name": "catia_circ_pattern",
                "description": (
                    "Circular pattern of a feature around a world axis through the origin (x, y or z; default z). "
                    "The count includes the original."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "count": {"type": "integer", "minimum": 2, "description": "Number of instances around the axis"},
                        "angular_spacing": {"type": "number", "description": "Angular spacing in degrees (default: 360/count)"},
                        "axis": {"type": "string", "enum": ["x", "y", "z"], "default": "z", "description": "World axis through the origin."},
                        "feature_name": {"type": "string", "description": "Feature to pattern. Defaults to last feature."},
                    },
                    "required": ["count"],
                },
            },
            {
                "name": "catia_mirror",
                "description": (
                    "Mirror the whole solid built so far about an origin plane (CATIA Mirror). "
                    "Single-feature mirroring is not supported."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "plane": {"type": "string", "description": "Mirror plane: 'xy', 'yz', or 'zx'", "enum": ["xy", "yz", "zx"]},
                    },
                    "required": ["plane"],
                },
            },
            {
                "name": "catia_shell",
                "description": (
                    "Hollow the solid inward with a wall thickness. At least one face to remove (opening) must be selected: "
                    "faces_to_remove / face_name from catia_list_faces, or faces_at center points."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "thickness": {"type": "number", "exclusiveMinimum": 0, "description": "Wall thickness in mm"},
                        "faces_to_remove": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                                            "description": "Face names to remove, e.g. ['Face.1'] from catia_list_faces."},
                        "face_name": {"type": "string", "description": "Single face name."},
                        "faces_at": {"type": "array", "items": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                                     "description": "Face center points [x,y,z] in mm."},
                    },
                    "required": ["thickness"],
                },
            },
            {
                "name": "catia_draft",
                "description": (
                    "Draft angle on one explicitly selected face. The neutral element is a planar face perpendicular to the pulling "
                    "direction (default: the lowest one along the axis). pulling_direction names the origin plane whose normal is "
                    "the pulling axis: xy=Z, yz=X, zx=Y."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "angle": {"type": "number", "description": "Draft angle in degrees, 0 < |angle| < 90"},
                        "face_name": {"type": "string", "description": "Face to draft, from catia_list_faces."},
                        "face_at": {"type": "array", "items": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
                                    "description": "Face center point(s) [x,y,z] in mm instead of face_name."},
                        "neutral_face": {"type": "string", "description": "Optional neutral face name."},
                        "pulling_direction": {"type": "string", "enum": ["xy", "yz", "zx"], "default": "xy"},
                    },
                    "required": ["angle"],
                },
            },
            {
                "name": "catia_thickness",
                "description": (
                    "Add or remove thickness from faces of a solid. "
                    "Offsets faces inward or outward."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "offset": {
                            "type": "number",
                            "description": "Thickness offset in mm (positive = outward, negative = inward)",
                        },
                        "face_name": {
                            "type": "string",
                            "description": "Name of the face to offset",
                        },
                    },
                    "required": ["offset"],
                },
            },
            {
                "name": "catia_list_features",
                "description": "List all features in the active Part Body with their names and types.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
            {
                "name": "catia_list_edges",
                "description": "List the edges of the current solid with positional names, center point and length, for fillet/chamfer. Names are only valid for the current geometry; list again after every feature.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
            {
                "name": "catia_list_faces",
                "description": "List the faces of the current solid with positional names, center point and area, for shell/draft/hole. Names are only valid for the current geometry; list again after every feature.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
        ]

        for d in definitions:
            props = d['inputSchema']['properties']
            if d['name'] in ('catia_shaft','catia_groove'):
                props['axis'] = {'type':'string','description':'Required: sketch_h, sketch_v, or exact name of a straight construction line.'}
                d['inputSchema'].setdefault('required',[]).append('axis')
            if d['name'] == 'catia_pocket':
                props['direction']['enum'] = ['normal','reverse','both']
                props['symmetric'] = {'type':'boolean','default':False,'description':'Depth is total depth, half on each side.'}
                props['second_depth'] = {'type':'number','exclusiveMinimum':0,'description':'Independent opposite-side depth; incompatible with symmetric.'}
                props['limit'] = {'type':'string','enum':['dimension','up_to_last','through_all'],'default':'dimension','description':'through_all aliases up_to_last along the chosen direction; use direction both for both sides.'}
                d['inputSchema']['required'] = []
                props['depth']['description'] = 'Positive total depth for dimension mode; required only for that mode.'
            if d['name'] in ('catia_pad','catia_pocket'):
                d['description'] += ' Origin-plane normals: XY +Z, YZ +X, ZX +Y. Sketch orientation can be reversed; normal/reverse refers to CATIA feature orientation, not a guaranteed world sign. Inspect the result.'
        return definitions

    def execute(self, tool_name: str, arguments: dict[str, Any]) -> str:
        match tool_name:
            case "catia_pad":
                return self._pad(arguments)
            case "catia_pocket":
                return self._pocket(arguments)
            case "catia_shaft":
                return self._shaft(arguments)
            case "catia_groove":
                return self._groove(arguments)
            case "catia_fillet":
                return self._fillet(arguments)
            case "catia_chamfer":
                return self._chamfer(arguments)
            case "catia_hole":
                return self._hole(arguments)
            case "catia_rect_pattern":
                return self._rect_pattern(arguments)
            case "catia_circ_pattern":
                return self._circ_pattern(arguments)
            case "catia_mirror":
                return self._mirror(arguments)
            case "catia_shell":
                return self._shell(arguments)
            case "catia_draft":
                return self._draft(arguments)
            case "catia_thickness":
                return self._thickness(arguments)
            case "catia_list_features":
                return self._list_features()
            case "catia_list_edges":
                return self._list_edges()
            case "catia_list_faces":
                return self._list_faces()
            case _:
                raise ValueError(f"Unknown part design tool: {tool_name}")

    def _get_last_sketch(self, sketch_name: str | None = None) -> Any:
        """Get a sketch by name or the last sketch in the body."""
        part = self.conn.get_active_part()
        body = self.conn.get_active_part_body()
        sketches = body.Sketches

        if sketch_name:
            from catia_mcp.reliability import items
            matches=[s for s in items(sketches) if s.Name==sketch_name]
            if len(matches)!=1: raise ValueError('Sketch name is absent or ambiguous in the target body.')
            return matches[0]

        # Get the last sketch
        if sketches.Count == 0:
            raise RuntimeError("No sketches found in the active body. Create a sketch first.")
        return sketches.Item(sketches.Count)

    def _get_last_shape(self, feature_name: str | None = None) -> Any:
        """Get a shape/feature by name or the last one in the body."""
        body = self.conn.get_active_part_body()
        shapes = body.Shapes

        if feature_name:
            from catia_mcp.reliability import items
            matches=[s for s in items(shapes) if s.Name==feature_name]
            if len(matches)!=1: raise ValueError('Feature name is absent or ambiguous in the target body.')
            return matches[0]

        if shapes.Count == 0:
            raise RuntimeError("No features found in the active body.")
        return shapes.Item(shapes.Count)

    def _baseline(self,body):
        try: return volume(self.conn,body)
        except Exception: return None

    def _pad(self,args):
        part=self.conn.get_active_part(); body=work_body(self.conn)
        sketch=self._get_last_sketch(args.get('sketch_name'))
        height=args['height']
        if height <= 0: raise ValueError('height must be positive')
        symmetric=args.get('symmetric',False) or args.get('direction')=='both'
        before=self._baseline(body)
        pad=part.ShapeFactory.AddNewPad(sketch,height/2 if symmetric else height)
        pad.IsSymmetric=symmetric
        if args.get('direction')=='reverse': pad.DirectionOrientation=1
        return update_feature(self.conn,pad,before,'add')

    def _pocket(self,args):
        part=self.conn.get_active_part(); body=work_body(self.conn)
        sketch=self._get_last_sketch(args.get('sketch_name'))
        limit=args.get('limit','dimension'); depth=args.get('depth')
        if limit=='dimension' and (depth is None or depth<=0): raise ValueError('Positive depth required for dimension mode')
        symmetric=args.get('symmetric',False) or args.get('direction')=='both'
        second=args.get('second_depth')
        if symmetric and second is not None: raise ValueError('Use symmetric OR second_depth')
        if second is not None and (second<=0 or limit!='dimension'): raise ValueError('second_depth needs dimension mode and a positive value')
        before=self._baseline(body)
        pocket=part.ShapeFactory.AddNewPocket(sketch,(depth/2 if symmetric else depth) if limit=='dimension' else 1.0)
        if args.get('direction')=='reverse': pocket.DirectionOrientation=1
        if limit=='dimension':
            pocket.IsSymmetric=symmetric
            if second is not None: pocket.SecondLimit.Dimension.Value=second
        else:
            pocket.FirstLimit.LimitMode=2  # catUpToLastLimit
            if symmetric: pocket.SecondLimit.LimitMode=2
        return update_feature(self.conn,pocket,before,'remove')

    def _revolve(self,args,cut):
        part=self.conn.get_active_part(); body=work_body(self.conn)
        sketch=self._get_last_sketch(args.get('sketch_name'))
        axis=args.get('axis')
        if not axis: raise ValueError('Explicit axis required: sketch_h, sketch_v or a line name')
        angle=args.get('angle',360)
        if not 0 < angle <= 360: raise ValueError('angle must be in (0,360]')
        factory=sketch.OpenEdition()
        try:
            if axis in ('sketch_h','sketch_v'):
                # A real centerline is set before AddNewShaft, avoiding implicit-axis failures.
                f=factory
                line=f.CreateLine(0,0,1 if axis=='sketch_h' else 0,1 if axis=='sketch_v' else 0)
                line.Construction=True
                sketch.Constraints.AddMonoEltCst(0,part.CreateReferenceFromObject(line))
            else:
                line=sketch.GeometricElements.Item(axis)
                if not com_type(line).lower().endswith('line2d'): raise ValueError('Revolution axis must be a straight sketch line.')
                line.Construction=True
            sketch.CenterLine=line
            axis_ref=part.CreateReferenceFromObject(line)
        finally:
            sketch.CloseEdition()
        part.InWorkObject=body
        before=self._baseline(body)
        feature=part.ShapeFactory.AddNewGroove(sketch) if cut else part.ShapeFactory.AddNewShaft(sketch)
        feature.RevoluteAxis=axis_ref
        feature.FirstAngle.Value=angle
        return update_feature(self.conn,feature,before,'remove' if cut else 'add')

    def _shaft(self,args): return self._revolve(args,False)
    def _groove(self,args): return self._revolve(args,True)

    # ── topology-based features (validated live against CATIA V5) ──

    def _edges(self):
        from catia_mcp.topology import enumerate_topology
        return enumerate_topology(self.conn, 'Edge')

    def _faces(self):
        from catia_mcp.topology import enumerate_topology
        return enumerate_topology(self.conn, 'Face')

    def _select(self, items, args, single_key, list_key, at_key, kind):
        """Resolve explicit selectors to topology items; never guesses a default target."""
        from catia_mcp.topology import pick, pick_at
        chosen = []
        names = list(args.get(list_key) or [])
        if args.get(single_key): names.insert(0, args[single_key])
        for name in names: chosen.append(pick(items, name))
        for point in args.get(at_key) or []:
            if len(point) != 3: raise ValueError(f'{at_key} entries must be [x, y, z] in mm.')
            chosen.append(pick_at(items, point))
        if args.get('all_edges') and kind == 'Edge':
            chosen = list(items)
        unique = []
        for x in chosen:
            if all(x['name'] != y['name'] for y in unique): unique.append(x)
        if not unique:
            raise CADFailure('TARGET_REQUIRED', f'Select {kind.lower()}s explicitly with {single_key}, {list_key} or {at_key}'
                             + (' or all_edges' if kind == 'Edge' else '') + f'; call catia_list_{kind.lower()}s first.')
        return unique

    def _fillet(self, args):
        part = self.conn.get_active_part(); body = work_body(self.conn)
        radius = args['radius']
        if radius <= 0: raise ValueError('radius must be positive')
        targets = self._select(self._edges(), args, 'edge_name', 'edge_names', 'edge_at', 'Edge')
        before = self._baseline(body)
        fillet = part.ShapeFactory.AddNewSolidEdgeFilletWithConstantRadius(targets[0]['reference'], 1, radius)
        for extra in targets[1:]: fillet.AddObjectToFillet(extra['reference'])
        part.InWorkObject = fillet
        data = update_feature(self.conn, fillet, before, 'change')
        data.update(radius_mm=radius, edges=[t['name'] for t in targets])
        return data

    def _chamfer(self, args):
        part = self.conn.get_active_part(); body = work_body(self.conn)
        length = args['length']; angle = args.get('angle', 45)
        if length <= 0 or not 0 < angle < 90: raise ValueError('length must be positive and angle in (0, 90)')
        targets = self._select(self._edges(), args, 'edge_name', 'edge_names', 'edge_at', 'Edge')
        before = self._baseline(body)
        # mode 1 = catLengthAngleChamferMode, orientation 0 = not reversed
        chamfer = part.ShapeFactory.AddNewChamfer(targets[0]['reference'], 1, 1, 0, length, angle)
        for extra in targets[1:]: chamfer.AddElementToChamfer(extra['reference'])
        part.InWorkObject = chamfer
        data = update_feature(self.conn, chamfer, before, 'remove')
        data.update(length_mm=length, angle_deg=angle, edges=[t['name'] for t in targets])
        return data

    def _hole_position(self, args):
        """Global hole center: explicit position or the first point of the named sketch."""
        if args.get('position') is not None:
            if len(args['position']) != 3: raise ValueError('position must be [x, y, z] in mm.')
            return [float(c) for c in args['position']]
        from catia_mcp.topology import vbs_array
        sketch = self._get_last_sketch(args.get('sketch_name'))
        points = []
        geometry = sketch.GeometricElements
        for i in range(1, geometry.Count + 1):
            element = geometry.Item(i)
            if com_type(element) == 'Point2D':
                points.append(vbs_array(self.conn, element, 'GetCoordinates', 2))
        if len(points) != 1:
            raise CADFailure('TARGET_REQUIRED', 'The sketch must contain exactly one point (hole center); '
                             f'found {len(points)}. Alternatively pass position=[x,y,z].')
        x, y = points[0]
        o = vbs_array(self.conn, sketch, 'GetAbsoluteAxisData', 9)
        h = o[3:6]; v = o[6:9]
        return [o[i] + x * h[i] + y * v[i] for i in range(3)]

    def _hole(self, args):
        part = self.conn.get_active_part(); body = work_body(self.conn)
        if args.get('type', 'simple') != 'simple':
            raise CADFailure('UNSUPPORTED_HOLE_TYPE', 'Only simple holes are supported. Use a sketched profile with catia_pocket for counterbores or countersinks.')
        if args.get('threaded'):
            raise CADFailure('UNSUPPORTED_OPTION', 'threaded holes are not supported.')
        diameter = args['diameter']; depth = args['depth']
        if diameter <= 0 or depth <= 0: raise ValueError('diameter and depth must be positive')
        from catia_mcp.topology import planar_face_info
        position = self._hole_position(args)
        faces = self._faces()
        if args.get('face_name'):
            from catia_mcp.topology import pick
            face = pick(faces, args['face_name'])
        else:
            candidates = []
            for f in faces:
                info = planar_face_info(self.conn, f)
                if info is None or f['center'] is None: continue
                o, n = info
                if abs(sum(n[i] * (position[i] - o[i]) for i in range(3))) < 1e-3:
                    candidates.append((math.dist(f['center'], position), f))
            if not candidates:
                raise CADFailure('SUPPORT_FACE_NOT_FOUND', 'No planar face contains the hole position; pass face_name.')
            face = min(candidates, key=lambda c: c[0])[1]
        before = self._baseline(body)
        hole = part.ShapeFactory.AddNewHoleFromPoint(position[0], position[1], position[2], face['reference'], depth)
        hole.Diameter.Value = diameter
        hole.BottomType = 0  # catFlatBottom; the default is a conical V-bottom
        part.InWorkObject = hole
        data = update_feature(self.conn, hole, before, 'remove')
        data.update(diameter_mm=diameter, depth_mm=depth, position_mm=position, support_face=face['name'])
        return data

    def _rect_pattern(self, args):
        from catia_mcp.topology import axis_ref
        part = self.conn.get_active_part(); body = work_body(self.conn)
        feature = self._get_last_shape(args.get('feature_name'))
        c1 = args['dir1_count']; c2 = args.get('dir2_count', 1)
        s1 = args['dir1_spacing']; s2 = args.get('dir2_spacing', 0)
        a1 = args.get('direction1', 'x')
        a2 = args.get('direction2') or next(a for a in 'xyz' if a != a1)
        if a1 == a2: raise ValueError('direction1 and direction2 must differ')
        if c1 < 1 or c2 < 1: raise ValueError('counts must be >= 1')
        # An origin plane used as direction means its normal. CATIA treats the flag
        # inverted for these references: True gives the positive world axis (live validated for X and Y).
        r1 = not args.get('reverse1', False); r2 = not args.get('reverse2', False)
        before = self._baseline(body)
        pattern = part.ShapeFactory.AddNewRectPattern(feature, c1, c2, s1, s2, 1, 1,
                                                      axis_ref(self.conn, a1), axis_ref(self.conn, a2), r1, r2, 0.0)
        part.InWorkObject = pattern
        data = update_feature(self.conn, pattern, before, 'change')
        data.update(instances=c1 * c2, direction1=a1, direction2=a2)
        return data

    def _circ_pattern(self, args):
        from catia_mcp.topology import axis_ref
        part = self.conn.get_active_part(); body = work_body(self.conn)
        feature = self._get_last_shape(args.get('feature_name'))
        count = args['count']
        if count < 2: raise ValueError('count must be >= 2')
        step = args.get('angular_spacing', 360.0 / count)
        axis = args.get('axis', 'z')
        plane = axis_ref(self.conn, axis)
        before = self._baseline(body)
        pattern = part.ShapeFactory.AddNewCircPattern(feature, 1, count, 20.0, step, 1, 1, plane, plane, False, 0.0, True)
        part.InWorkObject = pattern
        data = update_feature(self.conn, pattern, before, 'change')
        data.update(instances=count, angular_spacing_deg=step, axis=axis)
        return data

    def _mirror(self, args):
        part = self.conn.get_active_part(); body = work_body(self.conn)
        if args.get('feature_name'):
            raise CADFailure('UNSUPPORTED_OPTION', 'CATIA mirrors the whole solid built so far; feature_name is not supported.')
        plane_key = args['plane'].lower()
        planes = {'xy': 'PlaneXY', 'yz': 'PlaneYZ', 'zx': 'PlaneZX'}
        if plane_key not in planes: raise ValueError("Unknown plane. Use 'xy', 'yz' or 'zx'.")
        ref = part.CreateReferenceFromObject(getattr(part.OriginElements, planes[plane_key]))
        before = self._baseline(body)
        mirror = part.ShapeFactory.AddNewMirror(ref)
        part.InWorkObject = mirror
        data = update_feature(self.conn, mirror, before, 'change')
        data.update(plane=plane_key, scope='whole solid')
        return data

    def _shell(self, args):
        part = self.conn.get_active_part(); body = work_body(self.conn)
        thickness = args['thickness']
        if thickness <= 0: raise ValueError('thickness must be positive')
        targets = self._select(self._faces(), args, 'face_name', 'faces_to_remove', 'faces_at', 'Face')
        before = self._baseline(body)
        shell = part.ShapeFactory.AddNewShell(targets[0]['reference'], thickness, 0)
        for extra in targets[1:]: shell.AddFaceToRemove(extra['reference'])
        part.InWorkObject = shell
        data = update_feature(self.conn, shell, before, 'remove')
        data.update(thickness_mm=thickness, removed_faces=[t['name'] for t in targets])
        return data

    def _draft(self, args):
        from catia_mcp.topology import AXES, PULLING_AXIS, planar_face_info
        part = self.conn.get_active_part(); body = work_body(self.conn)
        angle = args['angle']
        if not 0 < abs(angle) < 90: raise ValueError('angle must be within (0, 90) degrees')
        axis = PULLING_AXIS[args.get('pulling_direction', 'xy').lower()]
        direction = AXES[axis]
        faces = self._faces()
        targets = self._select(faces, args, 'face_name', 'face_names', 'face_at', 'Face')
        if args.get('neutral_face'):
            from catia_mcp.topology import pick
            neutral = pick(faces, args['neutral_face'])
        else:
            # default neutral element: the lowest planar face perpendicular to the pulling axis
            perpendicular = []
            for f in faces:
                info = planar_face_info(self.conn, f)
                if info and f['center'] and all(abs(abs(info[1][i]) - direction[i]) < 1e-6 for i in range(3)):
                    perpendicular.append(f)
            if not perpendicular:
                raise CADFailure('NEUTRAL_FACE_NOT_FOUND', 'No planar face perpendicular to the pulling direction; pass neutral_face.')
            index = 'xyz'.index(axis)
            neutral = min(perpendicular, key=lambda f: f['center'][index])
        before = self._baseline(body)
        if len(targets) != 1:
            raise CADFailure('UNSUPPORTED_OPTION', 'Draft one face per call; repeat for further faces.')
        draft = part.ShapeFactory.AddNewDraft(targets[0]['reference'], neutral['reference'], 0, neutral['reference'],
                                              direction[0], direction[1], direction[2], 0, angle, 0)
        part.InWorkObject = draft
        data = update_feature(self.conn, draft, before, 'change')
        data.update(angle_deg=angle, face=targets[0]['name'], neutral_face=neutral['name'], pulling_axis=axis)
        return data

    def _list_faces(self):
        from catia_mcp.topology import public
        items = self._faces()
        return {'faces': public(items, 'Face'), 'note': 'Names are positional for the current geometry; list again after every feature.'}

    def _thickness(self, args: dict[str, Any]) -> str:
        self.conn.ensure_connected()
        part = self.conn.get_active_part()
        body = self.conn.get_active_part_body()
        body = work_body(self.conn)
        sf = part.ShapeFactory

        offset = args["offset"]
        thickness = sf.AddNewThickness(self._get_last_shape(), 0, offset)

        update_feature(self.conn, thickness)
        self.conn.refresh_display()
        return f"Thickness added: {offset} mm offset. Feature: '{thickness.Name}'"

    def _feature_details(self,shape):
        data={}
        for field in ('FirstLimit.Dimension','SecondLimit.Dimension','FirstAngle','SecondAngle','Diameter','DirectionOrientation','IsSymmetric','Profile'):
            try:
                obj=shape
                for attr in field.split('.'): obj=getattr(obj,attr)
                if field=='Profile': obj=obj.DisplayName
                elif hasattr(obj,'Value'): obj=obj.Value
                if isinstance(obj,(str,int,float,bool)): data[field]=obj
            except Exception: pass
        return data

    def _list_features(self) -> str:
        self.conn.ensure_connected()
        body = self.conn.get_active_part_body()
        shapes = body.Shapes

        features = []
        for i in range(1, shapes.Count + 1):
            shape = shapes.Item(i)
            features.append({
                "index": i,
                "name": shape.Name,
                "type": com_type(shape),
                "details": self._feature_details(shape),
            })

        if not features:
            return "No features in the active body"
        return json.dumps(features, indent=2)

    def _list_edges(self):
        from catia_mcp.topology import public
        items = self._edges()
        return {'edges': public(items, 'Edge'), 'note': 'Names are positional for the current geometry; list again after every feature.'}
