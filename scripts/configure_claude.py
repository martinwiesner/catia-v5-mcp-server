"""Find the user's existing Claude config and replace only its catia-v5 entry.
Preview by default. --apply backs up the exact file before changing it.
"""
import argparse
import datetime
import json
import os
import shutil
import sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--apply',action='store_true');p.add_argument('--config',type=Path);a=p.parse_args()
if a.config:
    candidates=[a.config]
else:
    candidates=[]
    conventional=Path(os.environ['APPDATA'])/'Claude'/'claude_desktop_config.json'
    if conventional.is_file():candidates.append(conventional)
    packages=Path(os.environ['LOCALAPPDATA'])/'Packages'
    candidates.extend(packages.glob('Claude_*/LocalCache/Roaming/Claude/claude_desktop_config.json'))
if len(candidates)!=1:raise SystemExit('Expected exactly one existing config. Specify --config with its exact path. Nothing changed.')
path=candidates[0]
config=json.loads(path.read_text(encoding='utf-8-sig'))
servers=config.setdefault('mcpServers',{})
if not isinstance(servers,dict):raise SystemExit('mcpServers must be an object; nothing changed.')
entry={'command':str(Path(sys.executable).resolve()),'args':['-m','catia_mcp']}
print('Config:',path)
print('Old CATIA entry:',json.dumps(servers.get('catia-v5'),ensure_ascii=False))
print('New CATIA entry:',json.dumps(entry,ensure_ascii=False))
if not a.apply:raise SystemExit('Preview only. Run again with --apply to write a backup and update this entry.')
backup=path.with_name(path.name+'.backup-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
shutil.copy2(path,backup)
servers['catia-v5']=entry
# Preserve every other preference and MCP entry. Atomic same-directory replace.
import tempfile
fd,tmp=tempfile.mkstemp(prefix='claude-config-',suffix='.json',dir=path.parent)
try:
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(config,f,ensure_ascii=False,indent=2)
    os.replace(tmp,path)
finally:
    if os.path.exists(tmp):os.unlink(tmp)
print('Backup:',backup)
print('Updated. Fully restart Claude Desktop.')
