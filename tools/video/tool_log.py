"""A video tool's log: its lines on stdout, which run_scene.sh picks out of the run's log by their prefix. Each logger
has its own handler, since Kivy takes over the root logger. Imports nothing of the app."""
import logging
import sys


def tool_log(name: str, line: str = "[%(name)s] %(message)s") -> logging.Logger:
    log = logging.getLogger(name)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(line))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False
    return log
