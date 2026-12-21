// Import recovered SN Systems runtime export names; never infer import addresses.
// @category EQOA
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.mem.MemoryBlock;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;
import java.util.*;
public class ImportSnSymbols extends GhidraScript {
    public void run() throws Exception {
        int labels=0, functions=0, conflicts=0;
        HashSet<Long> named=new HashSet<>();
        for(String line:Files.readAllLines(Path.of(getScriptArgs()[0]))) {
            if(line.startsWith("address") || line.isBlank()) continue;
            String[] parts=line.split("\t",-1);
            long raw=Long.parseUnsignedLong(parts[0],16);
            if(raw==0) continue;
            Address a=toAddr(raw);
            String name=parts[1].replaceAll("[^a-zA-Z0-9_.$]","_");
            if(name.isEmpty() || !currentProgram.getMemory().contains(a)) continue;
            createLabel(a,name,!named.contains(raw),SourceType.IMPORTED); labels++;
            MemoryBlock block=currentProgram.getMemory().getBlock(a);
            if(block!=null && block.isExecute() && block.getName().equals(".text")) {
                Function f=getFunctionAt(a);
                if(f==null && getFunctionContaining(a)==null) {
                    disassemble(a);
                    f=createFunction(a,name);
                }
                if(f!=null && !named.contains(raw)) {
                    f.setName(name,SourceType.IMPORTED); functions++;
                } else if(f==null) conflicts++;
            }
            named.add(raw);
        }
        println("Imported SN names: labels="+labels+", function names="+functions+", interior/code conflicts="+conflicts);
    }
}
