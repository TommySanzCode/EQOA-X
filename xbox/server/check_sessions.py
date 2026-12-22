"""Run the upstream and Xbox per-session checks against the normal build overlay."""
import json,os,subprocess
from build_world import SERVER_DIR,LOCAL,tools,overlay

def main():
    server=SERVER_DIR
    go,env=tools(False,True)
    changes=json.loads(overlay(server,os.name=='nt').read_text(encoding='utf-8'))
    if os.name=='nt':
        # The unrelated quest timing benchmark uses the Unix-only getrusage.
        changes['Replace'][str(server/'internal/handlers/questmarks_perf_real_test.go')]=''
    probe=LOCAL/'test-sessions.json'
    probe.write_text(json.dumps(changes,indent=2),encoding='utf-8')
    args=[go,'test','-vet=off','-overlay='+str(probe),'-mod=readonly','-run',
          '^Test(XboxSameMillisecond|TheLimiterCounts)','-count=1','-v','./internal/handlers']
    subprocess.run(args,cwd=server,env=env,check=True)
if __name__=='__main__':main()
