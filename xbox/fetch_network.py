"""Fetch pinned client TLS and entropy libraries. Ignore all submodules."""
from pathlib import Path
import subprocess
ROOT=Path(__file__).resolve().parent
DEPS=[
 ('bearssl','https://www.bearssl.org/git/BearSSL','7bea48e5e850ab4cafbe68d3765cdaba13a86d6f'),
 ('jitterentropy','https://github.com/smuellerDD/jitterentropy-library.git','e783cf1c450bce4d72f95c9f9c84546a6094976a'),
]
def fetch():
    parent=ROOT/'vendor'
    parent.mkdir(exist_ok=True)
    for name,url,commit in DEPS:
        path=parent/name
        if not path.exists():
            subprocess.run(['git','-c','core.autocrlf=false','clone','--no-checkout',url,path],check=True)
        if not (path/'.git').is_dir():raise RuntimeError('Expected separate library checkout')
        if not (path/'Makefile').exists():
            subprocess.run(['git','-C',path,'-c','core.autocrlf=false','checkout','--detach',commit],check=True)
        rev=subprocess.check_output(['git','-C',path,'rev-parse','HEAD'],text=True).strip()
        if rev!=commit:raise RuntimeError(f'{name} already exists at another commit')
if __name__=='__main__':fetch()
