// @category EQOA
// Export bounded NETCNF entry/reference candidates, not a whole-program decompile.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.util.*;

public class ExportNetSelected extends GhidraScript {
    public void run() throws Exception {
        File out=new File(getScriptArgs()[0]);out.mkdirs();
        TreeMap<Long,Function> selected=new TreeMap<>();
        for(String item:getScriptArgs()[1].split(",")) {
            Address a=toAddr(Long.parseLong(item,16));
            Function f=currentProgram.getFunctionManager().getFunctionAt(a);
            if(f==null) { disassemble(a); f=createFunction(a,null); }
            if(f==null)throw new Exception("No function at "+a);
            selected.put(f.getEntryPoint().getOffset(),f);
            if(getScriptArgs().length>2&&getScriptArgs()[2].equals("calls"))
                for(Function t:f.getCalledFunctions(monitor))selected.put(t.getEntryPoint().getOffset(),t);
        }
        DecompInterface d=new DecompInterface();d.openProgram(currentProgram);int ok=0;
        try(PrintWriter code=new PrintWriter(new File(out,"decompiled.c"),"UTF-8");
            PrintWriter index=new PrintWriter(new File(out,"functions.tsv"),"UTF-8");
            PrintWriter ins=new PrintWriter(new File(out,"instructions.tsv"),"UTF-8")){
            code.println("/* Static NETCNF analysis candidates; not original buildable source. */");
            index.println("address\tname\tbody_bytes\tdecompiled\terror");ins.println("address\tbytes\tassembly");
            for(Function f:selected.values()){
                DecompileResults r=d.decompileFunction(f,15,monitor);
                boolean good=r.decompileCompleted()&&r.getDecompiledFunction()!=null;
                index.printf("%s\t%s\t%d\t%s\t%s%n",f.getEntryPoint(),f.getName(true),f.getBody().getNumAddresses(),good,r.getErrorMessage().replace('\n',' '));
                if(good){++ok;code.println("\n/* ===== "+f.getEntryPoint()+" "+f.getName(true)+" ===== */");code.println(r.getDecompiledFunction().getC());}
                InstructionIterator it=currentProgram.getListing().getInstructions(f.getBody(),true);
                while(it.hasNext()){Instruction i=it.next();StringBuilder bytes=new StringBuilder();
                    for(byte b:i.getBytes())bytes.append(String.format("%02x",b&255));
                    ins.printf("%s\t%s\t%s%n",i.getAddress(),bytes.toString(),i.toString());}
            }
        }finally{d.dispose();}
        println("NETCNF bounded export "+ok+"/"+selected.size());
    }
}
