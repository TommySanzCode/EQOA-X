// @category EQOA
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import java.io.*;
public class ExportTaskNeighborhood extends GhidraScript {
    public void run() throws Exception {
        File output=new File(getScriptArgs()[0]);if(!output.mkdir())throw new Exception("Fresh output required");
        try(PrintWriter writer=new PrintWriter(new File(output,"functions.tsv"),"UTF-8")){
            writer.println("entry\tname\tmaximum_body_address");
            FunctionIterator functions=currentProgram.getFunctionManager().getFunctions(toAddr(0x117a00),true);
            while(functions.hasNext()){
                Function function=functions.next();if(function.getEntryPoint().getOffset()>=0x118600)break;
                writer.printf("%s\t%s\t%s%n",function.getEntryPoint(),function.getName(),function.getBody().getMaxAddress());
            }
        }
    }
}
