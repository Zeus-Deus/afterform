"""Author the shared skin/technical fabric shader in UE 5.9. Opaque athletic coverage is baked.
Optics.R = near-field AO, G = diffuse scatter weight, B = dielectric specular control, A = textile relief.
Pressure uses a differentiable compact kernel, plus tangential normals and an annular return.
"""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
C = u.LinearColor
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()


def profile(who):
    # Calibrated to the linear medians on the unobscured bridge, forehead
    # and cheek triangles, not a generic profile for every complexion.
    assert who in ("Mira", "Theo")
    asset = "SP_Complexion" + who
    p = "/Game/Lab/Materials/" + asset
    sp = u.load_asset(p) if A.does_asset_exist(p) else T.create_asset(
        asset, "/Game/Lab/Materials", u.SubsurfaceProfile, u.SubsurfaceProfileFactory()
    )
    assert sp
    st = sp.get_editor_property("settings")
    for key, v in [
        ("surface_albedo", C(.617,.329,.234,1) if who=="Mira" else C(.501,.204,.123,1)),
        ("mean_free_path_color", C(1, .373, .213, 1)),
        ("mean_free_path_distance", 1.08 if who=="Mira" else .98),
        ("world_unit_scale", 0.1),
        ("roughness0", 0.72),
        ("roughness1", 1.16),
        ("lobe_mix", 0.70),
        ("tint", C(0.92, 0.77, 0.69, 1)),
    ]:
        st.set_editor_property(key, v)
    sp.set_editor_property("settings", st)
    assert A.save_loaded_asset(sp, False)
    return sp


def pores(f):
    k = "/Game/Lab/Maps/WeaveSkin"
    if not A.does_asset_exist(k):
        t = u.AssetImportTask()
        t.filename = str(f)
        t.destination_path = "/Game/Lab/Maps"
        t.automated = True
        t.save = True
        T.import_asset_tasks([t])
    z = u.load_asset(k)
    assert z
    z.set_editor_property("srgb", False)
    z.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
    z.set_editor_property("never_stream", True)
    A.save_loaded_asset(z, False)
    return z


FIELD = """
float r = max(FieldSize, 1.0);
float rr = dot(DeltaCM,DeltaCM)/(r*r);
float w = saturate(1.0-rr);
float3 axis = normalize(FieldAxis+float3(0,0,.0001));
float guard = smoothstep(-.35,.48,dot(axis,SurfaceNormal));
float a = dot(axis,PushCM);
// Smooth C2 center lobe. The annular return displaces the neighbors in the opposite direction.
float f = w*w*w*(1.0+rr);
float shoulder = rr*rr*w*w*16.0;
float flash = WaveCM * rr * w*w * 6.75;
return guard*(PushCM*f + axis*(flash - a*shoulder*.185));
"""
NORMAL = """
// Skin and textile share the same fitted surface. Gate on the scatter
// channel, never on a UV rectangle. More pore relief survives on the
// bridge and centre of the forehead than on the cheek or temple.
float SkinGate = smoothstep(.16,.33,Mask.g);
float OilZone = smoothstep(.285,.444,Mask.b);
float PoreScale = Mask.g*lerp(.274,.452,OilZone);
float2 grain = DetailN.xy*(1.-SkinGate*lerp(.31,.142,OilZone));
float3 n = normalize(float3(grain + PoreN.xy*PoreScale,DetailN.z));
float r = max(FieldSize, 1.0);
float rr = dot(DeltaCM,DeltaCM)/(r*r);
float w = saturate(1.0 - rr);
float3 axis = normalize(FieldAxis + float3(0,0,.0001));
float guard = smoothstep(-.35,.48,axis.z);
float3 grad = 2.0*DeltaCM/(r*r);
float df = -w*w*(2.0+4.0*rr);
float db = 32.0*rr*w*(1.0-2.0*rr);
float ds = 6.75*w*(1.0-3.0*rr);
float3 derivative = guard*(PushCM*df+axis*(WaveCM*ds-dot(PushCM,axis)*db*.185));
// Inverse-transpose of the deformation Jacobian, regularized near the displacement limit.
float3 result = n-grad*dot(derivative,n)/max(.42,1.0+dot(grad,derivative));
return normalize(float3(result.xy,max(.22,result.z)));
"""


