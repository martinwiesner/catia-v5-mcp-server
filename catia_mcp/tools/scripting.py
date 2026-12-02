"""Opt-in trusted Python, approved per exact source hash in a separate local terminal.
This is NOT an OS sandbox. CATIA Automation itself can access files.
"""
import ast
import hashlib
import os
from pathlib import Path
from catia_mcp.reliability import CADFailure

class ScriptTools:
    def __init__(self,conn): self.conn=conn

    def get_tool_definitions(self):
        return [{'name':'catia_run_script','description':
                 'Opt-in trusted Python with catia bound to the connected application. NOT a security sandbox. '
                 'First use action=prepare; show the source to the user, who must approve its hash in a local terminal. '
                 'Requires CATIA_MCP_ENABLE_SCRIPTS=1 set locally before server startup. Set result to JSON-serializable output. '
                 'Imports and private attributes are blocked as accident prevention only.',
                 'inputSchema':{'type':'object','properties':{'code':{'type':'string','maxLength':20000},
                    'action':{'type':'string','enum':['prepare','run']}},'required':['code','action'],'additionalProperties':False}}]

    def execute(self,tool,a):
        if os.environ.get('CATIA_MCP_ENABLE_SCRIPTS')!='1':
            raise CADFailure('SCRIPTS_DISABLED','Set CATIA_MCP_ENABLE_SCRIPTS=1 in the local MCP launch environment to opt in.')
        tree=ast.parse(a['code'])
        for node in ast.walk(tree):
            if isinstance(node,(ast.Import,ast.ImportFrom)) or (isinstance(node,ast.Attribute) and node.attr.startswith('_')):
                raise ValueError('Imports and private attribute access are disabled.')
            if isinstance(node,ast.Name) and node.id in ('open','eval','exec','compile','__import__','globals','locals','getattr','setattr','os','subprocess'):
                raise ValueError('This Python name is disabled: '+node.id)
            if isinstance(node,ast.Attribute) and node.attr in ('SystemService','ExecuteScript','ExecuteProcess'):
                raise ValueError('Process and script launching via CATIA is disabled.')
        digest=hashlib.sha256(a['code'].encode()).hexdigest()
        root=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'CatiaMcpScriptApprovals'
        if a['action']=='prepare':
            return {'sha256':digest,'code_for_user_review':a['code'],
                    'approval_instruction':f'After reviewing this exact code, run scripts/approve_script.py {digest} in a separate local terminal.',
                    'not_sandboxed':True}
        token=root/(digest+'.approved')
        if not token.is_file(): raise CADFailure('CONFIRMATION_REQUIRED','Local per-script approval missing.',sha256=digest)
        token.unlink()  # one use, consumed even on execution failure
        safe={'range':range,'len':len,'str':str,'float':float,'int':int,'bool':bool,'list':list,'dict':dict,'tuple':tuple,'min':min,'max':max,'abs':abs,'enumerate':enumerate}
        scope={'__builtins__':safe,'catia':self.conn.app,'result':None}
        try:
            exec(compile(tree,'<user-approved-catia-script>','exec'),scope,scope)
        finally:
            # Arbitrary model changes invalidate tracked editing references.
            self.conn.target_body=self.conn.target_document=None
        import json
        json.dumps(scope['result'])
        return {'result':scope['result'],'sha256':digest,'geometry_effect_verified':False}
