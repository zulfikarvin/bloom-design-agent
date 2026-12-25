# sandbox/__init__.py
from managed_deepagents import define_sandbox

sandbox = define_sandbox(
    docker_image="python:3.12-slim-bookworm",
    default_timeout=300,
    idle_ttl_seconds=1800,
)
