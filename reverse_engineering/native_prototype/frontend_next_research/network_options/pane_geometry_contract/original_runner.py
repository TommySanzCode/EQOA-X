"""Original integer pane slices, with original composition executor semantics."""
from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('pane_composition_machine',HERE.parent/'initial_composition_contract/original_runner.py')
composition=importlib.util.module_from_spec(spec);spec.loader.exec_module(composition)
from source_tools import listing
class Machine(composition.Machine):
    def __init__(self,*ranges):
        data,words,_,_=listing()
        # Avoid the inherited constructor's different source module lookup;
        # the original interpreter base accepts a complete checked word map.
        composition.base.Machine.__init__(self,data,{a:w for a,w in words.items()if any(lo<=a<hi for lo,hi in ranges)})
        self.events=[]
