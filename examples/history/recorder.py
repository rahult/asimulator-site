"""Minimal concurrent register recorder. Use synthetic values on one machine."""
import json
from pathlib import Path
import threading
import time


class Recorder:
    def __init__(self, initial):
        self.initial = dict(initial)
        self._clock = time.monotonic_ns()
        self._lock = threading.Lock()
        self._ops = []
        self._active = 0

    def _invoke(self, key, kind, argument, fn):
        if key not in self.initial:
            raise ValueError("State the initial value of each key explicitly")
        op = {"key":key, "call":0, "return":None, "action":{kind:argument}}
        with self._lock:
            self._active += 1
            self._ops.append(op)
            op["call"] = time.monotonic_ns() - self._clock
        try:
            result = fn()
            end = time.monotonic_ns() - self._clock
            if kind == "cas":
                if type(result) is not bool:
                    raise TypeError("A completed CAS must return a boolean")
                op["action"]["cas"]["swapped"] = result
            elif kind == "read":
                if result is not None and not isinstance(result, str):
                    raise TypeError("Expected text or null")
                op["action"]["read"] = result
            elif result is not True and result is not None:
                raise TypeError("Record only successful writes and appends")
            op["return"] = end
            return result
        finally:
            # An exception must not turn an ambiguous call into a completed operation.
            with self._lock:
                self._active -= 1

    def read(self, key, fn):
        return self._invoke(key, "read", None, fn)

    def write(self, key, value, fn):
        return self._invoke(key, "write", value, fn)

    def append(self, key, suffix, fn):
        return self._invoke(key, "append", suffix, fn)

    def cas(self, key, expected, replacement, fn):
        return self._invoke(key, "cas", {"from":expected, "to":replacement, "swapped":None}, fn)

    def save(self, path):
        with self._lock:
            if self._active:
                raise RuntimeError("Join all workers before recording the history")
            raw = {"schema_version":1, "initial":self.initial, "operations":self._ops}
            with Path(path).open("x", encoding="utf-8") as out:
                json.dump(raw,out,indent=2)
                out.write("\n")
