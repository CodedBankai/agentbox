#!/usr/bin/env bash
set -euo pipefail

if ! python3 -c 'import yaml' >/dev/null 2>&1; then
    sudo apt-get update
    sudo apt-get install -y python3 python3-yaml
fi

if ! docker image inspect python:3.12-slim >/dev/null 2>&1; then
    docker pull python:3.12-slim
fi
