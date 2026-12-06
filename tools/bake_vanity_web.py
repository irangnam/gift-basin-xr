# Basin3_Vanity.blend → 퀘스트용으로 굽고 줄여서 Basin3_Web.blend + Vanity_Web.glb
#  · 하부장 + 타일 수반: 하나의 메쉬, 2048 아틀라스 1장 세트(색(AO 살짝 곱함) · 노멀 · ORM)  → 드로우콜 1
#  · 장식 · 소품: 줄인 뒤(데시메이트) 재질별로 합침 → 매트 · 광택 · 가지 카드 · 불꽃 · 유리 = 드로우콜 5
#  · 물 · 표식(GiftDrop · Surface · PropShelf)은 그대로
import bpy, bmesh, os, math, time, array
T0 = time.time()
def log(*a): print('[web %.0fs]' % (time.time() - T0), *a, flush=True)
D = os.path.expanduser('~/PaperRollRack/'); TEXD = D + 'textures/'
RES = int(os.environ.get('BAKE_RES', '4096')); WEB_RES = 2048
bpy.ops.wm.open_mainfile(filepath=D + 'Basin3_Vanity.blend')
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
try:
    pr = bpy.context.preferences.addons['cycles'].preferences
    pr.compute_device_type = 'METAL'; pr.get_devices()
    for d in pr.devices: d.use = True
    sc.cycles.device = 'GPU'
except Exception as e: log('CPU', e)
dg = bpy.context.evaluated_depsgraph_get()
def applied(name):
    o = bpy.data.objects[name]; me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); return me
def select_only(o):
    for x in bpy.context.view_layer.objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
def tris(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)
WEB = bpy.data.collections.new('VanityWeb'); sc.collection.children.link(WEB)
root = bpy.data.objects['Vanity']

# ================================================================ 1) 하부장 + 수반 → Vanity_Shell (아틀라스 굽기)
bm = bmesh.new()
mats = []
for n in ('Vanity_Cabinet', 'Vanity_Basin'):
    o = bpy.data.objects[n]; me = applied(n)
    base = len(mats)
    for s in o.material_slots: mats.append(s.material or bpy.data.materials['M_Vanity_TileWhite'])
    for p in me.polygons: p.material_index += base
    bm.from_mesh(me); bpy.data.meshes.remove(me)
# 바닥에 닿는 아랫면 (안 보임) 삭제
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.9 and f.calc_center_median().z < 0.01], context='FACES')
me = bpy.data.meshes.new('Vanity_Shell'); bm.to_mesh(me); bm.free()
for m in mats: me.materials.append(m)
shell = bpy.data.objects.new('Vanity_Shell', me); WEB.objects.link(shell)
render_uv = me.uv_layers[0]; render_uv.active_render = True; RUV = render_uv.name
bake_uv = me.uv_layers.new(name='UVMap'); me.uv_layers.active = bake_uv
select_only(shell)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0, scale_to_bounds=False)
bpy.ops.object.mode_set(mode='OBJECT')
# 타일(수반) 쪽 UV 를 1.7배 크게 → 2.5cm 모자이크 줄눈이 또렷하게
tile_idx = {i for i, m in enumerate(mats) if 'Tile' in m.name}
uvd = me.uv_layers['UVMap'].data
for p in me.polygons:
    if p.material_index in tile_idx:
        for li in p.loop_indices: uvd[li].uv = uvd[li].uv * 2.4
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.pack_islands(margin=0.004, rotate=True, shape_method='CONCAVE')
bpy.ops.object.mode_set(mode='OBJECT')
log('shell tris', tris(shell))

def newimg(name, noncolor, res=RES):
    im = bpy.data.images.get(name)
    if im: bpy.data.images.remove(im)
    im = bpy.data.images.new(name, res, res, alpha=False, float_buffer=False)
    if noncolor: im.colorspace_settings.name = 'Non-Color'
    return im
tex_nodes = []
for m in mats:
    tn = m.node_tree.nodes.new('ShaderNodeTexImage'); m.node_tree.nodes.active = tn; tex_nodes.append(tn)
