from pathlib import Path
import json
from original import Machine
HERE=Path(__file__).resolve().parent
def main():
    m=Machine();result=m.build();(HERE/'probe.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(nodes=len(result['nodes']),events=len(result['events']),instructions=result['original_instructions'],factories=[n['factory']for n in result['nodes']],property_counts=[len(n['properties'])for n in result['nodes']])))
if __name__=='__main__':main()
