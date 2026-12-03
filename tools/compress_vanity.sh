#!/bin/bash
# Vanity_Web.glb (Blender 내보내기) → models/Vanity.glb (퀘스트용 압축)
#   텍스처: 색 · 노멀 = UASTC(+zstd), ORM = ETC1S  → 퀘스트에서 ASTC 로 바로 GPU 압축 (2048 한 장 22MB → 약 5MB VRAM)
#   메쉬: meshopt (위치 · 노멀 · 색 양자화)
# 필요: npm i -g @gltf-transform/cli, KTX-Software(toktx)
set -e
IN=${1:-Vanity_Web.glb}; OUT=${2:-models/Vanity.glb}
gltf-transform dedup "$IN" /tmp/v1.glb
gltf-transform prune /tmp/v1.glb /tmp/v2.glb
gltf-transform uastc /tmp/v2.glb /tmp/v3.glb --slots "{baseColorTexture,normalTexture}" --level 2 --rdo 1 --zstd 18
gltf-transform etc1s /tmp/v3.glb /tmp/v4.glb --slots "{occlusionTexture,metallicRoughnessTexture}" --quality 128
gltf-transform meshopt /tmp/v4.glb "$OUT" --level medium
ls -la "$OUT"
