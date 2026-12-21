// @category EQOA
// Read-only references to selected original task addresses; no disassembly edits.
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.util.*;
public class ExportTaskRefs extends GhidraScript {
    public void run() throws Exception {
        File output=new File(getScriptArgs()[0]);
        if(!output.mkdir())throw new Exception("Fresh output directory required");
        TreeSet<String> functions=new TreeSet<>();
        try(PrintWriter writer=new PrintWriter(new File(output,"references.tsv"),"UTF-8")) {
            writer.println("target\tfrom\tfunction\ttype\tinstruction");
            for(String text:getScriptArgs()[1].split(",")) {
                Address address=toAddr(Long.parseLong(text,16));
                ReferenceIterator references=currentProgram.getReferenceManager().getReferencesTo(address);
                while(references.hasNext()) {
                    Reference reference=references.next();Address from=reference.getFromAddress();
                    Function function=currentProgram.getFunctionManager().getFunctionContaining(from);
                    Instruction instruction=currentProgram.getListing().getInstructionAt(from);
                    if(function!=null)functions.add(function.getEntryPoint().toString());
                    writer.printf("%s\t%s\t%s\t%s\t%s%n",address,from,function==null?"":function.getEntryPoint(),reference.getReferenceType(),instruction==null?"":instruction.toString());
                }
            }
        }
        try(PrintWriter writer=new PrintWriter(new File(output,"function_entries.txt"),"UTF-8")){for(String function:functions)writer.println(function);}
        println("Task reference functions: "+functions.size());
    }
}
