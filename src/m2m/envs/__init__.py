"""Scripts that run inside a backend's own environment (shared/envs/<name>/).

They are executed as files by that environment's interpreter, exchange data with the core
through files, and never import m2m. Nothing here is imported by the core package.
"""
