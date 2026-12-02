import asyncio
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
from catia_mcp.connection import CATIAConnection
from catia_mcp.reliability import CADFailure, work_body, resolve, update_feature
from catia_mcp.tools.sketcher import SketcherTools
from catia_mcp.tools.part_design import PartDesignTools
from catia_mcp.tools.measurement import MeasurementTools
from catia_mcp.tools.export import ExportTools
from catia_mcp.tools.document import DocumentTools
from catia_mcp.tools.editing import EditingTools
from catia_mcp.tools.scripting import ScriptTools
from catia_mcp.worker import STAWorker

class Collection:
    def __init__(self, seq=()): self.seq=list(seq)
    @property
    def Count(self): return len(self.seq)
    def Item(self,i):
        if isinstance(i,int): return self.seq[i-1]
        return next(e for e in self.seq if e.Name==i)

class Reference:
    def __init__(self,obj): self.obj=obj

class Constraints(Collection):
    def __init__(self): super().__init__(); self.calls=[]
    def add(self,code,*refs):
        assert all(isinstance(r,Reference) for r in refs), 'Raw geometry passed instead of Reference'
        self.calls.append((code,refs))
        c=NS(Name=f'Bedingung.{len(self.calls)}',Dimension=NS(Value=None),Status=0)
        self.seq.append(c); return c
    AddMonoEltCst=add
    AddBiEltCst=add

class Factory:
    def __init__(self): self.n=0
    def obj(self,**kw):
        self.n+=1; return NS(Name=f'Geometrie.{self.n}',**kw)
    def CreatePoint(self,x,y): return self.obj(x=x,y=y)
    def CreateLine(self,x1,y1,x2,y2): return self.obj(StartPoint=self.CreatePoint(x1,y1),EndPoint=self.CreatePoint(x2,y2))
    def CreateClosedCircle(self,x,y,r): return self.obj(CenterPoint=self.CreatePoint(x,y))
    def CreateCircle(self,x,y,r,a,b): return self.obj(StartPoint=self.CreatePoint(0,0),EndPoint=self.CreatePoint(0,0))
    def CreateSpline(self,points): return self.obj()

