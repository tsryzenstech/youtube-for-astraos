#!/bin/bash
# pack.sh OUT.apkg KEY: the app for astraOS. APKG is the tool that packs apps (from the repository of
# astraOS, two folders up beside this one unless something else is said).
set -e; cd "$(dirname "$0")"; "${APKG:-../../astraos/target/release/apkg}" pack app -k "$2" -o "$1"
