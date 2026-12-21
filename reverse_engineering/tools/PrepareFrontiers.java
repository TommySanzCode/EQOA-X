// @category EQOA
import ghidra.app.script.GhidraScript;
import ghidra.framework.options.Options;
public class PrepareFrontiers extends GhidraScript {
    public void run() throws Exception {
        Options opts=currentProgram.getOptions("Analyzers");
        for(String name:opts.getOptionNames()) {
            if(name.contains("Decompiler Parameter ID") && !name.contains(".")) opts.setBoolean(name,false);
            if(name.contains("Use Deprecated Demangler")) opts.setBoolean(name,true);
        }
    }
}
