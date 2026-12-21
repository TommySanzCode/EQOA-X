// Instruction and reference export for the selected EE text ranges.
// @category Frontiers
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.Reference;
import java.nio.file.*;
import java.io.*;

public class ListDisc extends GhidraScript {
    public void run() throws Exception {
        Path dest = Files.createDirectories(Path.of(getScriptArgs()[0]));
        long instructions = 0, references = 0;
        try (var listing = Files.newBufferedWriter(dest.resolve("instructions.tsv"));
             var refs = Files.newBufferedWriter(dest.resolve("references.tsv"))) {
            listing.write("address\tword\tdelay_slot\tinstruction\n");
            refs.write("from\tto\tkind\toperand\tsource\n");
            for (var block: currentProgram.getMemory().getBlocks()) {
                if (!block.getName().endsWith(".text")) continue;
                var it = currentProgram.getListing().getInstructions(
                    new ghidra.program.model.address.AddressSet(block.getStart(), block.getEnd()), true);
                while (it.hasNext()) {
                    monitor.checkCancelled();
                    Instruction ins = it.next();
                    var addr = ins.getAddress();
                    listing.write(addr + "\t" + String.format("%08x",ins.getInt(0)) + "\t" +
                        (ins.isInDelaySlot() ? "1" : "0") + "\t" + ins.toString().replace('\t',' ') + "\n");
                    ++instructions;
                    for (Reference r: ins.getReferencesFrom()) {
                        refs.write(addr + "\t" + r.getToAddress() + "\t" + r.getReferenceType()
                            + "\t" + r.getOperandIndex() + "\t" + r.getSource() + "\n");
                        ++references;
                    }
                }
            }
        }
        Files.writeString(dest.resolve("counts.txt"), "instructions=" + instructions +
            "\nreferences=" + references + "\n");
        println("Instructions " + instructions + ", references " + references);
    }
}
