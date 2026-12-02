"""Basic editing with unambiguous localized names and explicit main-body targeting."""
from catia_mcp.reliability import CADFailure, resolve, context, com_type, items, same

class EditingTools:
    def __init__(self, conn):
        self.conn = conn

    def get_tool_definitions(self):
        def tool(name, description, props=None, required=None):
            return {'name': name, 'description': description, 'inputSchema': {
                'type': 'object', 'properties': props or {}, 'required': required or [], 'additionalProperties': False}}
        name = {'name': {'type': 'string', 'description': 'Exact unique name; @main_body selects the actual main body.'}}
        return [
            tool('catia_get_context', 'Inspect active document, main body and work object.'),
            tool('catia_set_in_work_object', 'Set a body or geometrical set as work object. Solid operations use explicitly selected body or main body.', name, ['name']),
            tool('catia_delete', 'Delete an exact named object. May also delete dependent features; explicit confirmation required.', {**name, 'confirm': {'type': 'boolean'}}, ['name','confirm']),
            tool('catia_rename', 'Rename an exact named feature or sketch.', {**name,'new_name': {'type':'string','minLength':1}}, ['name','new_name']),
            tool('catia_set_visibility', 'Show or hide an exact named object.', {**name,'visible':{'type':'boolean'}}, ['name','visible']),
            tool('catia_set_feature_parameter', 'Set a supported feature parameter in mm or degrees, update and report failure. Paths: FirstLimit.Dimension, SecondLimit.Dimension, FirstAngle, SecondAngle, Diameter.', {**name,'parameter':{'type':'string','enum':['FirstLimit.Dimension','SecondLimit.Dimension','FirstAngle','SecondAngle','Diameter']}, 'value':{'type':'number'}}, ['name','parameter','value']),
        ]

    def execute(self, tool, a):
        conn = self.conn
        if tool == 'catia_get_context':
            return context(conn)
        if conn.editing_sketch is not None:
            raise CADFailure('SKETCH_OPEN', 'Close the sketch before changing model objects.')
        obj = resolve(conn, a['name'])
        part = conn.get_active_part()
        if tool == 'catia_set_in_work_object':
            part.InWorkObject = obj
            if not same(part.InWorkObject, obj):
                raise CADFailure('CONTEXT_SWITCH_FAILED', 'Work object switch was not accepted.')
            is_body = any(same(obj,b) for b in items(part.Bodies))
            conn.target_body = obj if is_body else None
            conn.target_document = conn.active_document if is_body else None
            return context(conn)
        if tool == 'catia_rename':
            obj.Name = a['new_name']
        elif tool == 'catia_set_feature_parameter':
            target = obj
            for field in a['parameter'].split('.'):
                target = getattr(target, field)
            old = target.Value
            target.Value = a['value']
            try:
                part.Update()
                if not part.IsUpToDate(obj):
                    raise RuntimeError('Feature remains out of date')
            except Exception as exc:
                try:
                    target.Value = old
                    part.Update()
                    if not part.IsUpToDate(obj): raise RuntimeError('Restored feature is still out of date')
                except Exception as rollback:
                    raise CADFailure('ROLLBACK_FAILED', str(rollback), original_error=str(exc))
                raise CADFailure('UPDATE_FAILED', str(exc), previous_value_restored=True)
            return {'name': obj.Name,'parameter':a['parameter'],'old_value':old,'value':target.Value,'update_ok':True}
        else:
            sel = conn.hso
            sel.Clear()
            try:
                if tool == 'catia_delete':
                    if not a['confirm']:
                        raise CADFailure('CONFIRMATION_REQUIRED', 'Deletion was not confirmed.')
                    if same(obj, part.MainBody):
                        raise CADFailure('INVALID_ARGUMENT', 'Deleting the main body is not supported.')
                    sel.Add(obj)
                    sel.Delete()
                    conn.target_body = conn.target_document = None
                elif tool == 'catia_set_visibility':
                    sel.Add(obj)
                    sel.VisProperties.SetShow(0 if a['visible'] else 1)
                else:
                    raise ValueError(tool)
            finally:
                sel.Clear()
        part.Update()
        return {'name': a.get('new_name', a['name']), 'operation': tool, 'update_ok': True}