def apply(m, add, key, tex, micro, sp):
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
    m.set_editor_property("subsurface_profile", sp)

    def link(a, b, name="", slot=""):
        assert E.connect_material_expressions(a, slot, b, name), (a, b, name, slot)

    def output(a, pin, o=""):
        assert E.connect_material_property(a, o, pin), (a, pin)

    def custom(label, params, code, x, y):
        node = add(u.MaterialExpressionCustom, x, y)
        node.set_editor_property("description", label)
        node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        inputs = []
        for name in params:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", name)
            inputs.append(pin)
        node.set_editor_property("inputs", inputs)
        node.set_editor_property("code", code)
        for name, value in params.items():
            link(value, node, name)
        return node

    def param(label, y, scalar=None):
        ob = add(
            u.MaterialExpressionScalarParameter
            if scalar is not None
            else u.MaterialExpressionVectorParameter,
            -2010,
            y,
        )
        ob.set_editor_property("parameter_name", label)
        ob.set_editor_property("default_value", scalar if scalar is not None else C(0, 0, 0, 0))
        return ob

    def to_tangent(node, y):
        out = add(u.MaterialExpressionTransform, -1250, y)
        out.set_editor_property(
            "transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD
        )
        out.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
        link(node, out)
        return out

    def sample(tex, sampler, x, y):
        ob = add(u.MaterialExpressionTextureSample, x, y)
        ob.set_editor_property("texture", tex)
        ob.set_editor_property("sampler_type", sampler)
        return ob

    st = u.MaterialSamplerType
    optics = sample(tex[key + "Optics"], st.SAMPLERTYPE_MASKS, -816, -139)
    output(optics, P.MP_AMBIENT_OCCLUSION, "R")
    output(optics, P.MP_OPACITY, "G")
    output(optics, P.MP_SPECULAR, "B")
    base = sample(tex[key + "N"], st.SAMPLERTYPE_NORMAL, -955, 305)
    pore = sample(micro, st.SAMPLERTYPE_NORMAL, -955, 597)
    uv = add(u.MaterialExpressionTextureCoordinate, -1510, 580)
    uv.set_editor_property("u_tiling", 24.0)
    uv.set_editor_property("v_tiling", 24.0)
    link(uv, pore, "UVs")
    wp = add(u.MaterialExpressionWorldPosition, -2040, 827)
    wp.set_editor_property(
        "world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS
    )
    origin = param("ContactPoint", 1000)
    push = param("ContactOffset", 1285)
    radius = param("ContactRadius", 1702, 12.0)
    axis = param("ContactNormal", 1487)
    wave = param("ContactWave", 1840, 0.0)
    delta = add(u.MaterialExpressionSubtract, -1620, 940)
    link(wp, delta, "A")
    link(origin, delta, "B")
    vertex = add(u.MaterialExpressionVertexNormalWS, -1280, 1930)
    v = custom(
        "Local compliant field",
        dict(DeltaCM=delta, FieldAxis=axis, FieldSize=radius, PushCM=push, SurfaceNormal=vertex, WaveCM=wave),
        FIELD,
        -440,
        1480,
    )
    output(v, P.MP_WORLD_POSITION_OFFSET)
    n = custom(
        "Surface differential",
        dict(
            DeltaCM=to_tangent(delta, 860),
            FieldAxis=to_tangent(axis, 1330),
            FieldSize=radius,
            PushCM=to_tangent(push, 1103),
            WaveCM=wave,
            Mask=optics,
            DetailN=base,
            PoreN=pore,
        ),
        NORMAL,
        -400,
        600,
    )
    output(n, P.MP_NORMAL)


def with_textile(m, tex):
    """One fixed-LOD vertex read. Opacity is untouched; the lifting channel lives in Optics.A."""
    field = E.get_material_property_input_node(m, P.MP_WORLD_POSITION_OFFSET)
    assert field and isinstance(field,u.MaterialExpressionCustom)
    if field.get_editor_property('description')=='Textile thickness':
        return
    assert field.get_editor_property('description')=='Local compliant field'
    lift = E.create_material_expression(m,u.MaterialExpressionTextureSample,-1340,2260)
    lift.set_editor_property('texture',tex)
    lift.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    lift.set_editor_property('mip_value_mode',u.TextureMipValueMode.TMVM_MIP_LEVEL)
    lift.set_editor_property('const_mip_value',1)
    normal = E.create_material_expression(m,u.MaterialExpressionVertexNormalWS,-1320,2620)
    result=E.create_material_expression(m,u.MaterialExpressionCustom,-130,1820)
    result.set_editor_property('description','Textile thickness')
    result.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
    result.set_editor_property('code','return ContactCM + VertexAxis * (saturate(Relief) * .33);')
    params={'ContactCM':(field,''),'VertexAxis':(normal,''),'Relief':(lift,'A')}
    pins=[]
    for key in params:
        pin=u.CustomInput();pin.set_editor_property('input_name',key);pins.append(pin)
    result.set_editor_property('inputs',pins)
    for key,(item,channel) in params.items():
        assert E.connect_material_expressions(item,channel,result,key),key
    assert E.connect_material_property(result,'',P.MP_WORLD_POSITION_OFFSET)

