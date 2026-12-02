"""Run manually after reviewing the exact script displayed by catia_run_script."""
import os
import re
import sys
from pathlib import Path
if len(sys.argv)!=2 or not re.fullmatch('[0-9a-f]{64}',sys.argv[1]):
    raise SystemExit('Usage: python scripts/approve_script.py SHA256')
if input('Have you reviewed the exact code and approve execution with your Windows permissions? Type APPROVE: ')!='APPROVE':
    raise SystemExit('Not approved')
root=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'CatiaMcpScriptApprovals'
root.mkdir(parents=True,exist_ok=True)
(root/(sys.argv[1]+'.approved')).write_text('Approved once by local operator\n')
print('Approved for one execution.')
