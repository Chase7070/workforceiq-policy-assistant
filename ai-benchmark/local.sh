#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
export HOME="$PWD/state" OLLAMA_MODELS="$PWD/state/models"
export OLLAMA_NO_CLOUD=1 OLLAMA_HOST=127.0.0.1:11434 OLLAMA_CONTEXT_LENGTH=8192 OLLAMA_NUM_PARALLEL=1 OLLAMA_KEEP_ALIVE=5m
mkdir -p "$HOME" "$OLLAMA_MODELS"
# Use a copy of Ollama in ./runtime if there is one, otherwise the installed one.
if [ -x ./runtime/ollama ]; then exec ./runtime/ollama "$@"; fi
exec ollama "$@"
