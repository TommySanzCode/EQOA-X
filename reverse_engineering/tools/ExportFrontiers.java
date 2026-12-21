// Export reproducible analysis pseudocode, function metadata, and call graph.
// @category EQOA
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.FunctionIterator;
import ghidra.program.model.mem.MemoryBlock;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.TreeMap;

public class ExportFrontiers extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        File out = new File(args[0]);
        out.mkdirs();
        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);
        int count=0, success=0, failure=0, skipped=0;
        TreeMap<String,Integer> blockCounts=new TreeMap<>();
        try (PrintWriter code = new PrintWriter(new File(out,"decompiled.c"),"UTF-8");
             PrintWriter index = new PrintWriter(new File(out,"functions.tsv"),"UTF-8");
             PrintWriter calls = new PrintWriter(new File(out,"calls.tsv"),"UTF-8");
             PrintWriter excluded = new PrintWriter(new File(out,"outside_text_candidates.tsv"),"UTF-8")) {
            code.println("/* GHIDRA ANALYSIS PSEUDOCODE. Not original source and not buildable C. */");
            code.println("/* Program: "+currentProgram.getName()+"; language: "+currentProgram.getLanguageID()+" */");
            index.println("address\tname\tbody_bytes\tdecompiled\tblock\terror");
            calls.println("caller_address\tcaller_name\tcallee_address\tcallee_name");
            excluded.println("address\tname\tblock\treason");
            FunctionIterator functions = currentProgram.getFunctionManager().getFunctions(true);
            while(functions.hasNext() && !monitor.isCancelled()) {
                Function f=functions.next();
                if(f.isExternal()) continue;
                MemoryBlock block=currentProgram.getMemory().getBlock(f.getEntryPoint());
                if(block==null || !block.getName().endsWith(".text")) {
                    skipped++;
                    excluded.printf("%s\t%s\t%s\tOutside established text section; needs manual classification%n",f.getEntryPoint(),f.getName(true),block==null?"":block.getName());
                    continue;
                }
                count++;
                blockCounts.merge(block.getName(),1,Integer::sum);
                DecompileResults result=decomp.decompileFunction(f,30,monitor);
                boolean ok=result.decompileCompleted() && result.getDecompiledFunction()!=null;
                String error=result.getErrorMessage();
                index.printf("%s\t%s\t%d\t%s\t%s\t%s%n",f.getEntryPoint(),f.getName(true),f.getBody().getNumAddresses(),ok,block.getName(),
                    error==null?"":error.replace('\t',' ').replace('\n',' ').replace('\r',' '));
                if(ok) {
                    success++;
                    code.println("\n/* ===== "+f.getEntryPoint()+" "+f.getName(true)+" ===== */");
                    code.println(result.getDecompiledFunction().getC());
                } else { failure++; }
                for(Function target:f.getCalledFunctions(monitor))
                    calls.printf("%s\t%s\t%s\t%s%n",f.getEntryPoint(),f.getName(),target.getEntryPoint(),target.getName());
                if(count%100==0) { println("Exported "+count+" functions, successful "+success); code.flush(); index.flush(); }
            }
        } finally { decomp.dispose(); }
        try(PrintWriter s=new PrintWriter(new File(out,"summary.txt"),"UTF-8")) {
            s.println("program="+currentProgram.getName());
            s.println("language="+currentProgram.getLanguageID());
            s.println("functions="+count); s.println("decompiled="+success); s.println("failed="+failure);
            s.println("outside_text_candidates_skipped="+skipped);
            for(String block:blockCounts.keySet()) s.println("functions_in_"+block+"="+blockCounts.get(block));
            s.println("cancelled="+monitor.isCancelled());
            s.println("These counts cover discovered functions, not a proof of complete code coverage.");
        }
        println("EQOA export completed: "+success+"/"+count+" functions.");
    }
}