# 불꽃 · 유리 · 물은 굽기에서 제외 (AO 그림자는 장식까지 포함)
for o in sc.objects:
    if o.type == 'MESH' and (o.name in ('Vanity_Cabinet', 'Vanity_Basin', 'Vanity_Water') or 'Flame' in o.name or 'Glass' in o.name or o.name.endswith('_Baked')):   # _Baked: 작업 파일의 이전 굽기 결과 (겹치면 그림자 얼룩)
        o.hide_render = True
select_only(shell)
bk = sc.render.bake; bk.use_selected_to_active = False; bk.margin = 10; bk.margin_type = 'EXTEND'
sc.cycles.use_denoising = False
def bake(kind, img, samples):
    for tn in tex_nodes: tn.image = img
    sc.cycles.samples = samples; t = time.time()
    if kind == 'DIFFUSE': bk.use_pass_direct = False; bk.use_pass_indirect = False; bk.use_pass_color = True
    bpy.ops.object.bake(type=kind)
    img.filepath_raw = TEXD + img.name + '.png'; img.file_format = 'PNG'; img.save()
    log('baked', kind, '%.0fs' % (time.time() - t))
I = {}
I['C'] = newimg('T_Vanity_Web_Color', False); bake('DIFFUSE', I['C'], 16)
# 로우폴리 스타일: 노멀 · 거칠기 맵 없음 (평면 음영 + 색 한 장) → 텍스처 1장, 퀘스트 VRAM · 대역폭 ↓
if sc.world: sc.world.light_settings.distance = 0.12
I['A'] = newimg('T_Vanity_Web_AO', True); bake('AO', I['A'], 96)

import numpy as np
def px(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(-1, 4)
A = px(I['A']); C = px(I['C'])
C[:, :3] *= (0.5 + 0.5 * A[:, :1])          # AO 를 색에 구워 넣음 (실시간 그림자 없음)
col = newimg('T_Vanity_Web_ColorAO', False); col.pixels.foreach_set(C.ravel()); col.update()
col.filepath_raw = TEXD + col.name + '.png'; col.file_format = 'PNG'; col.save()
del A, C
w = col.copy(); w.name = col.name + '_2k'; w.scale(WEB_RES, WEB_RES)
w.filepath_raw = TEXD + w.name + '.png'; w.file_format = 'PNG'; w.save()
log('atlas saved')
m = bpy.data.materials.new('M_Vanity_Web'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], out.inputs[0])
tc = nt.nodes.new('ShaderNodeTexImage'); tc.image = w; nt.links.new(tc.outputs[0], b.inputs['Base Color'])
b.inputs['Roughness'].default_value = 0.6
me.materials.clear(); me.materials.append(m)
for p in me.polygons: p.material_index = 0; p.use_smooth = False
me.uv_layers.remove(me.uv_layers[RUV]); me.uv_layers[0].active = True; me.uv_layers[0].active_render = True
for tn, mm in zip(tex_nodes, mats): mm.node_tree.nodes.remove(tn)

