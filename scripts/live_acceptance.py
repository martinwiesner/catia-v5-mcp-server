"""Local acceptance probe. Starts NO CATIA process; uses only its own new Part.
Run from project root: .venv312/Scripts/python.exe scripts/live_acceptance.py --run
"""
import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from catia_mcp.server import CATIAMCPServer

async def main():
    server=CATIAMCPServer(); created=[]; results=[]
    out=Path('live-results');out.mkdir(exist_ok=True)
    def attach():
        import win32com.client
        server.connection.app=win32com.client.GetActiveObject('CATIA.Application')
        return {'caption':server.connection.app.Caption,'python':sys.version}
    async def call(name,**args):
        def run():
            r=server._execute(name,args)
            if name=='catia_new_part' and r['ok']:created.append(server.connection.active_document)
            return r
        r=await server.worker.call(run)
        results.append(r)
        if not r['ok']:raise RuntimeError(name+': '+r['message'])
        return r['data']
    try:
        results.append({'environment':await server.worker.call(attach)})
        await call('catia_new_part',name='MCP_Test_'+uuid.uuid4().hex[:8])
        # Force the actual starting condition from the user report.
        def geometric_set():
            part=server.connection.get_active_part();group=part.HybridBodies.Add()
            group.Name='MCP_Geometrisches_Set';part.InWorkObject=group
        await server.worker.call(geometric_set)
        await call('catia_create_sketch',plane='xy')
        await call('catia_sketch_centered_rectangle',width=100,height=60)
        await call('catia_close_sketch')
        pad=await call('catia_pad',height=5)
        measured=await call('catia_get_inertia')
        assert abs(measured['volume_mm3']-30000)<.1,measured
        await call('catia_set_feature_parameter',name=pad['feature'],parameter='FirstLimit.Dimension',value=10)
        measured=await call('catia_get_inertia')
        assert abs(measured['volume_mm3']-60000)<.1,measured
        # Symmetric total height test uses its own new document.
        await call('catia_new_part',name='MCP_Symmetric_'+uuid.uuid4().hex[:8])
        await call('catia_create_sketch',plane='xy')
        await call('catia_sketch_centered_rectangle',width=100,height=60)
        await call('catia_close_sketch')
        await call('catia_pad',height=10,symmetric=True)
        measured=await call('catia_get_inertia')
        assert abs(measured['volume_mm3']-60000)<.1,measured
        # Do not duplicate an existing driving radius: draw unconstrained, add R12.
        await call('catia_create_sketch',plane='xy')
        circle=await call('catia_sketch_circle',radius=10,constrain=False)
        await call('catia_sketch_constraint',type='radius',element1=circle['elements'][0],value=12)
        await call('catia_close_sketch')
        await call('catia_screenshot',file_path=str((out/'acceptance.png').resolve()),width=1280,height=720)
        # Optional measurements must remain visible failures rather than abort cleanup.
        results.append(await server.worker.call(lambda:server._execute('catia_get_bounding_box',{})))
        results.append({'core_acceptance':'PASS','visual_check_required':'Check R12 and sketch dimensions in screenshots/CATIA. Shaft, slot, through-all, datum-plane sketches and both locales require additional manual cases.'})
    except Exception as exc:
        results.append({'core_acceptance':'FAIL','error':str(exc)})
    finally:
        def cleanup():
            errors=[]
            for doc in reversed(created):
                try:
                    app=server.connection.app;old=app.DisplayFileAlerts
                    try:
                        app.DisplayFileAlerts=False
                        doc.Close()
                    finally:app.DisplayFileAlerts=old
                except Exception as exc:errors.append(str(exc))
            return errors
        if not server.worker.unknown:
            try:results.append({'cleanup_errors':await server.worker.call(cleanup)})
            except Exception as exc:results.append({'cleanup_error':str(exc)})
        else:results.append({'cleanup':'Skipped: indeterminate COM operation. Close only MCP_Test/MCP_Symmetric documents manually.'})
        (out/'acceptance.json').write_text(json.dumps(results,indent=2,ensure_ascii=False,default=str),encoding='utf-8')
        server.worker.close()
        print('Report: live-results/acceptance.json')
        print('PASS only if core_acceptance is PASS; inspect individual measurement results too.')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',action='store_true');a=parser.parse_args()
    if not a.run:parser.error('Use --run to create and close disposable test Parts in an already running CATIA.')
    asyncio.run(main())
