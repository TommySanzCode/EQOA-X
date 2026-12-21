// @category EQOA
// Explicitly recover original vtable targets missed by automatic discovery.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
public class RecoverSetupCallbacks extends GhidraScript {
    public void run() throws Exception {
        long[] tables={0x483828L,0x4827c0L,0x483518L};
        String[] names={"splash","connect","options"};
        for(int t=0;t<tables.length;t++) for(int slot=4;slot<=0x34;slot+=8) {
            long value=currentProgram.getMemory().getInt(toAddr(tables[t]+slot))&0xffffffffL;
            if(value<0x400100L||value>=0x417000L)continue;
            Address a=toAddr(value); Function f=getFunctionAt(a);
            if(f==null) {disassemble(a);f=createFunction(a,"SETUP_"+names[t]+"_slot_"+Integer.toHexString(slot));}
            println(names[t]+" slot "+Integer.toHexString(slot)+" at "+a+": "+(f==null?"FAILED":f.getName()));
        }
        analyzeChanges(currentProgram);
        runScript("ExportSetup.java",getScriptArgs());
    }
}
