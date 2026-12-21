"""Operate only the separate loopback test build made by private_host.py."""
import argparse,os,json,subprocess,time,signal,sys
from pathlib import Path
def directory(root):
    root=Path(root).resolve()
    assert root.parent==Path(__file__).resolve().parent/'runs'
    assert root.name.startswith('local-')
    where=root/'Frontiers-Host'
    assert json.loads((root/'origin.json').read_text())['host']==str(where)
    ini=(where/'host.ini').read_text()
    assert 'bind = 127.0.0.1' in ini and 'port = 30744' in ini and 'lan_discovery = false' in ini
    return where
def run(root,candidate=False):
    where=directory(root)
    pidfile=root/'test.pid'
    stop=root/'stop'
    if pidfile.exists() or stop.exists():raise RuntimeError('Prior session still active')
    with (root/('host-%s.log'%time.time_ns())).open('xb') as log:
        exe=where/('gameserver-updated.exe' if candidate else 'gameserver.exe')
        log.write((exe.name+'\n').encode());log.flush()
        p=subprocess.Popen([exe],cwd=where,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                           stdout=log,stderr=subprocess.STDOUT)
        print('Isolated host started, process',p.pid,flush=True)
        pidfile.write_text(str(p.pid))
        try:
            deadline=time.monotonic()+5400
            while p.poll() is None and not stop.exists() and time.monotonic()<deadline:
                time.sleep(.4)
            if p.poll() is not None:raise RuntimeError(f'Host exited early ({p.returncode}). See test log.')
            # Only request shutdown on the process group we launched.
            try:
                p.send_signal(signal.CTRL_BREAK_EVENT)
                p.wait(timeout=12)
            except (OSError,subprocess.TimeoutExpired):
                # The parent notices its gateway child exiting and calls SaveAll.
                # Select only the child of our own freshly launched private world.
                query="""$entry=Get-CimInstance -ClassName Win32_Process -Filter "ParentProcessId=%d AND Name='session.exe'";
if (($entry|Measure-Object).Count -ne 1 -or $entry.ExecutablePath -ne $env:EQOA_LAB_SESSION) {exit 1}
Stop-Process -Id $entry.ProcessId -ErrorAction Stop""" % p.pid
                subprocess.run(['powershell.exe','-NoProfile','-Command',query],check=True,
                    env=dict(os.environ,EQOA_LAB_SESSION=str(where/'session.exe')))
                p.wait(timeout=45)
            print('World stopped',p.returncode,flush=True)
        finally:
            if p.poll() is not None:
                pidfile.unlink(missing_ok=True)
                stop.unlink(missing_ok=True)
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    directory(root)
    if len(sys.argv)>2 and sys.argv[2]=='stop':
        if not (root/'test.pid').exists():raise SystemExit('No private run')
        (root/'stop').touch()
    else:run(root,'--candidate' in sys.argv)
