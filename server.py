"""Compatibility entry point for older Windows shortcuts."""
from runpy import run_module

if __name__ == "__main__":
    run_module("windows_host", run_name="__main__")
