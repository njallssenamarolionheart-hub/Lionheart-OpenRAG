"""Opt-in management of explicitly configured, installed LM Studio models."""
import json
import re
import shutil
import subprocess
from threading import Lock


class ModelManager:
    def __init__(self, managed=None, runner=subprocess.run, executable=None):
        self.managed=dict(managed or {})
        self.runner=runner
        self.executable=executable or shutil.which("lms")
        self.lock=Lock()

    def _run(self,args,timeout):
        if not self.executable:
            raise RuntimeError("LM Studio CLI is unavailable.")
        r=self.runner([self.executable,*args],capture_output=True,text=True,encoding="utf-8",errors="replace",
                      timeout=timeout,check=False)
        if r.returncode:
            raise RuntimeError("Local model command failed. Check LM Studio and memory.")
        return r.stdout

    def loaded(self):
        data=json.loads(self._run(["ps","--json"],15))
        if not isinstance(data,list):
            raise RuntimeError("Unexpected model inventory.")
        return {x["identifier"]:x for x in data}

    def ensure(self,alias):
        if not alias:
            return
        with self.lock:
            models=self.loaded()
            if alias in models:
                if alias in self.managed and models[alias].get("modelKey")!=self.managed[alias]:
                    raise RuntimeError("Loaded alias does not match configured model.")
                return
            if alias not in self.managed:
                raise RuntimeError("Requested local model is not loaded; load it in LM Studio.")
            key=self.managed[alias]
            if not re.fullmatch(r"[\w.-]{1,100}",alias) or not re.fullmatch(r"[\w./-]{1,200}",key) or key.startswith("-"):
                raise ValueError("Invalid model configuration.")
            # CPU-only managed helper, bounded context and idle expiry. Never unload other models.
            self._run(["load",key,"--identifier",alias,"--gpu","off","--context-length","2048",
                       "--parallel","1","--ttl","180","--yes"],120)
            loaded=self.loaded()
            if alias not in loaded or loaded[alias].get("modelKey")!=key:
                raise RuntimeError("Requested model did not become available.")
