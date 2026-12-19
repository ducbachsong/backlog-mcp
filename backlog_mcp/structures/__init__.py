"""structures: the things the server holds and works with, one class per module.

Each class keeps its fields private and is read and filled only through its get_ and set_ methods. Backlog's own JSON,
which the server only passes on or trims, is not kept here: it stays a dict.
"""
