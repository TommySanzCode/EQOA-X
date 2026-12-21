// @category EQOA
// Read-only reference inventory for a bounded list of original addresses.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
public class ExportReferences extends GhidraScript {
    public void run() throws Exception {
        File out=new File(getScriptArgs()[0]);out.mkdirs();
        try(PrintWriter p=new PrintWriter(new File(out,"references.tsv"),"UTF-8")) {
            p.println("target\tfrom\ttype\tfunction\tassembly");
            for(String item:getScriptArgs()[1].split(",")) {
                Address a=toAddr(Long.parseLong(item,16));
                for(Reference r:getReferencesTo(a)) {
                    Address from=r.getFromAddress();Function f=getFunctionContaining(from);Instruction i=getInstructionAt(from);
                    p.printf("%s\t%s\t%s\t%s\t%s%n",a,from,r.getReferenceType(),f==null?"":f.getEntryPoint(),i==null?"":i.toString());
                }
            }
        }
    }
}
