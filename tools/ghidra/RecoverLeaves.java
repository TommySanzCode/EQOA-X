// Only run on a read-only project. Preserve gaps and guesses separately.
// @category Frontiers
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.program.model.address.AddressSet;
import java.nio.file.*;
import java.io.*;

public class RecoverLeaves extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        Path out = Files.createDirectories(Path.of(args[1]));
        var decomp = new DecompInterface();
        int accepted = 0, skipped = 0;
        if (!decomp.openProgram(currentProgram)) throw new IOException("Cannot open decompiler");
        try (var index = Files.newBufferedWriter(out.resolve("leaves.tsv"));
             var code = Files.newBufferedWriter(out.resolve("leaves.c"));
             var listing = Files.newBufferedWriter(out.resolve("leaves_asm.tsv"))) {
            code.write("/* Supplemental Ghidra hypotheses in previously unlisted bytes. Not source. */\n");
            index.write("module\taddress\tend_exclusive\thint\tresult\n");
            listing.write("address\tword\tdelay_slot\tinstruction\n");
            for (String line: Files.readAllLines(Path.of(args[0]))) {
                monitor.checkCancelled();
                String[] fields = line.split("\t");
                var start = toAddr(Long.parseLong(fields[1], 16));
                var end = toAddr(Long.parseLong(fields[2], 16)).subtract(1);
                String result = "already defined";
                if (getFunctionContaining(start) == null &&
                        (getInstructionAt(start) != null || disassemble(start))) {
                    var fn = createFunction(start,null);
                    result = "body differs from candidate";
                    if (fn != null && fn.getBody().hasSameAddresses(new AddressSet(start,end))) {
                        var r = decomp.decompileFunction(fn,10,monitor);
                        result = "decompiler issue";
                        if (r.decompileCompleted() && r.getDecompiledFunction()!=null) {
                            String body = r.getDecompiledFunction().getC();
                            if (!body.contains("halt_baddata(") && !body.contains("halt_unimplemented(")) {
                                result = body.contains("WARNING:") ? "warning" : "bounded";
                                code.write("\n/* ===== " + start + " " + fields[3] + " ===== */\n" + body + "\n");
                                var it = currentProgram.getListing().getInstructions(fn.getBody(),true);
                                while (it.hasNext()) {
                                    var ins = it.next();
                                    listing.write(ins.getAddress()+"\t"+String.format("%08x",ins.getInt(0))
                                        +"\t"+(ins.isInDelaySlot()?"1":"0")+"\t"+ins+"\n");
                                }
                                ++accepted;
                            }
                        }
                    }
                }
                index.write(line+"\t"+result+"\n");
                if (!result.equals("bounded") && !result.equals("warning")) ++skipped;
            }
        } finally { decomp.dispose(); }
        println("Supplemental candidates exported " + accepted + ", skipped " + skipped);
    }
}
