import bpy, os, sys

BASE = '/Users/DanielVargas/Desktop/elizabeth-twp-git'
LOG = os.path.join(BASE, 'git_recover_opt2.log')
RENDERS = os.path.join(BASE, 'renders')
EXPORTS = os.path.join(BASE, 'exports')

_f = open(LOG, 'w', buffering=1)
class _Tee:
    def write(self, s):
        sys.__stdout__.write(s); _f.write(s)
    def flush(self):
        try: sys.__stdout__.flush()
        except Exception: pass
        _f.flush()
sys.stdout = _Tee()
sys.stderr = _Tee()

try:
    bpy.ops.wm.open_mainfile(filepath=os.path.join(BASE, 'elizabeth_twp_datacenter_opt2.blend'))
    scene = bpy.context.scene

    prefs = bpy.context.preferences
    cprefs = prefs.addons['cycles'].preferences
    cprefs.compute_device_type = 'METAL'
    cprefs.refresh_devices()
    for d in cprefs.devices:
        d.use = True
    scene.cycles.device = 'GPU'
    try:
        scene.cycles.metalrt = True
    except Exception:
        pass
    scene.render.resolution_x = 3840
    scene.render.resolution_y = 2160
    scene.render.resolution_percentage = 100
    scene.cycles.samples = 128
    print('[Recover] Scene loaded; Metal GPU configured; 3840x2160 @ 128 samples', flush=True)

    rings = bpy.data.collections['08_Noise_and_Setback_Overlays']
    protos = bpy.data.collections['00_Tree_Prototypes_Hidden']
    forest = bpy.data.objects['Peninsula_Hills_Forest_GN']
    berm = bpy.data.objects['Langan_20ft_High_100ft_Wide_Berm']

    win = bpy.context.window_manager.windows[0]
    area3d = None
    for a in win.screen.areas:
        if a.type == 'VIEW_3D':
            area3d = a
            break
    if area3d is None:
        cands = [a for a in win.screen.areas if a.type != 'CONSOLE']
        area3d = max(cands, key=lambda a: a.width * a.height)
        area3d.type = 'VIEW_3D'
    region = next((r for r in area3d.regions if r.type == 'WINDOW'), None)
    meshes = [o for o in scene.objects if o.type == 'MESH']
    if meshes:
        bpy.context.view_layer.objects.active = meshes[0]
    print('[Recover] VIEW_3D override area ready; active object set', flush=True)

    prev_rings_vp, prev_rings_rd = rings.hide_viewport, rings.hide_render
    rings.hide_viewport = True
    rings.hide_render = True
    protos.hide_viewport = True
    protos.hide_render = True

    glb = os.path.join(EXPORTS, 'elizabeth_twp_datacenter_opt2.glb')
    print('[Recover] Writing GLB: ' + glb, flush=True)
    with bpy.context.temp_override(window=win, area=area3d, region=region):
        bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_visible=True,
                                  export_apply=False, export_gn_mesh=True,
                                  export_gpu_instances=True, export_materials='EXPORT',
                                  export_image_format='AUTO', export_cameras=True,
                                  export_lights=False, export_yup=True)
    print('[Recover] GLB saved (%.1f MB)' % (os.path.getsize(glb) / 1048576.0), flush=True)

    prev_forest_vp = forest.hide_viewport
    forest.hide_viewport = True
    berm_mod = berm.modifiers.get('GN_Berm_Tree_Screen')
    prev_berm_mod = berm_mod.show_viewport if berm_mod else True
    if berm_mod:
        berm_mod.show_viewport = False
    sat_mat = bpy.data.materials.get('Mat_ESRI_Satellite_4K')
    saved_base_from = None
    if sat_mat and sat_mat.use_nodes:
        nt_s = sat_mat.node_tree
        bsdf_s = nt_s.nodes.get('Principled BSDF')
        tex_s = next((n for n in nt_s.nodes if n.type == 'TEX_IMAGE'), None)
        if bsdf_s and tex_s and bsdf_s.inputs['Base Color'].links:
            saved_base_from = bsdf_s.inputs['Base Color'].links[0].from_socket
            nt_s.links.new(tex_s.outputs['Color'], bsdf_s.inputs['Base Color'])
    fbx = os.path.join(EXPORTS, 'elizabeth_twp_datacenter_opt2.fbx')
    print('[Recover] Writing FBX: ' + fbx, flush=True)
    try:
        with bpy.context.temp_override(window=win, area=area3d, region=region):
            bpy.ops.export_scene.fbx(filepath=fbx, use_visible=True,
                                     object_types={'MESH', 'CAMERA'},
                                     use_mesh_modifiers=True, mesh_smooth_type='FACE',
                                     path_mode='COPY', embed_textures=True, bake_anim=False,
                                     apply_scale_options='FBX_SCALE_ALL',
                                     axis_forward='-Z', axis_up='Y')
    finally:
        if sat_mat and sat_mat.use_nodes and saved_base_from is not None:
            nt_s = sat_mat.node_tree
            bsdf_s = nt_s.nodes.get('Principled BSDF')
            if bsdf_s:
                nt_s.links.new(saved_base_from, bsdf_s.inputs['Base Color'])
    print('[Recover] FBX saved (%.1f MB)' % (os.path.getsize(fbx) / 1048576.0), flush=True)
    if berm_mod:
        berm_mod.show_viewport = prev_berm_mod
    forest.hide_viewport = prev_forest_vp
    rings.hide_viewport = prev_rings_vp
    rings.hide_render = prev_rings_rd

    haze = None
    trees = []
    cng = getattr(scene, 'compositing_node_group', None)
    if cng:
        trees.append(cng)
    if getattr(scene, 'node_tree', None):
        trees.append(scene.node_tree)
    trees += list(bpy.data.node_groups)
    for t in trees:
        for n in t.nodes:
            if getattr(n, 'operation', '') == 'MULTIPLY' and n.inputs[0].links:
                if n.inputs[0].links[0].from_socket.name == 'Mist':
                    haze = n
                    break
        if haze:
            break
    print('[Recover] Haze node found: %s' % (haze is not None), flush=True)

    VIEWS = [
        ('Cam_01_Aerial_Overview', 'raw_01_aerial_overview_opt2_hq.png', 0.19),
        ('Cam_02_Nearest_Home_Sightline', 'raw_02_nearest_home_sightline_opt2_hq.png', 0.14),
        ('Cam_03_Noise_Contours_TopDown', 'raw_03_noise_contours_topdown_opt2_hq.png', 0.00),
        ('Cam_04_Power_and_Berm_Closeup', 'raw_04_power_and_berm_closeup_opt2_hq.png', 0.16),
    ]
    rings.hide_render = True
    import time
    for cam_name, fname, haze_fac in VIEWS:
        if haze:
            haze.inputs[1].default_value = haze_fac
        scene.camera = bpy.data.objects[cam_name]
        out_path = os.path.join(RENDERS, fname)
        scene.render.filepath = out_path
        print('[Recover] Rendering %s -> %s' % (cam_name, fname), flush=True)
        _t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        print('[Recover] Finished %s in %.1fs' % (fname, time.perf_counter() - _t0), flush=True)

    rings.hide_render = False
    if haze:
        haze.inputs[1].default_value = 0.18
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BASE, 'elizabeth_twp_datacenter_opt2.blend'))
    print('GIT RECOVER OPT2 COMPLETE', flush=True)
except Exception:
    import traceback
    traceback.print_exc()
    print('GIT RECOVER OPT2 FAILED', flush=True)
