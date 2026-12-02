"""Sketcher tools for CATIA V5.

2D sketch creation and editing: lines, circles, rectangles, arcs, splines, constraints.
All dimensions are in millimeters. CATIA COM API uses millimeters natively.
"""

from __future__ import annotations

import json
from typing import Any

from catia_mcp.connection import CATIAConnection
from catia_mcp.reliability import CADFailure, resolve, same, com_type, items
import math

# Plane name mapping
PLANE_MAP = {
    "xy": "PlaneXY",
    "yz": "PlaneYZ",
    "zx": "PlaneZX",
    "xz": "PlaneZX",  # alias
}


class SketcherTools:
    """Tools for 2D sketch operations in CATIA V5."""

    def __init__(self, connection: CATIAConnection) -> None:
        self.conn = connection
        self._active_sketch: Any | None = None
        self._active_factory: Any | None = None

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        definitions = [
            {
                "name": "catia_create_sketch",
                "description": (
                    "Create a new 2D sketch on a reference plane (xy, yz, or zx). "
                    "The sketch is opened for editing. You must close it with catia_close_sketch "
                    "before creating 3D features."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "plane": {
                            "type": "string",
                            "description": "Reference plane: 'xy' (front), 'yz' (right), 'zx' (top)",
                            "enum": ["xy", "yz", "zx"],
                            "default": "xy",
                        },
                    },
                },
            },
            {
                "name": "catia_close_sketch",
                "description": (
                    "Close the active sketch and return to Part Design. "
                    "Must be called after finishing sketch geometry before applying 3D features."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
            {
                "name": "catia_sketch_line",
                "description": (
                    "Draw a line in the active sketch from (x1, y1) to (x2, y2). "
                    "Coordinates in mm."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "x1": {"type": "number", "description": "Start X coordinate (mm)"},
                        "y1": {"type": "number", "description": "Start Y coordinate (mm)"},
                        "x2": {"type": "number", "description": "End X coordinate (mm)"},
                        "y2": {"type": "number", "description": "End Y coordinate (mm)"},
                    },
                    "required": ["x1", "y1", "x2", "y2"],
                },
            },
            {
                "name": "catia_sketch_rectangle",
                "description": (
                    "Draw a rectangle in the active sketch defined by two opposite corners. "
                    "Creates 4 lines forming a closed profile. Coordinates in mm."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "x1": {"type": "number", "description": "First corner X (mm)"},
                        "y1": {"type": "number", "description": "First corner Y (mm)"},
                        "x2": {"type": "number", "description": "Opposite corner X (mm)"},
                        "y2": {"type": "number", "description": "Opposite corner Y (mm)"},
                    },
                    "required": ["x1", "y1", "x2", "y2"],
                },
            },
            {
                "name": "catia_sketch_centered_rectangle",
                "description": (
                    "Draw a rectangle centered at (cx, cy) with given width and height. "
                    "Coordinates and dimensions in mm."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "cx": {"type": "number", "description": "Center X (mm)", "default": 0},
                        "cy": {"type": "number", "description": "Center Y (mm)", "default": 0},
                        "width": {"type": "number", "description": "Width in mm"},
                        "height": {"type": "number", "description": "Height in mm"},
                    },
                    "required": ["width", "height"],
                },
            },
            {
                "name": "catia_sketch_circle",
                "description": "Draw a circle in the active sketch. Coordinates and radius in mm.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "cx": {"type": "number", "description": "Center X (mm)", "default": 0},
                        "cy": {"type": "number", "description": "Center Y (mm)", "default": 0},
                        "radius": {"type": "number", "description": "Radius in mm"},
                    },
                    "required": ["radius"],
                },
            },
            {
                "name": "catia_sketch_arc",
                "description": (
                    "Draw a circular arc defined by center, radius, and start/end angles (degrees). "
                    "Angles are measured counter-clockwise from the positive X axis."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "cx": {"type": "number", "description": "Center X (mm)"},
                        "cy": {"type": "number", "description": "Center Y (mm)"},
                        "radius": {"type": "number", "description": "Radius (mm)"},
                        "start_angle": {"type": "number", "description": "Start angle (degrees)"},
                        "end_angle": {"type": "number", "description": "End angle (degrees)"},
                    },
                    "required": ["cx", "cy", "radius", "start_angle", "end_angle"],
                },
            },
            {
                "name": "catia_sketch_spline",
                "description": (
                    "Draw a spline through a list of control points. "
                    "Each point is [x, y] in mm."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "points": {
                            "type": "array",
                            "items": {
                                "type": "array",
                                "items": {"type": "number"},
                                "minItems": 2,
                                "maxItems": 2,
                            },
                            "description": "List of [x, y] control points in mm",
                            "minItems": 2,
                        },
                        "closed": {
                            "type": "boolean",
                            "description": "Whether to close the spline (default: false)",
                            "default": False,
                        },
                    },
                    "required": ["points"],
                },
            },
            {
                "name": "catia_sketch_point",
                "description": "Create a point in the active sketch. Coordinates in mm.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "x": {"type": "number", "description": "X coordinate (mm)"},
                        "y": {"type": "number", "description": "Y coordinate (mm)"},
                    },
                    "required": ["x", "y"],
                },
            },
            {
                "name": "catia_sketch_constraint",
                "description": (
                    "Add a dimensional constraint to the active sketch. "
                    "Supported types: distance, radius, angle, coincidence, tangent, "
                    "perpendicular, parallel, horizontal, vertical, fix."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "type": {
                            "type": "string",
                            "description": "Constraint type",
                            "enum": [
                                "distance", "radius", "angle",
                                "coincidence", "tangent", "perpendicular",
                                "parallel", "horizontal", "vertical", "fix",
                            ],
                        },
                        "value": {
                            "type": "number",
                            "description": "Constraint value (mm or degrees). Required for distance, radius, angle.",
                        },
                        "geometry_index_1": {
                            "type": "integer",
                            "description": "Index of first geometry element (1-based, from sketch geometry list)",
                        },
                        "geometry_index_2": {
                            "type": "integer",
                            "description": "Index of second geometry element (for relational constraints)",
                        },
                    },
                    "required": ["type"],
                },
            },
            {
                "name": "catia_sketch_get_geometry",
                "description": "List all geometry elements in the active sketch with their indices and types.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
        ]

        for d in definitions:
            props = d['inputSchema']['properties']
            if d['name'] == 'catia_create_sketch':
                props['plane'].pop('enum', None)
                props['plane']['description'] = 'xy/yz/zx, exact unique datum-plane name, or @selected_face (exactly one planar face selected in CATIA, consumed immediately).'
            if d['name'] in ('catia_sketch_line','catia_sketch_rectangle','catia_sketch_centered_rectangle','catia_sketch_circle'):
                props['constrain'] = {'type':'boolean','default':True,'enum':[True],'description':'Always true: geometry is created fully dimensioned; false is rejected.'}
                d['description'] += ' Always created fully dimensioned (driving constraints). Solver DOF is reported as unknown when unavailable.'
            if d['name'] == 'catia_sketch_line':
                props['construction'] = {'type':'boolean','default':False}
            if d['name'] == 'catia_sketch_constraint':
                for n in (1,2):
                    props[f'element{n}'] = {'type':'string','description':'Exact geometry name, @h, @v, @origin, or Name.start / Name.end / Name.center'}
                props['type']['enum'].extend(['length','midpoint'])
        def extra(name, desc, props, required=()):
            return {'name':name,'description':desc,'inputSchema':{'type':'object','properties':props,'required':list(required)}}
        definitions += [
            extra('catia_set_sketch_constraint','Change an existing driving dimension in the open sketch; use returned constraint name.',{'name':{'type':'string'},'value':{'type':'number','minimum':0}},['name','value']),
            extra('catia_edit_sketch','Open an existing sketch by exact unique name.',{'name':{'type':'string'}},['name']),
            extra('catia_sketch_status','Evaluate constraints. Satisfied constraints do not prove zero remaining DOF.',{}),
            extra('catia_sketch_axis','Mark a named existing straight sketch line as construction and revolution centerline.',{'name':{'type':'string'}},['name']),
            extra('catia_sketch_slot','Create a horizontal capsule slot with coincident endpoints and driving coordinate/radius dimensions. length is total overall length.', {k:{'type':'number'} for k in ('cx','cy','length','width')},['cx','cy','length','width']),
        ]
        return definitions

    def execute(self, tool_name, a):
        if tool_name == 'catia_create_sketch':
            return self._create_sketch(a.get('plane','xy'))
        if tool_name == 'catia_edit_sketch':
            return self._edit_sketch(a['name'])
        if tool_name == 'catia_close_sketch':
            return self._close_sketch()
        self._ensure_sketch_open()
        f = self._active_factory
        constrain = a.get('constrain', True)
        if not constrain:
            raise CADFailure('UNCONSTRAINED_NOT_ALLOWED',
                             'Sketch geometry is always created fully dimensioned; constrain=false is not supported.')
        if tool_name == 'catia_sketch_line':
            x1,y1,x2,y2 = [a[k] for k in ('x1','y1','x2','y2')]
            if math.hypot(x2-x1,y2-y1) <= 1e-9:
                raise ValueError('Line endpoints must be different.')
            line = f.CreateLine(x1,y1,x2,y2)
            line.Construction = a.get('construction',False)
            if constrain:
                self._position(line.StartPoint,x1,y1)
                self._position(line.EndPoint,x2,y2)
            return self._created([line])
        if tool_name in ('catia_sketch_rectangle','catia_sketch_centered_rectangle'):
            if tool_name.endswith('centered_rectangle'):
                w,h = a['width'],a['height']
                if min(w,h) <= 0: raise ValueError('Width and height must be positive.')
                cx,cy = a.get('cx',0),a.get('cy',0)
                x1,y1,x2,y2 = cx-w/2,cy-h/2,cx+w/2,cy+h/2
            else:
                x1,y1,x2,y2 = [a[k] for k in ('x1','y1','x2','y2')]
            if x1 == x2 or y1 == y2: raise ValueError('Rectangle must have nonzero width and height.')
            x1,x2 = sorted((x1,x2)); y1,y2 = sorted((y1,y2))
            lines = [f.CreateLine(x1,y1,x2,y1),f.CreateLine(x2,y1,x2,y2),f.CreateLine(x2,y2,x1,y2),f.CreateLine(x1,y2,x1,y1)]
            if constrain:
                for i,line in enumerate(lines):
                    self._constraint('horizontal' if i%2==0 else 'vertical',line)
                    self._constraint('coincidence',line.EndPoint,lines[(i+1)%4].StartPoint)
                self._constraint('length',lines[0],value=x2-x1)
                self._constraint('length',lines[1],value=y2-y1)
                if tool_name.endswith('centered_rectangle'):
                    diagonal=f.CreateLine(x1,y1,x2,y2);diagonal.Construction=True
                    center=f.CreatePoint(cx,cy)
                    self._constraint('coincidence',diagonal.StartPoint,lines[0].StartPoint)
                    self._constraint('coincidence',diagonal.EndPoint,lines[2].StartPoint)
                    self._constraint('midpoint',center,diagonal)
                    self._position(center,cx,cy)
                    lines.extend([diagonal,center])
                else:
                    self._position(lines[0].StartPoint,x1,y1)
            return self._created(lines)
        if tool_name == 'catia_sketch_circle':
            cx,cy,r = a.get('cx',0),a.get('cy',0),a['radius']
            if r <= 0: raise ValueError('Radius must be positive.')
            circle = f.CreateClosedCircle(cx,cy,r)
            center = f.CreatePoint(cx,cy)
            circle.CenterPoint = center
            if constrain:
                self._constraint('radius',circle,value=r)
                self._position(center,cx,cy)
            return self._created([circle,center])
        if tool_name == 'catia_sketch_arc':
            cx,cy,r = a['cx'],a['cy'],a['radius']
            if r <= 0: raise ValueError('Radius must be positive.')
            start,end = math.radians(a['start_angle']),math.radians(a['end_angle'])
            if abs((end-start)%(2*math.pi)) < 1e-9: raise ValueError('start_angle and end_angle must differ.')
            arc = f.CreateCircle(cx,cy,r,start,end)
            center = f.CreatePoint(cx,cy)
            arc.CenterPoint = center
            # Arc DOF = 5: center (2), radius (1) and one coordinate each of start and end point.
            # The coordinate with the larger sensitivity to the angle is dimensioned, avoiding singular
            # cases such as dimensioning x of a point at 0 degrees.
            self._position(center,cx,cy)
            self._constraint('radius',arc,value=r)
            for point,angle in ((arc.StartPoint,start),(arc.EndPoint,end)):
                px,py = cx+r*math.cos(angle),cy+r*math.sin(angle)
                if abs(math.cos(angle)) >= abs(math.sin(angle)): self._position_axis(point,py,'y')
                else: self._position_axis(point,px,'x')
            return self._created([arc,center])
        if tool_name == 'catia_sketch_point':
            point = f.CreatePoint(a['x'],a['y'])
            self._position(point,a['x'],a['y'])
            return self._created([point])
        if tool_name == 'catia_sketch_spline':
            if len(a['points']) < 2: raise ValueError('A spline needs at least two points.')
            pts = [f.CreatePoint(*p) for p in a['points']]
            spline = f.CreateSpline(tuple(pts))
            created = [spline]
            for point,(x,y) in zip(pts,a['points']):
                self._position(point,x,y)
            if a.get('closed'):
                closing = f.CreateLine(*a['points'][-1],*a['points'][0])
                self._constraint('coincidence',closing.StartPoint,pts[-1])
                self._constraint('coincidence',closing.EndPoint,pts[0])
                created.append(closing)
            return self._created(created)
        if tool_name == 'catia_sketch_constraint':
            typ = a['type']
            e1 = self._element(a.get('element1',a.get('geometry_index_1')))
            selector2 = a.get('element2',a.get('geometry_index_2'))
            e2 = self._element(selector2) if selector2 is not None else None
            c = self._constraint(typ,e1,e2,a.get('value'))
            return {'constraint':c.Name,'status':self._status()}
        if tool_name == 'catia_sketch_get_geometry':
            out = []
            for i,e in enumerate(items(self._active_sketch.GeometricElements),1):
                entry = {'index':i,'name':e.Name,'type':com_type(e)}
                entry['references'] = [e.Name]
                for suffix,attr in [('start','StartPoint'),('end','EndPoint'),('center','CenterPoint')]:
                    try:
                        if getattr(e,attr) is not None: entry['references'].append(e.Name+'.'+suffix)
                    except Exception: pass
                out.append(entry)
            return {'sketch':self._active_sketch.Name,'geometry':out,'axis_references':['@h','@v','@origin'], 'note':'The absolute-axis container itself is not a constrainable element.'}
        if tool_name == 'catia_set_sketch_constraint':
            c=self._active_sketch.Constraints.Item(a['name'])
            old=c.Dimension.Value
            c.Dimension.Value=a['value']
            status=self._status()
            if not status['all_constraints_satisfied']:
                c.Dimension.Value=old
                restored=self._status()
                raise CADFailure('CONSTRAINTS_UNSATISFIED','Dimension change failed; old value restored.',status=status,restored_status=restored)
            return {'constraint':c.Name,'value':c.Dimension.Value,'status':status}
        if tool_name == 'catia_sketch_status': return self._status()
        if tool_name == 'catia_sketch_axis':
            line = self._element(a['name'])
            if not com_type(line).lower().endswith('line2d'): raise ValueError('Axis must be a straight line.')
            line.Construction = True
            self._active_sketch.CenterLine = line
            return {'sketch':self._active_sketch.Name,'axis':line.Name}
        if tool_name == 'catia_sketch_slot': return self._slot(a)
        raise ValueError(tool_name)

    def _ensure_sketch_open(self):
        if self._active_sketch is None:
            raise CADFailure('NO_OPEN_SKETCH','Use catia_create_sketch or catia_edit_sketch first.')
        if not same(self._document,self.conn.active_document):
            raise CADFailure('STALE_HANDLE','Active document changed; return to the sketch document before continuing.')

    def _open(self, sketch):
        self._active_factory = sketch.OpenEdition()
        self._active_sketch = sketch
        self._document = self.conn.active_document
        self.conn.editing_sketch = sketch
        return {'sketch':sketch.Name,'editing':True}

    def _create_sketch(self, plane):
        if self._active_sketch is not None: raise CADFailure('SKETCH_OPEN','Close the current sketch first.')
        from catia_mcp.reliability import work_body
        part = self.conn.get_active_part()
        key = plane.lower()
        if plane == '@selected_face':
            sel=self.conn.hso
            if sel.Count2 != 1: raise ValueError('Select exactly one planar face in CATIA first.')
            ref=sel.Item2(1).Reference
            from catia_mcp.tools.measurement import MeasurementTools
            measurable=self.conn.active_document.GetWorkbench('SPAWorkbench').GetMeasurable(ref)
            MeasurementTools._out_array(measurable,'GetPlane',9)
        else:
            support = getattr(part.OriginElements, PLANE_MAP[key]) if key in PLANE_MAP else resolve(self.conn,plane)
            ref=part.CreateReferenceFromObject(support)
        body = work_body(self.conn)
        sketch = body.Sketches.Add(ref)
        result = self._open(sketch)
        self._built_by_tools = True
        result.update(body=body.Name,support=plane)
        return result

    def _edit_sketch(self,name):
        if self._active_sketch is not None: raise CADFailure('SKETCH_OPEN','Close the current sketch first.')
        obj = resolve(self.conn,name)
        if not hasattr(obj,'OpenEdition'): raise ValueError('Selected object is not a sketch.')
        self.conn.get_active_part().InWorkObject = obj
        result = self._open(obj)
        self._built_by_tools = False  # pre-existing content: dimensioning is unknown
        return result

    def _close_sketch(self):
        self._ensure_sketch_open()
        sketch = self._active_sketch
        status = self._status()
        sketch.CloseEdition()
        self._active_sketch = self._active_factory = self.conn.editing_sketch = None
        part = self.conn.get_active_part()
        try:
            part.UpdateObject(sketch)
        except Exception as exc:
            raise CADFailure('UPDATE_FAILED',str(exc),sketch=sketch.Name)
        built = getattr(self,'_built_by_tools',False)
        return {'sketch':sketch.Name,'editing':False,'constraints':status,
                'fully_dimensioned':True if built else None,
                'dimensioning_basis':('by construction: every creation tool adds the complete set of driving constraints; '
                                      'CATIA Automation exposes no DOF count' if built else
                                      'sketch was reopened with pre-existing content; dimensioning not verified')}

    def _element(self, selector):
        if selector is None: raise ValueError('An element name or index is required.')
        axis = self._active_sketch.AbsoluteAxis
        if selector in ('@h','@v','@origin'):
            return getattr(axis,{'@h':'HorizontalReference','@v':'VerticalReference','@origin':'Origin'}[selector])
        suffix = None
        if isinstance(selector,str):
            for ending in ('start','end','center'):
                if selector.endswith('.'+ending):
                    selector,suffix = selector[:-(len(ending)+1)],ending
                    break
        geom = self._active_sketch.GeometricElements
        if isinstance(selector,int): e = geom.Item(selector)
        else:
            matches = [x for x in items(geom) if x.Name == selector]
            if len(matches) != 1: raise ValueError('Geometry name missing or ambiguous: '+str(selector))
            e = matches[0]
        if same(e,axis): raise ValueError('Select @h, @v or @origin instead of the axis container.')
        return getattr(e,{'start':'StartPoint','end':'EndPoint','center':'CenterPoint'}[suffix]) if suffix else e

    def _constraint(self, typ, e1, e2=None, value=None):
        codes = {'fix':0,'distance':1,'coincidence':2,'tangent':4,'length':5,'angle':6,'parallel':8,'horizontal':10,'perpendicular':11,'vertical':13,'radius':14,'midpoint':16}
        if typ == 'distance' and e2 is None: typ = 'length'
        dimensional = typ in ('distance','length','angle','radius')
        if dimensional and (value is None or not math.isfinite(value) or value < 0):
            raise ValueError('A finite nonnegative dimensional value is required.')
        if typ in ('distance','angle','coincidence','tangent','parallel','perpendicular','midpoint') and e2 is None:
            raise ValueError('This constraint needs two geometry elements.')
        if typ in ('fix','length','horizontal','vertical','radius') and e2 is not None:
            raise ValueError('This constraint accepts exactly one element.')
        part = self.conn.get_active_part()
        refs = [part.CreateReferenceFromObject(e1)]
        if e2 is not None: refs.append(part.CreateReferenceFromObject(e2))
        constraints = self._active_sketch.Constraints
        c = constraints.AddMonoEltCst(codes[typ],*refs) if len(refs)==1 else constraints.AddBiEltCst(codes[typ],*refs)
        if dimensional:
            c.Mode = 0  # catCstModeDrivingDimension
            c.Dimension.Value = value
        return c

    def _position_axis(self, point, coordinate, which):
        """Dimension a single coordinate: which='x' measures to the V axis, 'y' to the H axis."""
        axis = '@v' if which == 'x' else '@h'
        if abs(coordinate) < 1e-9:
            self._constraint('coincidence',point,self._element(axis))
        else:
            self._constraint('distance',point,self._element(axis),abs(coordinate))

    def _position(self, point, x, y):
        # Distances retain the initial side of the axis. Zero distances use coincidence.
        for coordinate,axis in ((x,'@v'),(y,'@h')):
            if abs(coordinate) < 1e-9:
                self._constraint('coincidence',point,self._element(axis))
            else:
                self._constraint('distance',point,self._element(axis),abs(coordinate))

    def _status(self):
        self._active_sketch.Evaluate()
        result = {'sketch':self._active_sketch.Name,'dof':None,'determination':'unknown',
                  'note':'Automation does not expose a verified full-sketch DOF count here; satisfied constraints alone do not prove full constraint.', 'constraints':[]}
        for c in items(self._active_sketch.Constraints):
            entry = {'name':c.Name,'status_code':int(c.Status)}
            try: entry['type_code']=int(c.Type)
            except Exception: pass
            try: entry['value']=c.Dimension.Value
            except Exception: pass
            result['constraints'].append(entry)
        result['all_constraints_satisfied'] = all(c['status_code']==0 for c in result['constraints'])
        return result

    def _created(self,objects):
        status = self._status()
        if not status['all_constraints_satisfied']:
            raise CADFailure('CONSTRAINTS_UNSATISFIED','Geometry exists but some constraints are unresolved. Inspect before retrying.', elements=[o.Name for o in objects],status=status)
        return {'sketch':self._active_sketch.Name,'elements':[o.Name for o in objects],'constraints':status}

    def _slot(self,a):
        cx,cy,length,width = [a[k] for k in ('cx','cy','length','width')]
        if width <= 0 or length <= width: raise ValueError('Require length > width > 0.')
        f=self._active_factory; r=width/2; d=(length-width)/2
        top=f.CreateLine(cx-d,cy+r,cx+d,cy+r)
        right=f.CreateCircle(cx+d,cy,r,-math.pi/2,math.pi/2)
        bottom=f.CreateLine(cx+d,cy-r,cx-d,cy-r)
        left=f.CreateCircle(cx-d,cy,r,math.pi/2,3*math.pi/2)
        for p,q in ((top.EndPoint,right.EndPoint),(right.StartPoint,bottom.StartPoint),(bottom.EndPoint,left.EndPoint),(left.StartPoint,top.StartPoint)):
            self._constraint('coincidence',p,q)
        for p,q in ((top,right),(right,bottom),(bottom,left),(left,top)):
            self._constraint('tangent',p,q)
        self._constraint('horizontal',top)
        self._constraint('parallel',top,bottom)
        self._constraint('length',top,value=length-width)
        self._constraint('radius',right,value=r)
        self._position(top.StartPoint,cx-d,cy+r)
        return self._created([top,right,bottom,left])
