#!/bin/bash
cd /d/misc/bench9_zcode
for u in astrapress radar_plus_bpla dmilyaev busargin_r Klychkov_Andrey Shapsha_VV glebnikitin_nn mchs_bryansk mchs_rostov mchs_volgograd; do
  echo "=== VERIFY $u $(date +%H:%M:%S) ==="
  python -I projects/2026-11_ru-terrorism/tools/verify_tg.py "$u"
  echo "=== PULL $u $(date +%H:%M:%S) ==="
  python -I projects/2026-11_ru-terrorism/tools/tg_pull.py "$u" projects/2026-11_ru-terrorism/data/tg/"$u"
done
echo "=== CORE DONE $(date +%H:%M:%S) ==="
