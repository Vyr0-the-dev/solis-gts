#!/usr/bin/env python
"""Bootstrap script that runs GhidraPythonSearch.py as a GhidraScript."""

import pyghidra
import os

os.environ["GHIDRA_INSTALL_DIR"] = r"C:\Ghidra\ghidra_12.1.2_PUBLIC"
os.environ["JAVA_HOME"] = r"C:\Program Files\Eclipse Adoptium\jdk-17.0.17.10-hotspot"

pj = pyghidra.open_project(
    r"C:\Users\feaz\AppData\Local\Temp\ghidra_proj",
    "FW"
)

import sys
sys.path.insert(0, r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\scripts")

# Run the search script
result = pyghidra.run_script(
    r"C:\Users\feaz\Desktop\AI PROJECTS\Operation GTS\scripts\ghidra_search.py",
    pj,
    script_args=[],
    echo_stdout=True,
    echo_stderr=True
)

pj.close()
