"""Read-only import of a selected video from the existing private SSH library."""
import argparse, json, os, shlex, shutil, subprocess, sys
from pathlib import Path
SSH = ['ssh', '-oBatchMode=yes', '-oStrictHostKeyChecking=yes', '-oForwardAgent=no', '-oConnectTimeout=8', 'mini-pc']
LIST = """
import json, os
from pathlib import Path
root=Path.home()/'Videos'
print(json.dumps(sorted([str(p.relative_to(root)),p.stat().st_size,p.stat().st_mtime_ns] for p in root.rglob('*') if p.suffix.lower() in ('.mp4','.m4v') and p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root.resolve()) and not any(part.startswith('.') for part in p.relative_to(root).parts))))
"""
def remote(code,*args):
    return SSH + [shlex.join(['python3','-c',code,*map(str,args)])]
def choose(entries):
    script='on run argv\nset choice to choose from list argv with prompt "Elige un vídeo para guardar en el Mac" with title "Bloodyfin"\nif choice is false then return ""\nreturn item 1 of choice\nend run'
    return subprocess.check_output(['osascript','-e',script,'--',*[r[0] for r in entries]],text=True).rstrip('\n')
READ = """
from pathlib import Path
import shutil,sys
root=(Path.home()/'Videos').resolve()
p=(root/sys.argv[1]).resolve(strict=True)
assert p.is_relative_to(root) and p.is_file() and p.suffix.lower() in ('.mp4','.m4v')
f=p.open('rb')
import os
for phase in range(2):
 st=os.fstat(f.fileno())
 if (st.st_size,st.st_mtime_ns)!=tuple(map(int,sys.argv[2:4])):sys.exit(2)
 if phase==0:
  f.seek(int(sys.argv[4]))
  shutil.copyfileobj(f,sys.stdout.buffer,1024*1024)
"""
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--file')
    parser.add_argument('--dir',default=str(Path.home()/'Movies'/'Bloodyfin'))
    args=parser.parse_args()
    entries=json.loads(subprocess.check_output(remote(LIST)))
    name=args.file or choose(entries)
    if not name:return
    row=next((x for x in entries if x[0]==name),None)
    if not row or Path(name).is_absolute() or '..' in Path(name).parts:sys.exit('Vídeo no encontrado')
    _,size,stamp=row
    root=Path(args.dir).resolve()
    target=root/name
    if not target.resolve().is_relative_to(root) or target.is_symlink():sys.exit('Destino no válido')
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if target.stat().st_size==size and target.stat().st_mtime_ns==stamp:return
        sys.exit('El destino ya existe. Se conserva la copia anterior.')
    partial=target.with_name('.'+target.name+'.'+str(stamp)+'.part')
    if partial.is_symlink():sys.exit('Destino no válido')
    with partial.open('ab') as out:
        import fcntl
        fcntl.flock(out,fcntl.LOCK_EX|fcntl.LOCK_NB)
        start=out.tell()
        if shutil.disk_usage(root).free < size-start+512*1024**2:sys.exit('Falta espacio en el Mac')
        print(f'Guardando {name} ({size/1e6:.0f} MB) desde {start/1e6:.0f} MB…',flush=True)
        subprocess.run(remote(READ,name,size,stamp,start),stdout=out,check=True)
        if out.tell()!=size:sys.exit('Descarga incompleta. Abre otra vez para continuar.')
        os.utime(partial,ns=(stamp,stamp))
        os.link(partial,target)
        partial.unlink()
    print('Copia local lista.')
if __name__=='__main__':main()
