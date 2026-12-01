import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import ghidra.program.model.listing.Instruction;
import ghidra.program.model.listing.Listing;
import ghidra.program.model.symbol.Reference;
import ghidra.program.model.symbol.ReferenceIterator;
import ghidra.program.model.symbol.ReferenceManager;
import ghidra.program.model.symbol.Symbol;
import ghidra.program.model.symbol.SymbolIterator;
import ghidra.program.model.symbol.SymbolTable;

public class AnalyzeMusicCoverArt extends GhidraScript {
    private void printRefs(String label, long offset) throws Exception {
        Address target = toAddr(offset);
        ReferenceManager refs = currentProgram.getReferenceManager();
        Listing listing = currentProgram.getListing();

        println("");
        println("== " + label + " @ " + target + " ==");

        int count = 0;
        ReferenceIterator it = refs.getReferencesTo(target);
        while (it.hasNext()) {
            Reference ref = it.next();
            Address from = ref.getFromAddress();
            Function fn = getFunctionContaining(from);
            Instruction insn = listing.getInstructionAt(from);
            println("REF from " + from
                + " type=" + ref.getReferenceType()
                + " fn=" + (fn == null ? "<none>" : fn.getName() + " @ " + fn.getEntryPoint())
                + " insn=" + (insn == null ? "<data>" : insn.toString()));
            count++;
        }

        if (count == 0) {
            println("NO direct Ghidra references");
        }
    }

    @Override
    protected void run() throws Exception {
        println("Program: " + currentProgram.getName());
        println("Image base: " + currentProgram.getImageBase());

        printRefs("x-bt/img-img", 0x1249c0);
        printRefs("x-bt/img-thm", 0x1249cc);
        printRefs("avrcp_cmd_enqueue", 0x1249dc);
        printRefs("avrcp_browsing_handle_data_ind", 0x124a47);
        printRefs("avrcp_init", 0x124a66);
        printRefs("avrcp_cover_art_get_image", 0x124a71);
        printRefs("avrcp_cover_art_get_linked_thumbnail", 0x124a8b);

        println("");
        println("== Symbols containing avrcp/cover/img ==");
        SymbolTable symbols = currentProgram.getSymbolTable();
        SymbolIterator sit = symbols.getAllSymbols(true);
        int symCount = 0;
        while (sit.hasNext()) {
            Symbol sym = sit.next();
            String name = sym.getName().toLowerCase();
            if (name.contains("avrcp") || name.contains("cover") || name.contains("img")) {
                println(sym.getName() + " @ " + sym.getAddress()
                    + " type=" + sym.getSymbolType()
                    + " source=" + sym.getSource());
                symCount++;
            }
        }
        if (symCount == 0) {
            println("NO matching symbols");
        }
    }
}