# ================================================================ 2) 장식 · 소품: 줄이고 재질별로 합치기
def vcmat(name, rough, metal=0.0, emit=0.0, alpha=1.0, tex=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], out.inputs[0])
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    if tex:
        ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = tex
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1
        nt.links.new(ti.outputs['Color'], mx.inputs['A']); nt.links.new(vc.outputs['Color'], mx.inputs['B'])
        nt.links.new(mx.outputs['Result'], b.inputs['Base Color']); nt.links.new(ti.outputs['Alpha'], b.inputs['Alpha'])
        m.surface_render_method = 'DITHERED'
    else:
        nt.links.new(vc.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        nt.links.new(vc.outputs['Color'], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = emit
    if alpha < 1: b.inputs['Alpha'].default_value = alpha; m.surface_render_method = 'BLENDED'
    return m
GROUPS = {   # 로우폴리 버전: 식물 장식 없음, 소품은 작업 파일에서 이미 줄여 둠
    'Web_DecorMatte': (vcmat('M_Web_Matte', 0.6), {'Decor_Tapers': 1.0, 'Props_Candles': 1.0, 'Props_SnowGlobe_Inside': 1.0}),
    'Web_DecorGloss': (vcmat('M_Web_Gloss', 0.3), {'Props_SnowGlobe_Base': 1.0}),
    'Web_Flames':     (vcmat('M_Web_Flame', 0.5, emit=4.0), {'Decor_TaperFlames': 1.0, 'Props_CandleFlames': 1.0}),
    'Web_Glass':      (vcmat('M_Web_Glass', 0.04, alpha=0.2), {'Props_SnowGlobe_Glass': 1.0}),
}
before = after = 0
for gname, (mat, parts) in GROUPS.items():
    objs = []
    for pn, ratio in parts.items():
        if pn not in bpy.data.objects: log('missing', pn); continue
        me = applied(pn); o = bpy.data.objects.new(pn + '_w', me); WEB.objects.link(o)
        bb = bmesh.new(); bb.from_mesh(me); bmesh.ops.triangulate(bb, faces=bb.faces[:]); bb.to_mesh(me); bb.free()
        before += tris(o)
        if pn == 'Decor_Greenery':                       # 가지 카드 30% 솎기 (알파 겹침 = 퀘스트 필레이트 부담)
            import random; random.seed(7)
            bb = bmesh.new(); bb.from_mesh(me); bb.faces.ensure_lookup_table()
            seen, kill = set(), []
            for f in bb.faces:
                if f in seen: continue
                isl, st = [], [f]; seen.add(f)
                while st:
                    x = st.pop(); isl.append(x)
                    for e in x.edges:
                        for y in e.link_faces:
                            if y not in seen: seen.add(y); st.append(y)
                if random.random() < 0.3: kill += isl
            bmesh.ops.delete(bb, geom=kill, context='FACES'); bb.to_mesh(me); bb.free()
        if ratio < 1:
            select_only(o); d = o.modifiers.new('Dec', 'DECIMATE'); d.ratio = ratio; d.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier='Dec')
        me.materials.clear(); me.materials.append(mat)
        if 'Col' not in me.color_attributes: me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        objs.append(o)
    if not objs: continue
    select_only(objs[0])
    for o in objs: o.select_set(True)
    bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active; j.name = gname; j.data.name = gname
    j.data.color_attributes.active_color = j.data.color_attributes['Col']
    for uvl in list(j.data.uv_layers)[1:]: j.data.uv_layers.remove(uvl)
    if gname != 'Web_Greens':
        for uvl in list(j.data.uv_layers): j.data.uv_layers.remove(uvl)
    after += tris(j); log(gname, tris(j))
log('decor tris', before, '->', after)

# ================================================================ 3) 부모 · 물 정보 · 정리 · 저장
water = bpy.data.objects['Vanity_Water']
import mathutils
cs = [water.matrix_world @ mathutils.Vector(c) for c in water.bound_box]
water['rect_hx'] = (max(c.x for c in cs) - min(c.x for c in cs)) / 2
water['rect_hz'] = (max(c.y for c in cs) - min(c.y for c in cs)) / 2
water['corner_r'] = 0.008
for o in list(WEB.objects):
    mw = o.matrix_world.copy(); o.parent = root; o.matrix_parent_inverse = root.matrix_world.inverted()
KEEP = {'Vanity', 'Vanity_Water', 'Vanity_GiftDrop', 'Vanity_Surface', 'Vanity_PropShelf'} | {o.name for o in WEB.objects}
for o in list(bpy.data.objects):
    if o.name not in KEEP: bpy.data.objects.remove(o, do_unlink=True)
for o in bpy.data.objects: o.hide_render = False; o.hide_set(False)
sc.render.engine = 'BLENDER_EEVEE'
bpy.ops.wm.save_as_mainfile(filepath=D + 'Basin3_Web.blend')
log('saved Basin3_Web.blend')
total = sum(tris(o) for o in bpy.data.objects if o.type == 'MESH'); log('TOTAL tris', total)
for o in bpy.context.view_layer.objects: o.select_set(o.name in KEEP)
bpy.ops.export_scene.gltf(filepath=D + 'Vanity_Web.glb', export_format='GLB', use_selection=True, export_apply=True,
    export_image_format='AUTO', export_lights=False, export_extras=True, export_vertex_color='ACTIVE',
    export_active_vertex_color_when_no_material=True, export_tangents=False)
log('GLB', os.path.getsize(D + 'Vanity_Web.glb') // 1024, 'KB')
log('DONE')
