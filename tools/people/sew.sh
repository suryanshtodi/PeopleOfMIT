#!/bin/bash
# Every step for some garments: bash sew.sh f-tee f-jeans (one Blender for all of them)
. /e/mitgame/env.sh; cd "$(dirname "$0")"; BLENDER="${BLENDER:-/c/Program Files/Blender Foundation/Blender 4.5/blender.exe}"; set -e
python cut.py "$@"; python pose.py down "$@"; "$BLENDER" -b --factory-startup -P drape.py -- "$@" 2>&1 | grep -v "^Blender\|^$\|quit"; python pose.py back "$@"; python pose.py hug "$@"; "$BLENDER" -b --factory-startup -P unwrap.py -- "$@" 2>&1 | grep -v "^Blender\|^$\|quit"
python bake.py "$@"; python parts.py wear "$@"
