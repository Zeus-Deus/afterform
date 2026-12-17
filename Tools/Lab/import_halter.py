"""Duplicate a finished performance material; rebind all garment samples, including vertex relief."""
from pathlib import Path
import unreal as u
root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
lib=u.EditorAssetLibrary
E=u.MaterialEditingLibrary
P=u.MaterialProperty
src='/Game/Lab/Materials/M_Mira_FieldSwimBase'
dst=src.replace('Swim','Halter')
textures={}
for role,mode in [('N','TC_NORMALMAP'),('Optics','TC_MASKS'),('Rough','TC_GRAYSCALE'),('Base','TC_BC7')]:
    n='Mira_Halter'+role
    t=u.AssetImportTask()
    t.filename=str(root/'SourceArt/Lab/Maps'/(n+'.png'))
    assert Path(t.filename).is_file()
    t.destination_path='/Game/Lab/Maps'
    t.automated=t.replace_existing=t.replace_existing_settings=t.save=True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex=u.load_asset('/Game/Lab/Maps/'+n)
    assert tex and tex.blueprint_get_size_x()==2048 and len(t.imported_object_paths)==1
    tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,mode))
    tex.set_editor_property('never_stream',True)
    tex.set_editor_property('srgb',role=='Base')
    assert lib.save_loaded_asset(tex,False)
    textures[role]=tex
m=u.load_asset(dst) if lib.does_asset_exist(dst) else lib.duplicate_asset(src,dst)
assert m and m!=u.load_asset(src)
stack=[E.get_material_property_input_node(m,k)for k in (P.MP_BASE_COLOR,P.MP_NORMAL,P.MP_SPECULAR,P.MP_ROUGHNESS,P.MP_AMBIENT_OCCLUSION,P.MP_WORLD_POSITION_OFFSET,P.MP_OPACITY,P.MP_OPACITY_MASK)]
seen=set();found=[]
while stack:
    node=stack.pop()
    if node is None or node in seen:continue
    seen.add(node);stack.extend(E.get_inputs_for_material_expression(m,node))
    if not isinstance(node,u.MaterialExpressionTextureSample):continue
    name=node.get_editor_property('texture').get_name()
    if name.startswith(('Mira_Swim','Mira_Halter')):
        role=name.removeprefix('Mira_Swim').removeprefix('Mira_Halter')
        node.set_editor_property('texture',textures[role]);found.append(role)
assert set(found)==set(textures) and found.count('Optics')>=2,found
assert lib.save_loaded_asset(m,False)
print('AF PASS independent Halter fabric and relief:',found)
