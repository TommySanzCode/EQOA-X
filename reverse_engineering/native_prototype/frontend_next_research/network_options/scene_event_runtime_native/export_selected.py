"""New read-only event-owner exports; preserve all earlier sealed research."""
from pathlib import Path
import importlib.util
HERE=Path(__file__).resolve().parent
prior=HERE.parent/'event_timers_contract/export_selected.py'
spec=importlib.util.spec_from_file_location('scene_event_readonly_export',prior)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
module.HERE=HERE
if __name__=='__main__':module.main()
