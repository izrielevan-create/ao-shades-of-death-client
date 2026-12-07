#!/bin/bash
# v5 pipeline: Python painter -> 8.60 editor client export -> OTS Creator editor pass (houses, dressing, checks) -> client data
set -e
R=$(cd "$(dirname "$0")/../../.." && pwd); T=$R/tools/ao/tiles5
WORK=${WORK:-/workspace/mmo-notes/tiles/v5}
cd /workspace/mmo-notes/tiles
PYTHONHASHSEED=0 python3 $T/ao_v5_world.py $WORK/out
python3 $T/ao_editor_export.py $WORK/out/things $WORK/editor_client
rm -rf $WORK/otsc; python3 $T/ao_otsc_pass.py $WORK/out/things $WORK/editor_client $WORK/otsc > $WORK/otsc_pass.txt
cp $WORK/out/things/{Ao.dat,Ao.cwm,items.otb,items.xml} $R/data/things/ao/
cp $WORK/out/things/street_otsc.otbm $R/data/things/ao/street.otbm
cp $WORK/out/things/street_otsc-house.xml $R/data/things/ao/street-house.xml
cp $WORK/out/things/aoworld_data.lua $R/modules/ao_menu/
grep -c '"found":true' $WORK/otsc_pass.txt | xargs echo "paths found:"; grep validate_map $WORK/otsc_pass.txt
