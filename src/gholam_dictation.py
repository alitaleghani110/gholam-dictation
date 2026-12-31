"""Backward-compatible launcher/import for the previous project entry point."""
import sys
import runpy
if __name__ == "__main__":
    runpy.run_module("gholam_suite",run_name="__main__")
else:
    import gholam_suite
    sys.modules[__name__]=gholam_suite
