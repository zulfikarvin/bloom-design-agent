#!/usr/bin/env bash
set -euo pipefail

apt-get update
apt-get install -y --no-install-recommends \
    fontconfig \
    fonts-dejavu-core \
    fonts-liberation \
    ca-certificates \
    curl

pip install --no-cache-dir --root-user-action=ignore resvg-py==0.5.0

fc-cache -f -v