class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.body=NS(Name='Mein umbenannter Hauptkörper',Sketches=Collection(),Shapes=Collection())
        self.part=NS(MainBody=self.body,Bodies=Collection([self.body]),InWorkObject=NS(Name='Geometrisches Set.1'),
                     CreateReferenceFromObject=Reference,Update=lambda:None,IsUpToDate=lambda obj:True)
        self.doc=NS(Name='Teil1',Part=self.part)
        self.conn=NS(editing_sketch=None,target_body=None,target_document=None,
                     get_active_part=lambda:self.part,get_active_part_body=lambda:self.body,active_document=self.doc,
                     ensure_connected=lambda:None)

    def sketch(self):
        tool=SketcherTools(self.conn); self.sketch_obj=NS(Name='Skizze.7',Constraints=Constraints(),Evaluate=lambda:None,
             AbsoluteAxis=NS(HorizontalReference=NS(Name='H'),VerticalReference=NS(Name='V'),Origin=NS(Name='Ursprung')),
             GeometricElements=Collection())
        tool._active_sketch=self.sketch_obj; tool._active_factory=Factory(); tool._document=self.doc
        return tool

    def test_main_body_switch_independent_of_name(self):
        self.assertIs(work_body(self.conn),self.body)
        self.assertIs(self.part.InWorkObject,self.body)

    def test_no_features_while_sketch_open(self):
        self.conn.editing_sketch=object()
        with self.assertRaisesRegex(CADFailure,'Close the sketch'): work_body(self.conn)

    def test_failed_context_switch(self):
        class RefusingPart:
            MainBody=self.body
            @property
            def InWorkObject(self): return NS(Name='Geometrisches Set.1')
            @InWorkObject.setter
            def InWorkObject(self,value): pass
        self.conn.get_active_part=lambda:RefusingPart()
        with self.assertRaises(CADFailure) as cm: work_body(self.conn)
        self.assertEqual(cm.exception.code,'CONTEXT_SWITCH_FAILED')

    def test_stale_body_rejected(self):
        self.conn.target_body=self.body; self.conn.target_document=NS(Name='other')
        with self.assertRaises(CADFailure) as cm: work_body(self.conn)
        self.assertEqual(cm.exception.code,'STALE_HANDLE')

    def test_constraints_use_correct_enum_and_references(self):
        t=self.sketch(); e1,e2=NS(Name='Linie'),NS(Name='Linie2')
        expected={'fix':0,'distance':1,'coincidence':2,'tangent':4,'length':5,'angle':6,'parallel':8,'horizontal':10,'perpendicular':11,'vertical':13,'radius':14}
        binary={'distance','coincidence','tangent','angle','parallel','perpendicular'}
        for typ,code in expected.items():
            t._constraint(typ,e1,e2 if typ in binary else None,10)
            self.assertEqual(self.sketch_obj.Constraints.calls[-1][0],code)

    def test_default_rectangle_has_dimensions_and_coincidences(self):
        t=self.sketch(); result=t.execute('catia_sketch_rectangle',dict(x1=0,y1=0,x2=100,y2=60))
        codes=[x[0] for x in self.sketch_obj.Constraints.calls]
        self.assertEqual(codes.count(5),2)
        self.assertEqual(codes.count(2),6)
        self.assertEqual(codes.count(10),2); self.assertEqual(codes.count(13),2)
        self.assertEqual(len(result['elements']),4)
        self.assertEqual(result['constraints']['determination'],'unknown')

    def test_constrain_false_is_rejected(self):
        t=self.sketch()
        with self.assertRaises(CADFailure) as cm:
            t.execute('catia_sketch_rectangle',dict(x1=0,y1=0,x2=1,y2=1,constrain=False))
        self.assertEqual(cm.exception.code,'UNCONSTRAINED_NOT_ALLOWED')
        self.assertEqual(self.sketch_obj.Constraints.Count,0); self.assertEqual(t._active_factory.n,0)

    def test_point_is_positioned_by_two_dimensions(self):
        t=self.sketch(); t.execute('catia_sketch_point',dict(x=12,y=7))
        self.assertEqual([c[0] for c in self.sketch_obj.Constraints.calls],[1,1])

    def test_arc_is_fully_dimensioned(self):
        # arc DOF = 5: center (2) + radius + one coordinate each of start and end point
        t=self.sketch(); t.execute('catia_sketch_arc',dict(cx=10,cy=5,radius=15,start_angle=20,end_angle=250))
        codes=[c[0] for c in self.sketch_obj.Constraints.calls]
        self.assertEqual(codes.count(14),1); self.assertEqual(codes.count(1),4); self.assertEqual(len(codes),5)

    def test_closed_spline_points_and_closing_line_are_fixed(self):
        t=self.sketch(); t.execute('catia_sketch_spline',dict(points=[[1,1],[5,2],[9,7]],closed=True))
        codes=[c[0] for c in self.sketch_obj.Constraints.calls]
        self.assertEqual(codes.count(1),6); self.assertEqual(codes.count(2),2)

    def test_closed_sketch_reports_dimensioning_basis(self):
        t=self.sketch(); t._built_by_tools=True; self.sketch_obj.CloseEdition=lambda:None
        self.part.UpdateObject=lambda s:None
        self.assertTrue(t.execute('catia_close_sketch',{})['fully_dimensioned'])
        t=self.sketch(); t._built_by_tools=False; self.sketch_obj.CloseEdition=lambda:None
        self.assertIsNone(t.execute('catia_close_sketch',{})['fully_dimensioned'])

    def _topology(self,kind,n=4):
        return [{'index':i,'name':f'{kind}.{i}','reference':f'ref{i}','center':[float(i),0.0,0.0],'size':1.0,'measurable':None}
                for i in range(1,n+1)]

    def test_fillet_requires_explicit_edges(self):
        t=PartDesignTools(self.conn)
        with patch.object(t,'_edges',return_value=self._topology('Edge')),patch.object(t,'_baseline',return_value=None):
            with self.assertRaises(CADFailure) as cm: t._fillet({'radius':3})
        self.assertEqual(cm.exception.code,'TARGET_REQUIRED')

    def test_fillet_passes_edge_references_not_features(self):
        calls=[]; added=[]
        feature=NS(Name='Kantenverrundung.1',AddObjectToFillet=lambda r:added.append(r))
        self.part.ShapeFactory=NS(AddNewSolidEdgeFilletWithConstantRadius=lambda ref,mode,radius:(calls.append((ref,mode,radius)) or feature))
        t=PartDesignTools(self.conn)
        with patch.object(t,'_edges',return_value=self._topology('Edge')),patch.object(t,'_baseline',return_value=None):
            result=t._fillet({'radius':3,'edge_name':'Edge.2','edge_names':['Edge.3','Edge.2']})
        self.assertEqual(calls,[('ref2',1,3)]); self.assertEqual(added,['ref3'])
        self.assertEqual(result['edges'],['Edge.2','Edge.3'])

    def test_stale_edge_name_is_rejected(self):
        t=PartDesignTools(self.conn)
        with patch.object(t,'_edges',return_value=self._topology('Edge',2)),patch.object(t,'_baseline',return_value=None):
            with self.assertRaises(CADFailure) as cm: t._chamfer({'length':2,'edge_name':'Edge.9'})
        self.assertEqual(cm.exception.code,'OBJECT_NOT_FOUND')

    def test_chamfer_uses_six_argument_signature(self):
        calls=[]; feature=NS(Name='Fase.1')
        self.part.ShapeFactory=NS(AddNewChamfer=lambda *a:(calls.append(a) or feature))
        t=PartDesignTools(self.conn)
        with patch.object(t,'_edges',return_value=self._topology('Edge')),patch.object(t,'_baseline',return_value=None):
            t._chamfer({'length':3,'angle':30,'edge_name':'Edge.1'})
        self.assertEqual(calls,[('ref1',1,1,0,3,30)])

    def test_unsupported_options_are_rejected_not_ignored(self):
        t=PartDesignTools(self.conn)
        with self.assertRaises(CADFailure) as cm: t._mirror({'plane':'yz','feature_name':'Tasche.1'})
        self.assertEqual(cm.exception.code,'UNSUPPORTED_OPTION')
        with self.assertRaises(CADFailure) as cm: t._hole({'diameter':5,'depth':5,'threaded':True})
        self.assertEqual(cm.exception.code,'UNSUPPORTED_OPTION')
        with self.assertRaises(CADFailure) as cm: t._hole({'diameter':5,'depth':5,'type':'countersunk'})
        self.assertEqual(cm.exception.code,'UNSUPPORTED_HOLE_TYPE')

    def test_shell_requires_a_face(self):
        t=PartDesignTools(self.conn)
        with patch.object(t,'_faces',return_value=self._topology('Face')),patch.object(t,'_baseline',return_value=None):
            with self.assertRaises(CADFailure) as cm: t._shell({'thickness':2})
        self.assertEqual(cm.exception.code,'TARGET_REQUIRED')

    def test_pattern_directions_default_to_distinct_axes(self):
        calls=[]; feature=NS(Name='Rechteckmuster.1')
        self.body.Shapes=Collection([NS(Name='Tasche.1')])
        self.part.ShapeFactory=NS(AddNewRectPattern=lambda *a:(calls.append(a) or feature))
        self.part.OriginElements=NS(PlaneXY='xy',PlaneYZ='yz',PlaneZX='zx')
        t=PartDesignTools(self.conn)
        with patch.object(t,'_baseline',return_value=None):
            t._rect_pattern({'dir1_count':2,'dir1_spacing':10,'direction1':'y'})
        # direction 1 = y (plane ZX), direction 2 defaults to x (plane YZ)
        self.assertEqual((calls[0][7].obj,calls[0][8].obj),('zx','yz'))

    def test_circle_radius_driving(self):
        t=self.sketch();t.execute('catia_sketch_circle',dict(radius=12))
        c=self.sketch_obj.Constraints.Item(1)
        self.assertEqual(self.sketch_obj.Constraints.calls[0][0],14)
        self.assertEqual(c.Dimension.Value,12);self.assertEqual(c.Mode,0)

    def test_invalid_rectangle_creates_nothing(self):
        t=self.sketch()
        with self.assertRaises(ValueError): t.execute('catia_sketch_rectangle',dict(x1=0,y1=0,x2=0,y2=2))
        self.assertEqual(t._active_factory.n,0)

    def test_constraint_failure_not_reported_success(self):
        t=self.sketch();self.sketch_obj.Constraints.seq.append(NS(Name='Bad',Status=2))
        with self.assertRaises(CADFailure) as cm:t._created([NS(Name='Circle')])
        self.assertEqual(cm.exception.code,'CONSTRAINTS_UNSATISFIED')

    def test_duplicate_names_rejected(self):
        self.body.Sketches=Collection([NS(Name='Skizze.1'),NS(Name='Skizze.1')])
        with self.assertRaises(CADFailure) as cm:resolve(self.conn,'Skizze.1')
        self.assertEqual(cm.exception.code,'AMBIGUOUS_OBJECT')

    def test_update_failure_not_success(self):
        self.part.IsUpToDate=lambda obj:False
        with self.assertRaises(CADFailure) as cm:update_feature(self.conn,NS(Name='Block.1'))
        self.assertEqual(cm.exception.code,'UPDATE_FAILED')

    def test_no_effect_and_wrong_effect(self):
        for v,code in ((100,'FEATURE_NO_EFFECT'),(90,'WRONG_GEOMETRY_EFFECT')):
            with patch('catia_mcp.reliability.volume',return_value=v):
                with self.assertRaises(CADFailure) as cm:update_feature(self.conn,NS(Name='Block.1'),100,'add')
                self.assertEqual(cm.exception.code,code)

    def test_symmetric_pad_halves_total_height(self):
        feature=NS(Name='Block.1'); calls=[]
        self.part.ShapeFactory=NS(AddNewPad=lambda s,h:(calls.append(h) or feature))
        self.body.Sketches=Collection([NS(Name='Skizze.1')])
        t=PartDesignTools(self.conn)
        with patch.object(t,'_baseline',return_value=None):t._pad({'height':10,'symmetric':True})
        self.assertEqual(calls,[5]); self.assertTrue(feature.IsSymmetric)

    def test_pocket_two_sided_limit(self):
        feature=NS(Name='Tasche.1',FirstLimit=NS(),SecondLimit=NS());self.part.ShapeFactory=NS(AddNewPocket=lambda s,d:feature)
        self.body.Sketches=Collection([NS(Name='Skizze.1')]);t=PartDesignTools(self.conn)
        with patch.object(t,'_baseline',return_value=None): t._pocket({'limit':'through_all','direction':'both'})
        self.assertEqual(feature.FirstLimit.LimitMode,2);self.assertEqual(feature.SecondLimit.LimitMode,2)

    def test_no_fabricated_bbox(self):
        with self.assertRaises(CADFailure) as cm:MeasurementTools(self.conn)._get_bounding_box()
        self.assertEqual(cm.exception.code,'MEASUREMENT_FAILED')

    def test_inertia_units_and_document_workbench(self):
        self.doc.GetWorkbench=lambda n:NS(GetMeasurable=lambda r:NS(Volume=3e-5,Area=.01))
        self.doc.Product=NS()
        data=MeasurementTools(self.conn)._get_inertia(1000)
        self.assertAlmostEqual(data['volume_mm3'],30000)
        self.assertAlmostEqual(data['area_mm2'],10000)
        self.assertAlmostEqual(data['mass_kg'],.03)
        self.assertTrue(data['warnings'])

    def test_screenshot_no_file_fails_even_if_old_output_exists(self):
        self.doc.Activate=lambda:None; self.conn.app=NS();self.conn.active_window=NS(ActiveViewer=NS(CaptureToFile=lambda fmt,path:None))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'old.jpg';p.write_bytes(b'old')
            with self.assertRaises(CADFailure):ExportTools(self.conn)._screenshot(str(p))
            self.assertEqual(p.read_bytes(),b'old')

    def test_screenshot_actual_dimensions(self):
        from PIL import Image
        self.doc.Activate=lambda:None;self.conn.app=NS()
        self.conn.active_window=NS(ActiveViewer=NS(CaptureToFile=lambda fmt,p:Image.new('RGB',(80,40)).save(p)))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.png';result=ExportTools(self.conn)._screenshot(str(p),100,100)
            with Image.open(p) as image:self.assertEqual(image.size,(100,100))
            self.assertEqual(result['native_size'],[80,40])

    def test_script_disabled_by_default(self):
        with patch.dict('os.environ',{},clear=True):
            with self.assertRaises(CADFailure) as cm:ScriptTools(self.conn).execute('catia_run_script',{'code':'result=1','action':'run'})
            self.assertEqual(cm.exception.code,'SCRIPTS_DISABLED')

    def test_schema_names_unique_and_required_declared(self):
        modules=[SketcherTools,PartDesignTools,MeasurementTools,ExportTools,DocumentTools,EditingTools,ScriptTools]
        names=[]
        for cls in modules:
            for d in cls(self.conn).get_tool_definitions():
                json.dumps(d);names.append(d['name'])
                self.assertTrue(set(d['inputSchema'].get('required',[])) <= set(d['inputSchema']['properties']))
        self.assertEqual(len(names),len(set(names)))

