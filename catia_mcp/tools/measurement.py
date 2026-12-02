"""Measurement and analysis tools for CATIA V5.

Distance, angle, inertia, bounding box, and part property queries.
"""

from __future__ import annotations

import json
from typing import Any

from catia_mcp.connection import CATIAConnection
from catia_mcp.reliability import CADFailure, resolve


class MeasurementTools:
    """Tools for measurement and analysis in CATIA V5."""

    def __init__(self, connection: CATIAConnection) -> None:
        self.conn = connection

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        return [
            {
                "name": "catia_measure_distance",
                "description": (
                    "Measure the minimum distance between two geometry elements. "
                    "Returns distance in mm."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "element1": {
                            "type": "string",
                            "description": "Name of first element (feature, face, edge, point)",
                        },
                        "element2": {
                            "type": "string",
                            "description": "Name of second element",
                        },
                    },
                    "required": ["element1", "element2"],
                },
            },
            {
                "name": "catia_get_inertia",
                "description": (
                    "Get inertia properties of the active part: volume, surface area, "
                    "center of gravity, mass (if density is defined), moments of inertia."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "density": {
                            "type": "number",
                            "description": "Material density in kg/m3 (optional, for mass calculation)",
                        },
                    },
                },
            },
            {
                "name": "catia_get_bounding_box",
                "description": (
                    "Get the bounding box of the active part. "
                    "Returns min/max coordinates in mm."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
            {
                "name": "catia_get_parameters",
                "description": (
                    "List all user-defined and computed parameters of the active part. "
                    "Includes dimensions, formulas, and design tables."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "filter": {
                            "type": "string",
                            "description": "Optional name filter (partial match)",
                        },
                    },
                },
            },
            {
                "name": "catia_set_parameter",
                "description": (
                    "Set the value of a named parameter in the active part. "
                    "Useful for parametric design modifications."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "name": {
                            "type": "string",
                            "description": "Full parameter name (e.g., 'Part1\\\\Pad.1\\\\FirstLimit\\\\Length')",
                        },
                        "value": {
                            "type": "number",
                            "description": "New value for the parameter",
                        },
                    },
                    "required": ["name", "value"],
                },
            },
            {
                "name": "catia_update_part",
                "description": "Force update/rebuild of the active part. Recalculates all features.",
                "inputSchema": {
                    "type": "object",
                    "properties": {},
                },
            },
        ]

    def execute(self, tool_name: str, arguments: dict[str, Any]) -> str:
        match tool_name:
            case "catia_measure_distance":
                return self._measure_distance(arguments["element1"], arguments["element2"])
            case "catia_get_inertia":
                return self._get_inertia(arguments.get("density"))
            case "catia_get_bounding_box":
                return self._get_bounding_box()
            case "catia_get_parameters":
                return self._get_parameters(arguments.get("filter"))
            case "catia_set_parameter":
                return self._set_parameter(arguments["name"], arguments["value"])
            case "catia_update_part":
                return self._update_part()
            case _:
                raise ValueError(f"Unknown measurement tool: {tool_name}")

    def _measure_distance(self, elem1_name, elem2_name):
        part=self.conn.get_active_part()
        spa=self.conn.active_document.GetWorkbench('SPAWorkbench')
        ref1=part.CreateReferenceFromObject(resolve(self.conn,elem1_name))
        ref2=part.CreateReferenceFromObject(resolve(self.conn,elem2_name))
        distance=spa.GetMeasurable(ref1).GetMinimumDistance(ref2)
        return {'distance_mm':distance,'element1':elem1_name,'element2':elem2_name}

    def _get_inertia(self,density=None):
        part=self.conn.get_active_part(); doc=self.conn.active_document
        body=self.conn.get_active_part_body()
        measurable=doc.GetWorkbench('SPAWorkbench').GetMeasurable(part.CreateReferenceFromObject(body))
        result={'body':body.Name,'volume_mm3':float(measurable.Volume)*1e9,
                'area_mm2':float(measurable.Area)*1e6,'warnings':[]}
        if density is not None:
            if density<=0: raise ValueError('density must be positive kg/m3')
            result['mass_kg']=float(measurable.Volume)*density
            result['density_kg_m3']=density
        # Inertia comes from the Product technological object, NOT Measurable.GetInertia.
        # It represents the entire Part, potentially including multiple bodies.
        try:
            inertia=doc.Product.GetTechnologicalObject('Inertia')
            result['part_mass_kg']=float(inertia.Mass)
            result['part_inertia_scope']='whole Part; not necessarily the selected body'
            result['part_cog_m']=self._out_array(inertia,'GetCOGPosition',3)
            result['part_inertia_kg_m2']=self._out_array(inertia,'GetInertiaMatrix',9)
        except Exception as exc:
            result['warnings'].append('Part inertia array unavailable: '+str(exc))
        return result

    @staticmethod
    def _out_array(obj,method,size):
        # Late-bound pywin32 cannot fill COM out-arrays (live validated 03.10.2026: "Objects for
        # SAFEARRAYS must be sequences"). A one-function VBScript through SystemService.Evaluate can.
        import math
        name='f_'+method
        code=f"Function {name}(m)\n  Dim a({size-1})\n  m.{method} a\n  {name} = a\nEnd Function\n"
        try:
            application=obj.Application
        except Exception:  # e.g. Inertia objects do not expose Application
            import win32com.client
            application=win32com.client.GetActiveObject('CATIA.Application')
        result=application.SystemService.Evaluate(code,0,name,[obj])
        values=[float(x) for x in result]
        if len(values)!=size or not all(math.isfinite(x) for x in values):
            raise RuntimeError("COM did not return a complete finite output array")
        return values

    def _get_bounding_box(self):
        """Experimental exact-axis extrema path. Requires GSD; temporary geometry is removed."""
        import uuid
        if self.conn.editing_sketch is not None:
            raise CADFailure('SKETCH_OPEN','Close the sketch before measuring the bounding box.')
        part=self.conn.get_active_part(); body=self.conn.get_active_part_body()
        if body.Shapes.Count==0: raise CADFailure('MEASUREMENT_FAILED','Body is empty.')
        old=part.InWorkObject; temporary=None; error=None; result=None
        try:
            spa=self.conn.active_document.GetWorkbench('SPAWorkbench')
            factory=part.HybridShapeFactory
            ref=part.CreateReferenceFromObject(body)
            temporary=part.HybridBodies.Add(); temporary.Name='MCP_Measure_'+uuid.uuid4().hex[:8]
            limits=[]
            for axis in range(3):
                vector=[0.,0.,0.];vector[axis]=1.
                direction=factory.AddNewDirectionByCoord(*vector)
                values=[]
                for mode in (0,1):  # catMinimum / catMaximum
                    extreme=factory.AddNewExtremum(ref,direction,mode)
                    temporary.AppendHybridShape(extreme)
                    part.UpdateObject(extreme)
                    measurable=spa.GetMeasurable(part.CreateReferenceFromObject(extreme))
                    coordinate=None
                    for method,size in (('GetPoint',3),('GetCOG',3),('GetPointsOnCurve',9)):
                        try:
                            coordinate=self._out_array(measurable,method,size)[axis]
                            break
                        except Exception: pass
                    if coordinate is None: raise RuntimeError('Extremum point/curve/surface could not be measured.')
                    values.append(coordinate)
                if values[1]<values[0]: raise RuntimeError('Extremum order is inconsistent.')
                limits.append(values)
            result={'body':body.Name,'method':'GSD axis extrema (live validation pending)',
                'min':dict(zip('xyz',[x[0] for x in limits])),
                'max':dict(zip('xyz',[x[1] for x in limits])),
                'dimensions':dict(zip(('length_x','length_y','length_z'),[x[1]-x[0] for x in limits])),
                'units':'mm','note':'Temporary construction geometry was created and removed; document may be marked modified.'}
        except Exception as exc:
            error=CADFailure('MEASUREMENT_FAILED','Bounding box via GSD extrema failed: '+str(exc))
        finally:
            if temporary is not None:
                sel=self.conn.hso
                try:
                    part.InWorkObject=old
                    sel.Clear();sel.Add(temporary);sel.Delete();part.Update()
                except Exception as exc:
                    error=CADFailure('CLEANUP_FAILED','Temporary measurement geometry could not be removed: '+str(exc),temporary_set=temporary.Name)
                finally:sel.Clear()
            else:
                part.InWorkObject=old
        if error: raise error
        return result

    def _get_parameters(self, name_filter: str | None = None) -> str:
        self.conn.ensure_connected()
        part = self.conn.get_active_part()
        params = part.Parameters

        result = []
        for i in range(1, params.Count + 1):
            param = params.Item(i)
            name = param.Name

            if name_filter and name_filter.lower() not in name.lower():
                continue

            info: dict[str, Any] = {"name": name}
            try:
                info["value"] = param.Value
            except Exception:
                info["value"] = "N/A"
            try:
                info["comment"] = param.Comment
            except Exception:
                pass

            result.append(info)

        if not result:
            return "No parameters found" + (f" matching '{name_filter}'" if name_filter else "")
        return json.dumps(result, indent=2, ensure_ascii=False)

    def _set_parameter(self, name: str, value: float) -> str:
        self.conn.ensure_connected()
        part = self.conn.get_active_part()
        params = part.Parameters

        param = params.Item(name)
        old_value = param.Value
        param.Value = value
        part.Update()

        self.conn.refresh_display()
        return f"Parameter '{name}' changed: {old_value} -> {value}"

    def _update_part(self) -> str:
        self.conn.ensure_connected()
        part = self.conn.get_active_part()
        part.Update()
        self.conn.refresh_display()
        return "Part updated successfully"
