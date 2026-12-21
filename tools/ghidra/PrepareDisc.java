// Entry hints from SNR1. No changes to instruction bytes.
// @category Frontiers
import ghidra.app.script.GhidraScript;
import ghidra.framework.options.Options;
import java.nio.file.*;

public class PrepareDisc extends GhidraScript {
    public void run() throws Exception {
        Options opts = currentProgram.getOptions("Analyzers");
        for (String name: opts.getOptionNames()) {
            if (name.contains("Decompiler Parameter ID") && !name.contains("."))
                opts.setBoolean(name, false);
            if (name.contains("Use Deprecated Demangler")) opts.setBoolean(name, true);
        }
        if (getScriptArgs().length == 0) return;
        int count = 0;
        for (String line: Files.readAllLines(Path.of(getScriptArgs()[0]))) {
            var pc = toAddr(Long.parseLong(line.split("\t")[0], 16));
            if (!currentProgram.getMemory().getBlock(pc).getName().endsWith(".text"))
                throw new IllegalArgumentException(line);
            currentProgram.getSymbolTable().addExternalEntryPoint(pc);
            ++count;
        }
        println("Registered entry hints: " + count);
    }
}
