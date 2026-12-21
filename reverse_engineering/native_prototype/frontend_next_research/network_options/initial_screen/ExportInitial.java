// @category EQOA
// Export bounded NTGUI entry/reference candidates, not a whole-program decompile.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.util.*;

public class ExportInitial extends GhidraScript {
    public void run() throws Exception {
        File out=new File(getScriptArgs()[0]);out.mkdirs();
        TreeMap<Long,Function> selected=new TreeMap<>();
        long[] seeds={0x4c0cb8L,0x4c0d48L,0x4c8140L,0x4c8158L,0x4c8168L,0x4c8178L,0x4c8188L};
        try(PrintWriter refs=new PrintWriter(new File(out,"seed_references.tsv"),"UTF-8")){
            refs.println("seed\tfrom\ttype\tcontaining_function");
            for(long seed:seeds){
                ArrayDeque<Address> queue=new ArrayDeque<>();queue.add(toAddr(seed));
                HashSet<Address> visited=new HashSet<>();int budget=200;
                while(!queue.isEmpty()&&budget-->0){
                    Address addr=queue.remove();if(!visited.add(addr))continue;
                    ReferenceIterator rs=currentProgram.getReferenceManager().getReferencesTo(addr);
                    while(rs.hasNext()){
                        Reference r=rs.next();Address from=r.getFromAddress();
                        Function f=currentProgram.getFunctionManager().getFunctionContaining(from);
                        refs.printf("%08x\t%s\t%s\t%s%n",seed,from,r.getReferenceType(),f==null?"":f.getEntryPoint());
                        if(f!=null)selected.put(f.getEntryPoint().getOffset(),f);
                        else if(visited.size()<30)queue.add(from);
                    }
                }
            }
        }
        try(PrintWriter index=new PrintWriter(new File(out,"all_functions.tsv"),"UTF-8");
            PrintWriter calls=new PrintWriter(new File(out,"all_calls.tsv"),"UTF-8")){
            index.println("address\tname\tbody_bytes");calls.println("caller\tcallee");
            FunctionIterator it=currentProgram.getFunctionManager().getFunctions(true);
            while(it.hasNext()){
                Function f=it.next();long a=f.getEntryPoint().getOffset();
                index.printf("%s\t%s\t%d%n",f.getEntryPoint(),f.getName(true),f.getBody().getNumAddresses());
                for(Function t:f.getCalledFunctions(monitor))calls.printf("%s\t%s%n",f.getEntryPoint(),t.getEntryPoint());
                if(a>=0x100000L&&a<0x104000L)selected.put(a,f);
            }
        }
        DecompInterface d=new DecompInterface();d.openProgram(currentProgram);int ok=0;
        try(PrintWriter code=new PrintWriter(new File(out,"decompiled.c"),"UTF-8");
            PrintWriter index=new PrintWriter(new File(out,"functions.tsv"),"UTF-8");
            PrintWriter ins=new PrintWriter(new File(out,"instructions.tsv"),"UTF-8")){
            code.println("/* Static NTGUI analysis candidates; not original buildable source. */");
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
        println("NTGUI bounded export "+ok+"/"+selected.size());
    }
}
