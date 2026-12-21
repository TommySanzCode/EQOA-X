// @category EQOA
// Bounded static export of the small original EZNETCNF module.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import java.io.*;
public class ExportScanner extends GhidraScript {
    public void run() throws Exception {
        File out=new File(getScriptArgs()[0]);out.mkdirs();
        DecompInterface d=new DecompInterface();d.openProgram(currentProgram);int count=0;
        try(PrintWriter c=new PrintWriter(new File(out,"decompiled.c"),"UTF-8");
            PrintWriter f=new PrintWriter(new File(out,"functions.tsv"),"UTF-8");
            PrintWriter ins=new PrintWriter(new File(out,"instructions.tsv"),"UTF-8")){
            f.println("address\tname\tbody_bytes\tdecompiled");ins.println("address\tbytes\tassembly");
            FunctionIterator it=currentProgram.getFunctionManager().getFunctions(true);
            while(it.hasNext()){
                Function fn=it.next();MemoryBlock b=currentProgram.getMemory().getBlock(fn.getEntryPoint());
                if(fn.isExternal()||b==null||!b.getName().endsWith(".text"))continue;
                if(++count>64)throw new Exception("Bounded scanner export exceeded 64 functions");
                DecompileResults r=d.decompileFunction(fn,15,monitor);
                boolean good=r.decompileCompleted()&&r.getDecompiledFunction()!=null;
                f.printf("%s\t%s\t%d\t%s%n",fn.getEntryPoint(),fn.getName(),fn.getBody().getNumAddresses(),good);
                if(good){c.println("\n/* ===== "+fn.getEntryPoint()+" "+fn.getName()+" ===== */");c.println(r.getDecompiledFunction().getC());}
                InstructionIterator code=currentProgram.getListing().getInstructions(fn.getBody(),true);
                while(code.hasNext()){Instruction i=code.next();StringBuilder bytes=new StringBuilder();
                    for(byte value:i.getBytes())bytes.append(String.format("%02x",value&255));
                    ins.printf("%s\t%s\t%s%n",i.getAddress(),bytes,i);}
            }
        }finally{d.dispose();}
        println("EZNETCNF bounded static export functions="+count);
    }
}
