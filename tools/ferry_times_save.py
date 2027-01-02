"""Commit and push data/ferries from a GitHub job."""
import os, subprocess, time
def save(msg):
    if not os.environ.get('GITHUB_ACTIONS'):return
    subprocess.run(['git','add','data/ferries'],check=True)
    if subprocess.run(['git','diff','--cached','--quiet']).returncode==0:return
    subprocess.run(['git','commit','-qm',msg],check=True)
    for k in range(6):
        if subprocess.run('git pull -q --rebase && git push -q',shell=True).returncode==0:return
        time.sleep(10+20*k)
    raise SystemExit('could not save')
