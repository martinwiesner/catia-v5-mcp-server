"""Explicit context, reference and result contracts. All COM calls belong to the STA worker."""
import uuid

class CADFailure(RuntimeError):
    def __init__(self, code, message, **data):
        super().__init__(message)
        self.code, self.data = code, data

def com_type(obj):
    try:
        return obj._oleobj_.GetTypeInfo().GetDocumentation(-1)[0]
    except Exception:
        return type(obj).__name__

def same(a, b):
    try:
        return a._oleobj_ == b._oleobj_
    except AttributeError:
        return a is b

def items(collection):
    return [collection.Item(i) for i in range(1, collection.Count + 1)]

def tree(part):
    """Traverse semantic collections, never infer types from localized names."""
    def walk(parent):
        for attr in ('Bodies', 'HybridBodies', 'OrderedGeometricalSets', 'Sketches', 'Shapes', 'HybridShapes'):
            try:
                children = items(getattr(parent, attr))
            except Exception:
                continue
            for child in children:
                yield child
                if attr in ('Bodies', 'HybridBodies', 'OrderedGeometricalSets'):
                    yield from walk(child)
    yield from walk(part)

def resolve(conn, name):
    part = conn.get_active_part()
    if name == '@main_body':
        return part.MainBody
    matches = []
    for obj in tree(part):
        if obj.Name == name and not any(same(obj,x) for x in matches):
            matches.append(obj)
    if len(matches) != 1:
        raise CADFailure('AMBIGUOUS_OBJECT' if matches else 'OBJECT_NOT_FOUND',
                         f"Expected one object named {name!r}; found {len(matches)}")
    return matches[0]

def context(conn):
    result = {}
    try:
        doc = conn.active_document
        result['document'] = doc.Name
        part = doc.Part
        result.update(main_body=part.MainBody.Name, in_work_object=part.InWorkObject.Name,
                      in_work_type=com_type(part.InWorkObject),
                      sketch_open=conn.editing_sketch is not None)
    except Exception:
        pass
    return result

def work_body(conn):
    if conn.editing_sketch is not None:
        raise CADFailure('SKETCH_OPEN', 'Close the sketch before creating a solid feature.')
    part = conn.get_active_part()
    body = conn.target_body if conn.target_body is not None else part.MainBody
    # MainBody is the deterministic default; explicit body override is document scoped.
    if conn.target_document is not None and not same(conn.target_document, conn.active_document):
        raise CADFailure('STALE_HANDLE', 'Target body belongs to another document; select it again.')
    part.InWorkObject = body
    if not same(part.InWorkObject, body):
        raise CADFailure('CONTEXT_SWITCH_FAILED', 'CATIA did not activate the requested body.', body=body.Name)
    return body

def volume(conn, body):
    part = conn.get_active_part()
    if body.Shapes.Count == 0:
        return 0.0
    spa = conn.active_document.GetWorkbench('SPAWorkbench')
    return float(spa.GetMeasurable(part.CreateReferenceFromObject(body)).Volume) * 1e9

def update_feature(conn, feature, before=None, effect=None):
    part = conn.get_active_part()
    try:
        part.Update()
        if not part.IsUpToDate(feature):
            raise RuntimeError('Feature remains out of date')
    except Exception as exc:
        raise CADFailure('UPDATE_FAILED', str(exc), feature=feature.Name,
                         recovery='Feature retained for inspection; delete or repair it.') from exc
    data = {'feature': feature.Name, 'feature_type': com_type(feature), 'update_ok': True,
            'geometry_effect_verified': False}
    if before is not None and effect:
        try:
            after = volume(conn, conn.get_active_part_body())
        except Exception as exc:
            data['measurement_warning'] = str(exc)
        else:
            delta = after - before
            data.update(volume_before_mm3=before, volume_after_mm3=after, volume_delta_mm3=delta)
            tol = max(1e-7, abs(before)*1e-9)
            if abs(delta) <= tol:
                raise CADFailure('FEATURE_NO_EFFECT', 'Updated feature changed no measurable volume.', **data)
            if (effect == 'add' and delta < 0) or (effect == 'remove' and delta > 0):
                raise CADFailure('WRONG_GEOMETRY_EFFECT', 'Volume changed in the wrong direction.', **data)
            data['geometry_effect_verified'] = True
    elif effect:
        data['measurement_warning'] = 'Pre-operation volume could not be measured; material effect is unverified.'
    return data

def envelope(tool, data=None, error=None):
    return {'ok': error is None, 'code': getattr(error, 'code', 'COM_ERROR') if error else 'OK',
            'operation_id': str(uuid.uuid4()), 'tool': tool,
            'message': str(error) if error else 'Completed; consult verification fields.',
            'data': getattr(error, 'data', {}) if error else data}
