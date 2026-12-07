#!/bin/bash
# Carlin Phase 1 pipeline: Python painter -> 8.60 editor client export -> OTS Creator editor pass -> client data (data/things/ao_carlin)
set -e
R=$(cd "$(dirname "$0")/../../.." && pwd); C=$R/tools/ao/carlin1; T=$R/tools/ao/tiles5
WORK=${WORK:-/workspace/mmo-notes/tiles/carlin1}
cd /workspace/mmo-notes/tiles
PYTHONHASHSEED=0 python3 $C/ao_carlin_p1.py $WORK/out
python3 $T/ao_editor_export.py $WORK/out/things $WORK/editor_client
rm -rf $WORK/otsc; DISPLAY=${DISPLAY:-:98} python3 $C/ao_carlin_otsc.py $WORK/out/things $WORK/editor_client $WORK/otsc > $WORK/otsc_pass.txt
mkdir -p $R/data/things/ao_carlin
cp $WORK/out/things/{Ao.dat,Ao.cwm,items.otb,items.xml} $R/data/things/ao_carlin/
cp $WORK/out/things/carlin_otsc.otbm $R/data/things/ao_carlin/carlin.otbm
cp $WORK/out/things/carlin_otsc-house.xml $R/data/things/ao_carlin/carlin-house.xml
cp $WORK/out/things/aoworld_carlin.lua $R/modules/ao_menu/
grep -c '"found":true' $WORK/otsc_pass.txt | xargs echo "paths found:"; grep validate_map $WORK/otsc_pass.txt
