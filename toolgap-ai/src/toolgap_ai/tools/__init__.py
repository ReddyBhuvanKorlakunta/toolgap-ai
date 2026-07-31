"""Namespace package reserved for statically shipped tool add-ons.

Dynamically *generated* and approved tools are written to the runtime
`.toolgap/tools/` directory (outside the package, see core.service), not
here -- this keeps generated code out of version control and out of the
importable package tree.
"""
