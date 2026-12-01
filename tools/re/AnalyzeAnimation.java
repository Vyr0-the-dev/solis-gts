//GhidaScript Find animation_time handler - search for entry struct access
//@category Analysis
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.lang.*;
import ghidra.program.util.*;
import java.util.*;

public class AnalyzeAnimation extends GhidraScript {
    
    @Override
    public void run() throws Exception {
        println("============================================================");
        println("FINDING ANIMATION_TIME HANDLER IN APP MAIN");
        println("============================================================");
        
        AddressFactory af = currentProgram.getAddressFactory();
        AddressSpace ds = af.getDefaultAddressSpace();
        FunctionManager fm = currentProgram.getFunctionManager();
        Memory mem = currentProgram.getMemory();
        Listing listing = currentProgram.getListing();
        
        Address appMainStart = ds.getAddress(0x036000);
        Address appMainEnd = ds.getAddress(0x096200);
        
        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);
        
        // Search for pattern: LDRH Rd, [Rn, #0x0E] or STRH Rd, [Rn, #0x0E]
        // In Thumb, LDRH immediate: 1000 1 1 0 1 Rn Rt imm5>>1
        // For offset 0x0E: imm5 = 14, imm5>>1 = 7
        // Encoding: 1000 1 1 0 1 Rn Rt imm5>>
        // Byte pattern depends on register allocation
        // Let's search for instruction bytes containing offset 14 patterns
        // 0x0E = 14 decimal
        
        // Alternative: search for the frame_count offset (0x10 = 16) 
        // combined with animation_time offset (0x0E = 14)
        // This would catch functions that parse entry structs
        
        println("\n=== SEARCHING FOR ENTRY PARSER FUNCTIONS ===");
        println("Looking for functions that read offsets 0x0E and 0x10 from same base...");
        
        // Find all functions that contain LDRH with #0x0E
        Set<String> funcsWithOffsetE = new HashSet<>();
        Set<String> funcsWithOffset10 = new HashSet<>();
        Map<String, Address> funcAddrs = new HashMap<>();
        
        Address addr = appMainStart;
        while (addr.compareTo(appMainEnd) < 0) {
            try {
                short instr = mem.getShort(addr);
                
                // Check for LDRH or STRH with #0x0E (offset 14)
                // LDRH: 0x8E?? (bits 15-9 = 1000 111)
                // STRH: 0x8C?? (bits 15-9 = 1000 110)
                // But the immediate is divided by 2, so for off 14, imm5>>1=7
                // The bottom 3 bits encode imm5>>1
                // LDRH Rd, [Rn, #imm] = 1000 1 10 1 Rn Rt imm5>>1
                // STRH Rd, [Rn, #imm] = 1000 1 00 1 Rn Rt imm5>>1
                // Wait, let me look at this more carefully.
                
                // Thumb LDRH immediate encoding:
                // 15:11  10:9  8:6  5:3  2:0
                // 10001  11    Rn   Rt   imm5>>1
                // For imm5=14: imm5>>1 = 7 = 0b111
                // For Rn=R1: 0b001
                // For Rt=R0: 0b000
                // = 1000 1110 0100 0111 = 0x8E47
                
                // Actually let me just check if 0x0E appears as a LDRB/LDRH offset
                // The instruction with immediate 0x0E (not shifted) would be:
                // In Thumb2 32-bit, LDR.W Rd, [Rn, #imm12] can have 0x0E
                
                // Simplest approach: search for the raw byte value 0x0E
                // within certain instruction patterns
                
                // LDRH Rd, [Rn, #imm] is a specific pattern
                // Let's check for any instruction where 0x0E is part of the encoding
                
                // Actually for now, let me just search for "0x0E 0x00" patterns
                // near "0x10 0x00" or "0x11 0x00" (frame_count + 1)
                
                addr = addr.add(2);
            } catch (Exception e) {
                addr = addr.add(1);
            }
        }
        
        // === Better approach: Search for functions that call timer APIs ===
        // RTOS timer functions would be referenced by the animation handler
        println("\n=== SEARCHING FOR TIMER/API FUNCTIONS ===");
        
        // Look for common OS delay/timer function patterns
        // In RTL8773E SDK, os_delay or similar would be called
        // Search for known tick values: 100ms = 100 ticks (if 1ms tick)
        // or other common delay patterns
        
        // Search for calls to functions that reference animation timing
        // Let's first find functions that call many different type handlers
        // (the main dispatch loop that parses the watchface)
        
        // Find functions that reference multiple hex constants that look
        // like entry offsets (0x00, 0x02, 0x04, 0x08, 0x0A, 0x0C, 0x0E, 0x10)
        println("\nSearching for offset constants in Thumb instructions...");
        
        // Key: look for LDRB/STRB with offset values that match the entry struct
        // Entry offsets: 0, 2, 4, 8, 10, 12, 14, 16
        // In Thumb, STRB Rd, [Rn, #imm5] uses 5-bit immediate (0-31)
        // Pattern: 1 0 1 1 0 0 0 imm5 Rn Rt (STRB)
        //          1 0 1 1 1 0 0 imm5 Rn Rt (LDRB)
        // imm5 is 5 bits, so valid range is 0-31
        
        int[] entryOffsets = {0x00, 0x02, 0x04, 0x08, 0x0A, 0x0C, 0x0E, 0x10, 0x12};
        Map<String, Set<Integer>> funcOffsets = new HashMap<>();
        
        for (int off : entryOffsets) {
            // For LDRB immediate: encoding starts with 0x7C00 | ...
            // Actually this is getting too complex. Let me use a different approach.
        }
        
        // === APPROACH: Look for functions that handle Type 17 ===
        // The 16 functions that reference Type 17 are the best candidates
        // Let me decompile all of them and look for animation timing logic
        
        println("\n=== DECOMPILING ALL TYPE 17 FUNCTIONS ===");
        long[] t17FuncAddrs = {
            0x00077c02L, 0x00046a70L, 0x0007746cL, 0x0007577aL,
            0x000792dcL, 0x0005fb14L, 0x00060376L, 0x0006b310L,
            0x000757e4L, 0x0005fe20L, 0x00072e14L, 0x0005354eL,
            0x00077a2eL, 0x0006c32eL, 0x0007efa0L, 0x0006b2f4L
        };
        
        for (long addrVal : t17FuncAddrs) {
            Address a = ds.getAddress(addrVal);
            Function func = fm.getFunctionContaining(a);
            if (func == null) {
                println("No function at " + a);
                continue;
            }
            
            println("\n=== " + func.getName() + " @ " + a + " (" + func.getBody().getNumAddresses() + " addr) ===");
            
            DecompileResults res = decomp.decompileFunction(func, 40, monitor);
            if (res != null && res.getHighFunction() != null) {
                String body = res.getDecompiledFunction().getC();
                String[] lines = body.split("\n");
                
                // Look for interesting patterns
                boolean hasTimer = body.contains("0x") || body.contains("100") || 
                                   body.contains("200") || body.contains("500") ||
                                   body.contains("osDelay") || body.contains("task") ||
                                   body.contains("delay") || body.contains("tick") ||
                                   body.contains("sleep") || body.contains("wait");
                
                for (int j = 1; j < lines.length - 1; j++) {
                    String s = lines[j].trim();
                    if (!s.isEmpty()) {
                        println("  " + s);
                    }
                }
            } else {
                String err = res != null ? res.getErrorMessage() : "null";
                println("  ** Decomp failed: " + err + " **");
            }
        }
        
        println("\nDone.");
    }
}