class WorkerTests(unittest.IsolatedAsyncioTestCase):
    async def test_serialized_single_thread(self):
        w=STAWorker();seen=[]
        def task():seen.append(threading.get_ident());return len(seen)
        try:
            results=await asyncio.gather(*[w.call(task) for _ in range(5)])
            self.assertEqual(results,[1,2,3,4,5]);self.assertEqual(len(set(seen)),1)
            self.assertNotEqual(seen[0],threading.get_ident())
        finally:w.close()

    async def test_timeout_blocks_followup(self):
        w=STAWorker()
        try:
            with self.assertRaises(CADFailure) as cm:await w.call(lambda:time.sleep(.05),timeout=.001)
            self.assertEqual(cm.exception.code,'COM_TIMEOUT')
            with self.assertRaises(CADFailure) as cm:await w.call(lambda:1)
            self.assertEqual(cm.exception.code,'SESSION_STATE_UNKNOWN')
            await asyncio.sleep(.06)
        finally:w.close()

if __name__=='__main__':unittest.main()

class AdditionalReviewTests(ReliabilityTests):
    # Reuses the same fixtures, but only new tests are retained below by load_tests.
    def test_centered_rectangle_preserves_center_constraint(self):
        t=self.sketch();result=t.execute('catia_sketch_centered_rectangle',{'width':100,'height':60})
        self.assertEqual(len(result['elements']),6)
        codes=[c[0] for c in self.sketch_obj.Constraints.calls]
        self.assertEqual(codes.count(16),1)
        self.assertEqual(codes.count(5),2)

    def test_existing_radius_can_be_changed_without_duplicate_constraint(self):
        t=self.sketch();t.execute('catia_sketch_circle',{'radius':10})
        c=self.sketch_obj.Constraints.Item(1);count=self.sketch_obj.Constraints.Count
        t.execute('catia_set_sketch_constraint',{'name':c.Name,'value':12})
        self.assertEqual(c.Dimension.Value,12);self.assertEqual(self.sketch_obj.Constraints.Count,count)

    def test_bbox_extrema_and_cleanup(self):
        self.body.Shapes=Collection([NS(Name='Block')]);old=self.part.InWorkObject
        temporary=NS(Name='temporary',AppendHybridShape=lambda s:None)
        self.part.HybridBodies=NS(Add=lambda:temporary)
        limits=[[-50,50],[-30,30],[0,5]]
        def extremum(ref,vector,mode):
            axis=list(vector).index(1.0);point=[0.,0.,0.];point[axis]=limits[axis][mode]
            return NS(point=point)
        self.part.HybridShapeFactory=NS(AddNewDirectionByCoord=lambda *v:v,AddNewExtremum=extremum)
        self.part.UpdateObject=lambda x:None
        self.doc.GetWorkbench=lambda n:NS(GetMeasurable=lambda ref:ref.obj)
        deleted=[];sel=NS(Clear=lambda:None,Add=lambda obj:None,Delete=lambda:deleted.append(True));self.conn.hso=sel
        with patch.object(MeasurementTools,'_out_array',side_effect=lambda obj,m,n:obj.point):
            result=MeasurementTools(self.conn)._get_bounding_box()
        self.assertEqual(result['dimensions'],{'length_x':100,'length_y':60,'length_z':5})
        self.assertEqual(deleted,[True]);self.assertIs(self.part.InWorkObject,old)

    def test_bbox_cleanup_failure_is_not_success(self):
        self.body.Shapes=Collection([NS(Name='Block')]);temp=NS(Name='temp',AppendHybridShape=lambda x:None)
        self.part.HybridBodies=NS(Add=lambda:temp)
        self.part.HybridShapeFactory=NS(AddNewDirectionByCoord=lambda *x:(_ for _ in ()).throw(RuntimeError('measurement failed')))
        self.doc.GetWorkbench=lambda n:NS()
        self.conn.hso=NS(Clear=lambda:None,Add=lambda x:None,Delete=lambda:(_ for _ in ()).throw(RuntimeError('locked')))
        with self.assertRaises(CADFailure) as cm:MeasurementTools(self.conn)._get_bounding_box()
        self.assertEqual(cm.exception.code,'CLEANUP_FAILED')

    def test_parameter_recovery_on_update_failure(self):
        feature=NS(Name='Block.1',FirstLimit=NS(Dimension=NS(Value=10)))
        self.body.Shapes=Collection([feature]);calls=[]
        def update():
            calls.append(True)
            if len(calls)==1:raise RuntimeError('bad geometry')
        self.part.Update=update
        with self.assertRaises(CADFailure) as cm:EditingTools(self.conn).execute('catia_set_feature_parameter',{'name':'Block.1','parameter':'FirstLimit.Dimension','value':-2})
        self.assertEqual(cm.exception.code,'UPDATE_FAILED');self.assertEqual(feature.FirstLimit.Dimension.Value,10)

    def test_script_requires_independent_approval(self):
        with tempfile.TemporaryDirectory() as d,patch.dict('os.environ',{'CATIA_MCP_ENABLE_SCRIPTS':'1','LOCALAPPDATA':d}):
            tool=ScriptTools(self.conn);a={'code':'result=1','action':'prepare'}
            r=tool.execute('catia_run_script',a)
            self.assertEqual(len(r['sha256']),64)
            with self.assertRaises(CADFailure) as cm:tool.execute('catia_run_script',{**a,'action':'run'})
            self.assertEqual(cm.exception.code,'CONFIRMATION_REQUIRED')

    def test_new_part_sets_product_partnumber_and_main_body(self):
        self.doc.Product=NS(PartNumber='old');self.conn.documents=NS(Add=lambda kind:self.doc)
        result=json.loads(DocumentTools(self.conn)._new_part('Welle_D20'))
        self.assertEqual(self.doc.Product.PartNumber,'Welle_D20')
        self.assertIs(self.part.InWorkObject,self.body)
        self.assertEqual(result['part_number'],'Welle_D20')

    def test_create_sketch_switches_work_body_and_reports_name(self):
        t=self.sketch();sketch=self.sketch_obj
        t._active_sketch=None
        sketch.OpenEdition=lambda:Factory()
        calls=[]
        def add(ref):
            calls.append(self.part.InWorkObject)
            self.assertIsInstance(ref,Reference)
            return sketch
        self.body.Sketches=NS(Add=add)
        self.part.OriginElements=NS(PlaneXY=NS(Name='XY'))
        result=t._create_sketch('xy')
        self.assertEqual(calls,[self.body]);self.assertEqual(result['sketch'],'Skizze.7')
        self.assertIs(self.conn.editing_sketch,sketch)

    def test_shaft_defines_axis_before_feature_creation(self):
        factory=Factory();state={'closed':False}
        sketch=NS(Name='Skizze.1',Constraints=Constraints(),OpenEdition=lambda:factory,
                  CloseEdition=lambda:state.update(closed=True))
        self.body.Sketches=Collection([sketch])
        feature=NS(Name='Welle.1',FirstAngle=NS(Value=0))
        def add(s):
            self.assertTrue(state['closed']);self.assertTrue(s.CenterLine.Construction)
            return feature
        self.part.ShapeFactory=NS(AddNewShaft=add)
        t=PartDesignTools(self.conn)
        with patch.object(t,'_baseline',return_value=None):t._shaft({'axis':'sketch_h','angle':360})
        self.assertIs(feature.RevoluteAxis.obj,sketch.CenterLine)
        self.assertEqual(feature.FirstAngle.Value,360)


def load_tests(loader, tests, pattern):
    suite=unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(ReliabilityTests))
    suite.addTests(loader.loadTestsFromTestCase(WorkerTests))
    for name in AdditionalReviewTests.__dict__:
        if name.startswith('test_'):suite.addTest(AdditionalReviewTests(name))
    return suite
