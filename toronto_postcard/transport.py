"""SSH exchange with bounded response size and no shell interpolation."""

import os
import selectors
import subprocess
import tempfile
import time

from .controls import MAX_MESSAGE, MAX_REPLY


def exchange(command, payload, timeout=30):
    if len(payload) > MAX_MESSAGE:
        raise ValueError('Control upload too large')
    with tempfile.TemporaryFile() as source:
        source.write(payload)
        source.seek(0)
        process = subprocess.Popen(command, stdin=source, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        output = bytearray()
        errors = bytearray()
        deadline = time.monotonic() + timeout
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ, output)
                selector.register(process.stderr, selectors.EVENT_READ, errors)
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(command, timeout)
                    for key, unused in selector.select(min(remaining, 1)):
                        chunk = os.read(key.fileobj.fileno(), 4096)
                        if not chunk:
                            selector.unregister(key.fileobj)
                            continue
                        key.data.extend(chunk)
                        if len(key.data) > MAX_REPLY:
                            raise ValueError('Control response too large')
            process.wait(timeout=max(0.01, deadline - time.monotonic()))
            if process.returncode:
                # Never propagate remote text as commands, paths, or log messages.
                raise subprocess.CalledProcessError(process.returncode, command)
            return bytes(output)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()
            process.stderr.close()
