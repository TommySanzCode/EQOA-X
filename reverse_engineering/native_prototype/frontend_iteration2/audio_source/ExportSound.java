// @category EQOA
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import java.io.*;
public class ExportSound extends GhidraScript {
 public void run() throws Exception {
  File out=new File(getScriptArgs()[0]);out.mkdirs();
  DecompInterface d=new DecompInterface();d.openProgram(currentProgram);
  try(PrintWriter c=new PrintWriter(new File(out,"decompiled.c"),"UTF-8");PrintWriter f=new PrintWriter(new File(out,"functions.tsv"),"UTF-8");PrintWriter a=new PrintWriter(new File(out,"instructions.tsv"),"UTF-8")) {
   c.println("/* STATIC analysis of original MODULES2/SNDDRV.IRX. Inferred names and types are not original symbols. */");
   f.println("address\tname\tbody_bytes\tdecompiled");
   FunctionIterator it=currentProgram.getFunctionManager().getFunctions(true);
   while(it.hasNext()) {Function x=it.next();DecompileResults r=d.decompileFunction(x,30,monitor);boolean ok=r.decompileCompleted()&&r.getDecompiledFunction()!=null;
    f.printf("%s\t%s\t%d\t%s%n",x.getEntryPoint(),x.getName(),x.getBody().getNumAddresses(),ok);
    if(ok){c.println("\n/* ===== "+x.getEntryPoint()+" "+x.getName()+" ===== */");c.println(r.getDecompiledFunction().getC());}
   }
   InstructionIterator ii=currentProgram.getListing().getInstructions(true);
   a.println("address\tbytes\tassembly");while(ii.hasNext()){Instruction i=ii.next();StringBuilder b=new StringBuilder();for(byte v:i.getBytes())b.append(String.format("%02x",v&255));a.printf("%s\t%s\t%s%n",i.getAddress(),b,i);}
  }finally{d.dispose();}
 }
}
