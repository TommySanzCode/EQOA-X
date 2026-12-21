// @category EQOA
// Static export of the intentionally bounded MCERR frontend analysis window.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.listing.*;
import java.io.*;

public class ExportMcerr extends GhidraScript {
    public void run() throws Exception {
        File out = new File(getScriptArgs()[0]); out.mkdirs();
        DecompInterface d = new DecompInterface(); d.openProgram(currentProgram);
        int n=0,ok=0;
        try(PrintWriter code=new PrintWriter(new File(out,"decompiled.c"),"UTF-8");
            PrintWriter ix=new PrintWriter(new File(out,"functions.tsv"),"UTF-8");
            PrintWriter ins=new PrintWriter(new File(out,"instructions.tsv"),"UTF-8");
            PrintWriter calls=new PrintWriter(new File(out,"calls.tsv"),"UTF-8")) {
            code.println("/* STATIC GHIDRA PSEUDOCODE. Not original or buildable source. */");
            ix.println("address\tname\tbody_bytes\tdecompiled\terror");
            ins.println("address\tbytes\tassembly");
            calls.println("caller\tcallee\tname");
            FunctionIterator fs=currentProgram.getFunctionManager().getFunctions(true);
            while(fs.hasNext()&&!monitor.isCancelled()) {
                Function f=fs.next(); long a=f.getEntryPoint().getOffset();
                if(a<0xa00100L||a>=0xa10000L) continue;
                n++; DecompileResults r=d.decompileFunction(f,30,monitor);
                boolean good=r.decompileCompleted()&&r.getDecompiledFunction()!=null;
                ix.printf("%s\t%s\t%d\t%s\t%s%n",f.getEntryPoint(),f.getName(true),f.getBody().getNumAddresses(),good,r.getErrorMessage().replace('\n',' '));
                if(good) {ok++;code.println("\n/* ===== "+f.getEntryPoint()+" "+f.getName(true)+" ===== */"); code.println(r.getDecompiledFunction().getC());}
                for(Function t:f.getCalledFunctions(monitor))calls.printf("%s\t%s\t%s%n",f.getEntryPoint(),t.getEntryPoint(),t.getName(true));
            }
            InstructionIterator it=currentProgram.getListing().getInstructions(toAddr(0xa00100),true);
            while(it.hasNext()) {Instruction i=it.next();if(i.getAddress().getOffset()>=0xa10000L)break;
                StringBuilder b=new StringBuilder();for(byte v:i.getBytes())b.append(String.format("%02x",v&255));
                ins.printf("%s\t%s\t%s%n",i.getAddress(),b.toString(),i.toString());}
        } finally {d.dispose();}
        try(PrintWriter s=new PrintWriter(new File(out,"summary.txt"),"UTF-8")) {
            s.printf("program=%s%nfunctions=%d%ndecompiled=%d%ncancelled=%s%n",currentProgram.getName(),n,ok,monitor.isCancelled());
            s.println("Only MCERR REL offsets 0x100..0x10000 were exported. This is a bounded analysis window, not a recovered full code boundary.");
        }
        println("MCERR export completed "+ok+"/"+n);
    }
}
