"""Install a UV-locked, non-transparent water finish on each existing sports material.
The authored contact differential is applied first; moisture changes optics, never displacement.
"""

from pathlib import Path
import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
A = u.EditorAssetLibrary
ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()

# MaterialExpressionTextureSample's default output supplies RGB, not alpha.
# Contact normals use the original Jacobian even on wet fabric.
WET_NORMAL = """
// A thin film fills some pore valleys. Individual beads add local slopes,
// attenuated on absorbent fabric. Avoid magnifying pressure offsets.
float isSkin = smoothstep(.10,.27,Mask.g);
float water = saturate(WetFinish)*saturate(Coverage*1.72);
float bead = saturate(Mist.b);
float2 droplets = (Mist.rg*2.0-1.0)*lerp(.67,1.10,isSkin);
result.xy *= 1.0-water*lerp(.095,.21,isSkin);
result.xy += water*droplets*smoothstep(.04,.44,bead+length(droplets));
"""
PROLOGUE = """
float isSkin=smoothstep(.1,.27,SkinWeight);
float water=saturate(WetFinish)*saturate(Coverage*1.72);
float film=saturate(WetFinish)*saturate(Coverage);
float bead=saturate(Beads)*water;
"""
# No emission or baked specular glints. The key, reflector, skylight and
# viewing direction decide which film normals light up.
RECIPES = {
    "Tint": (
        "MP_BASE_COLOR",
        "RGB",
        """
float fabric=lerp(.36,.43,PoolWeave);
float gain=1.0-film*lerp(fabric,.123,isSkin)-bead*.045;
return DryValue*gain;
""",
    ),
    "Roughness": (
        "MP_ROUGHNESS",
        "R",
        """
float surface=max(.165,DryValue*(1.0-film*lerp(.46,.59,isSkin)));
float wetLobe=lerp(surface,.135,bead*.88);
return lerp(DryValue,wetLobe,water);
""",
    ),
    "Reflectance": (
        "MP_SPECULAR",
        "B",
        """
return min(1.0,DryValue+film*lerp(.16,.095,isSkin)+bead*.115);
""",
    ),
}


def put(obj, name, v):
    obj.set_editor_property(name, v)
    return obj


def texture(who, reimport=False):
    name = who + "Mist"
    p = "/Game/Lab/Pool/" + name
    src = ROOT / "SourceArt/Pool" / (name + ".png")
    if reimport or not A.does_asset_exist(p):
        task = u.AssetImportTask()
        task.filename = str(src)
        task.destination_path = "/Game/Lab/Pool"
        task.automated = True
        task.save = True
        task.replace_existing = True
        task.replace_existing_settings = True
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        assert len(task.imported_object_paths) == 1
        tex = u.load_asset(p)
        assert tex
        put(tex, "srgb", False)
        put(tex, "compression_settings", u.TextureCompressionSettings.TC_BC7)
        put(tex, "never_stream", True)
        assert A.save_loaded_asset(tex, False)
    tex = u.load_asset(p)
    assert tex.blueprint_get_size_x() == 4096 and tex.blueprint_get_size_y() == 4096
    assert Path(tex.get_editor_property("asset_import_data").get_first_filename()).resolve() == src
    return tex


def apply(mat, tex, is_pool):
    def make(kind, x, y):
        return E.create_material_expression(mat, kind, x, y)

    def link(src, pin, dst, slot):
        assert E.connect_material_expressions(src, pin, dst, slot), (
            src.get_name(),
            pin,
            dst.get_name(),
            slot,
        )

    def plug(obj, entries):
        # UE 5.9 creates a single blank pin on a new Custom expression.
        # Preserve populated pressure pins, not the unconnected placeholder.
        old = [
            pin
            for pin in obj.get_editor_property("inputs")
            if str(pin.get_editor_property("input_name")) not in ("", "None")
        ]
        keys = [str(pin.get_editor_property("input_name")) for pin in old]
        for name in entries:
            if name not in keys:
                old.append(put(u.CustomInput(), "input_name", name))
        put(obj, "inputs", old)
        for name, (node, key) in entries.items():
            link(node, key, obj, name)

    normal = E.get_material_property_input_node(mat, P.MP_NORMAL)
    assert normal.get_editor_property("description") == "Surface differential"
    coverage = E.get_material_property_input_node(mat, P.MP_OPACITY)
    prior = list(E.get_inputs_for_material_expression(mat, normal))
    if len(prior) == 9:
        toggle = put(make(u.MaterialExpressionScalarParameter, -1900, -1050), "parameter_name", "WetFinish")
        put(toggle, "default_value", 0.0)
        image = put(make(u.MaterialExpressionTextureSample, -1690, -754), "texture", tex)
        put(image, "sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
        plug(normal, {"WetFinish": (toggle, ""), "Mist": (image, "RGB"), "Coverage": (image, "A")})
    else:
        assert len(prior) == 12
        toggle, image, other = prior[9:]
        assert image == other
        assert toggle.get_editor_property("parameter_name") == "WetFinish"
        put(image, "texture", tex)
    # Restore the original editable source from the current differential.
    # Running this upgrade twice must not duplicate inputs or stack layers.
    code = normal.get_editor_property("code").split("// BEGIN / water finish")[0]
    marker = "return normalize(float3(result.xy,max(.22,result.z)));"
    code = code.removesuffix(marker + "\n").rstrip()
    if code.endswith(marker):
        code = code[: -len(marker)]
    assert "KnitTension" in code and marker not in code
    put(normal, "code", code.rstrip() + "\n// BEGIN / water finish\n" + WET_NORMAL + marker + "\n")
    for i, (tag, (channel, output, source)) in enumerate(RECIPES.items()):
        prop = getattr(P, channel)
        old = E.get_material_property_input_node(mat, prop)
        desc = "Water film / " + tag
        if isinstance(old, u.MaterialExpressionCustom):
            assert old.get_editor_property("description") == desc
            node = old
        else:
            assert isinstance(old, u.MaterialExpressionTextureSample)
            node = put(make(u.MaterialExpressionCustom, -348, -950 + i * 248), "description", desc)
            put(
                node,
                "output_type",
                u.CustomMaterialOutputType.CMOT_FLOAT3 if i == 0 else u.CustomMaterialOutputType.CMOT_FLOAT1,
            )
            plug(
                node,
                {
                    "DryValue": (old, output),
                    "WetFinish": (toggle, ""),
                    "Beads": (image, "B"),
                    "Coverage": (image, "A"),
                    "SkinWeight": (coverage, "G"),
                },
            )
            assert E.connect_material_property(node, "", prop)
        put(node, "code", PROLOGUE + source.replace("PoolWeave", "1." if is_pool else "0."))
        assert len(E.get_inputs_for_material_expression(mat, node)) == 5
    assert len(E.get_inputs_for_material_expression(mat, normal)) == 12
