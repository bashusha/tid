#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Probe2: instrumentiruet zapusk yadra — final cmd, branch, env."""
import os
import sys

print("BUILDER_EXE", sys.executable)
print("BUILDER_PREFIX", sys.prefix)
print("ENV_PATH_FIRST3", os.environ.get("PATH", "").split(os.pathsep)[:3])
print("ENV_PYTHONPATH", repr(os.environ.get("PYTHONPATH", "<none>")))
print("ENV_PYTHONHOME", repr(os.environ.get("PYTHONHOME", "<none>")))

import jupyter_client.launcher as jl
import jupyter_client.provisioning.local_provisioner as lp

_orig_launch = jl.launch_kernel


def traced_launch(cmd, **kw):
    print("LAUNCH_CMD0", cmd[0])
    print("LAUNCH_ENV_KEYS", sorted((kw.get("env") or {}).keys()))
    env = kw.get("env") or {}
    print("LAUNCH_ENV_PYTHONPATH", repr(env.get("PYTHONPATH", "<none>")))
    return _orig_launch(cmd, **kw)


jl.launch_kernel = traced_launch
lp.launch_kernel = traced_launch

_orig_pre = lp.LocalProcessKernelProvisioner.pre_launch


async def traced_pre(self, **kwargs):
    print("PROVISIONER_PARENT_TRUTHY", bool(self.parent))
    out = await _orig_pre(self, **kwargs)
    print("PRE_LAUNCH_CMD0", out.get("cmd", ["?"])[0] if isinstance(out, dict) else "?")
    return out


lp.LocalProcessKernelProvisioner.pre_launch = traced_pre

import nbformat
from nbclient import NotebookClient

nb = nbformat.v4.new_notebook()
nb.metadata.update({"kernelspec": {"name": "python3", "language": "python",
                                   "display_name": "Python 3"}})
nb.cells.append(nbformat.v4.new_code_cell(
    "import sys, sqlite3\nprint('KERNEL_EXE', sys.executable)\n"
    "print('SQLITE_OK', sqlite3.sqlite_version)"
))
client = NotebookClient(nb, timeout=120, kernel_name="python3",
                        resources={"metadata": {"path": "/tmp"}})
try:
    client.execute()
    print("EXEC_OK")
    for c in nb.cells:
        for o in c.get("outputs", []):
            if o.get("output_type") == "stream":
                print("CELLOUT", "".join(o.get("text", [])))
except Exception as e:
    print("EXEC_FAIL", type(e).__name__, str(e)[:120])
