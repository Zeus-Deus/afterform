"""Import the pool into the existing Hall. Both water backends share the same simulated wave surface."""

import sys, os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shaders import Graph, put, u, image, load, A, T, R, D

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
for src in ("Rays", "Lake"):
    if not A.does_asset_exist(D + "/" + src) or os.getenv("AF_IMAGES"):
        image(src)


def scroll(g, tex, uv, time, xy, scale=1, normal=False):
    n = g.tex(tex, normal)
    p = g.obj("Panner", speed_x=xy[0], speed_y=xy[1])
    g.connect(time, p, "Time")
    a = g.obj("Multiply", const_b=float(scale))
    g.connect(uv, a, "A")
    g.connect(a, p, "Coordinate")
    g.connect(p, n, "UVs")
    return n


def moving_normals(g):
    time = g.par("PoolTime")
    uv = g.obj("TextureCoordinate")
    vc = g.obj("VertexColor")
    n = scroll(g, "/Game/Hall/Stage/Maps/Water_N", uv, time, (0.033, -0.027), 1, True)
    t = scroll(g, "/Game/Hall/Stage/Maps/Water_N", uv, time, (-0.041, 0.028), 1.85, True)
    return g.custom(
        "Capillary slopes + local velocity",
        """
float2 a = A.xy/max(.33,A.z), b=B.xy/max(.34,B.z);
float2 wave=(a*.415+b*.187)*(1.+Wake.g*.82+Wake.b*.53);
float2 ct=Coord*28.;
wave+=.019*float2(sin(ct.x*2.35+Time*2.51+sin(ct.y)),cos(ct.y*1.75-Time*1.9+cos(ct.x)));
return normalize(float3(wave,1.));
""",
        3,
        246,
        A=(n, "RGB"),
        B=(t, "RGB"),
        Wake=vc,
        Coord=uv,
        Time=time,
    )


def aeration(g, foam):
    # The moving boundary carries short-lived aeration. Noise breaks up the line;
    # with a resting body or the reference solver no extra whitecap is drawn.
    return g.custom(
        "Air entrained at the moving contact patch",
        """
float2 p=Coord*float2(35.,39.);
float2 flow=p+float2(-Clock*.56,sin(p.x*.8+Clock*2.)*.15-Clock*.17);
float2 cell=frac(flow)-.5;
float grain=frac(sin(dot(floor(flow),float2(19.231,83.741)))*7143.1);
float bead=1.-smoothstep(.043,.115,dot(cell,cell));
float rim=smoothstep(.04,.77,State.b*(.9+.3*grain)+.20*State.r);
return rim*(.20+grain*.36+.41*bead);
""",
        1,
        -609,
        Coord=g.obj("TextureCoordinate"),
        Clock=g.par("PoolTime"),
        State=foam,
    )


# Motion is on a real, triangulated surface. Absorption, scattering, caustic gains
# and refraction are shading approximations; they never change a water reading.
for quality in ("Depth", "Lagoon"):
    if quality == "Depth":
        g = Graph(
            quality,
            two_sided=True,
            shading_model=u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER,
            refraction_method=u.RefractionMode.RM_INDEX_OF_REFRACTION,
        )
        n = moving_normals(g)
        foam = g.obj("VertexColor")
        air = aeration(g, foam)
        g.out(
            "BASE_COLOR",
            g.custom(
                "Diffusion boundary",
                "return lerp(float3(.012,.153,.197),float3(.58,.78,.79),Air);",
                3,
                -438,
                Air=air,
            ),
        )
        g.out(
            "EMISSIVE_COLOR",
            g.custom("Scattered window light", "return float3(.21,.36,.38)*Air;", 3, 43, Air=air),
        )
        g.out("ROUGHNESS", g.custom("Short capillaries", "return .096+.18*Air;", 1, 21, Air=air))
        g.out("SPECULAR", 0.28)
        g.out("NORMAL", n)
        g.out(
            "OPACITY",
            g.custom(
                "Entrained bubbles", "return saturate(.016+State.r*.22+Air*.71);", 1, 416, State=foam, Air=air
            ),
        )
        g.out("REFRACTION", 1.332)
        w = g.obj("SingleLayerWaterMaterialOutput", 16, 650)

        def factor(val):
            return g.obj("Constant3Vector", constant=u.LinearColor(*val, 1))

        g.connect(factor((0.00021, 0.00151, 0.00198)), w, "ScatteringCoefficients")
        g.connect(factor((0.0122, 0.00295, 0.00149)), w, "AbsorptionCoefficients")
        g.connect(g.obj("Constant", r=0.26), w, "PhaseG")
        g.connect(factor((0.94, 1.052, 1.086)), w, "ColorScaleBehindWater")
    else:
        g = Graph(
            quality,
            two_sided=True,
            blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
            screen_space_reflections=False,
            translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
            translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
            refraction_method=u.RefractionMode.RM_PIXEL_NORMAL_OFFSET,
        )
        n = moving_normals(g)
        vc = g.obj("VertexColor")
        g.out("NORMAL", n)
        g.out("ROUGHNESS", 0.085)
        g.out("SPECULAR", 0.38)
        g.out("BASE_COLOR", (0.018, 0.286, 0.362))
        g.out("REFRACTION", 1.038)
        edge = g.obj("Fresnel", exponent=4.2, base_reflect_fraction=0.05)
        g.connect(n, edge, "Normal")
        depth = g.obj("DepthFade", opacity_default=1.0, fade_distance_default=245.0)
        g.out(
            "OPACITY",
            g.custom(
                "Depth extinction",
                "return saturate(.12+.37*Depth+.29*Edge+.61*Foam.r);",
                1,
                124,
                Depth=depth,
                Edge=edge,
                Foam=vc,
            ),
        )
        g.out(
            "EMISSIVE_COLOR",
            g.custom(
                "Skylight on water",
                "return float3(.026,.106,.125)*(.43+Edge)+Foam.r*.28+Air*float3(.55,.74,.78);",
                3,
                -281,
                Edge=edge,
                Foam=vc,
                Air=aeration(g, vc),
            ),
        )
    g.save()
# Particle droplets and an occasional spray arc. Material opacity vanishes as each ages.
g = Graph(
    "Spray",
    two_sided=True,
    blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
    shading_model=u.MaterialShadingModel.MSM_UNLIT,
    translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
)
vc = g.obj("VertexColor")
g.out(
    "EMISSIVE_COLOR",
    g.custom("Meniscus", "return lerp(float3(.29,.64,.76),float3(2.4,3.8,4.1),State.g);", 3, -382, State=vc),
)
g.out(
    "OPACITY",
    g.custom(
        "Droplet and impact ring",
        """
float r=length(Coord*2.-1.);
float rims=1.-smoothstep(.07,.22,abs(r-.73));
return State.r*lerp(.72,.58*rims+.22*(1.-smoothstep(.21,.48,r)),State.b);
""",
        1,
        89,
        State=vc,
        Coord=g.obj("TextureCoordinate"),
    ),
)
g.save()
# The ground is actual stepped geometry; sunlight patterns are evaluated on each tread.
g = Graph("Glaze")
p = g.obj("WorldPosition")
time = g.par("PoolTime")
uv = g.obj("TextureCoordinate")
a = scroll(g, "Rays", uv, time, (0.024, -0.027), 0.44)
b = scroll(g, "Rays", uv, time, (-0.019, 0.032), 0.73)
g.out(
    "BASE_COLOR",
    g.custom(
        "Porcelain mosaics",
        """
float2 q=UV*12.;float2 st=abs(frac(q)-.5);
float grout=smoothstep(.467,.496,max(st.x,st.y));
float seed=frac(sin(dot(floor(q),float2(53.42,141.51)))*7872.);
return lerp(lerp(float3(.31,.60,.63),float3(.56,.78,.765),seed),float3(.15,.26,.26),grout);
""",
        3,
        -269,
        UV=uv,
    ),
)
g.out(
    "EMISSIVE_COLOR",
    g.custom(
        "Overlapping caustic fans",
        """
float focus=.61*pow(saturate(A),1.6)+.46*pow(saturate(B),2.);
return float3(.11,.34,.36)*(.26+focus*1.4);
""",
        3,
        449,
        A=(a, "R"),
        B=(b, "R"),
    ),
)
g.out("ROUGHNESS", 0.28)
g.out("SPECULAR", 0.34)
g.save()
g = Graph("Deck")
p = g.obj("WorldPosition")
uv = g.obj("TextureCoordinate")
terrazzo = g.tex("/Game/Hall/Stage/Maps/Terrazzo")
grain = g.tex("/Game/Hall/Maps/Floor")
# World-space evidence follows actual sole contact, not a timed animation.
# Blue stores contact strength for moving supports and landing time+1 for prints.
tracks = {f"Print{k}": g.vec(f"Print{k}", (0.0, 0.0, 0.0, 0.0)) for k in range(6)}
marks = g.custom(
    "Heel, forefoot and toe films",
    """
if(W.x < 0 || W.x > 310. || abs(W.y)>53.) return 0.;
float film=0.;
float3 stamps[6] = {Print0.rgb, Print1.rgb, Print2.rgb, Print3.rgb, Print4.rgb, Print5.rgb};
[unroll] for(int i=0;i<6;i++){
    float3 mark=stamps[i]; float2 delta=W.xy-mark.xy;
    if(mark.z>0 && abs(delta.x)<19. && abs(delta.y)<10.){
        float2 p=float2(delta.x,delta.y*sign(mark.y));
        p.y-=.107*p.x;
        float2 heel=(p+float2(7.85,.04))/float2(3.84,3.33);
        float2 ball=(p-float2(5.,-.26))/float2(5.42,4.27);
        float2 arch=(p-float2(-2.39,1.56))/float2(6.72,1.86);
        float2 toe=(p-float2(10.47,-2.14))/float2(2.28,1.5);
        float shape=min(min(dot(heel,heel),dot(arch,arch)),min(dot(ball,ball),dot(toe,toe)));
        float age=max(0.,Clock+1.-mark.z);
        film=max(film,(1.-smoothstep(.55,1.55,shape+.34*(Grain-.5)))*exp(-age*.072));
    }
}
return film;
""",
    1,
    920,
    W=p,
    Clock=g.par("PoolTime"),
    Grain=(grain, "R"),
    **tracks,
)
support = g.custom(
    "Soft sole occlusion",
    """
float2 a = (W.xy-A.xy)/float2(14.,6.1);
float2 b = (W.xy-B.xy)/float2(14.,6.1);
return max(A.z*exp(-dot(a,a)*1.6),B.z*exp(-dot(b,b)*1.6));
""",
    1,
    1150,
    W=p,
    A=g.vec("SupportA", (0.0, 0.0, 0.0, 0.0)),
    B=g.vec("SupportB", (0.0, 0.0, 0.0, 0.0)),
)
water = g.custom(
    "Deck film",
    """
float band=(1.-smoothstep(42.,336.,abs(W.x)))*(1.-smoothstep(160.,690.,abs(W.y)));
float stains=smoothstep(.43,.64,.44*A+.65*B+.14*sin(W.x*.054+cos(W.y*.17)));
return saturate(.10+.32*band+.48*stains+.83*Film);
""",
    1,
    621,
    W=p,
    Film=marks,
    A=(grain, "R"),
    B=(terrazzo, "G"),
)
g.out(
    "BASE_COLOR",
    g.custom(
        "Limestone and grout",
        """
float2 cell=abs(frac(UV*float2(4.,8.))-.5);
float grout=smoothstep(.49,.50,max(cell.x,cell.y));
float3 stain=lerp((.54*A+.25*B+.17)*float3(.96,.961,.916)*lerp(1.,.61,Water),float3(.11,.15,.152),grout);
return stain*(1.-.46*Shadow)*(1.-.27*Film);
""",
        3,
        -225,
        UV=uv,
        A=(terrazzo, "RGB"),
        B=(grain, "RGB"),
        Water=water,
        Film=marks,
        Shadow=support,
    ),
)
g.out("ROUGHNESS", g.custom("Puddles", "return lerp(.62,.094,W);", 1, 216, W=water))
g.out("NORMAL", g.tex("/Game/Hall/Stage/Maps/Terrazzo_N", True), "RGB")
g.out("SPECULAR", 0.41)
g.save()
for key in ("Ash", "Oak"):
    g = Graph(key)
    tex = "/Game/Hall/Maps/" + ("Oak" if key == "Oak" else "Plaster")
    v = g.tex(tex)
    g.out(
        "BASE_COLOR",
        g.custom(
            "Timber and acoustic panel",
            "return Color*" + ("float3(.89,.82,.77);" if key == "Oak" else "float3(.79,.81,.82);"),
            3,
            -180,
            Color=(v, "RGB"),
        ),
    )
    g.out("ROUGHNESS", 0.48)
    g.out("NORMAL", g.tex(tex + "_N", True), "RGB")
    g.save()
for key, col, r, metal in [
    ("Abyss", (0.008, 0.047, 0.093), 0.247, 0.15),
    ("Chrome", (0.63, 0.694, 0.71), 0.17, 0.92),
    ("Day", (1.0, 0.87, 0.71), 0.4, 0),
    ("Charcoal", (0.028, 0.038, 0.045), 0.28, 0.51),
    ("Pennant", (0.015, 0.393, 0.447), 0.36, 0.1),
    ("Float", (0.93, 0.322, 0.032), 0.332, 0.02),
    ("Porcelain", (0.655, 0.722, 0.731), 0.258, 0.035),
    ("Marker", (0.672, 0.035, 0.021), 0.31, 0.04),
]:
    g = Graph(key)
    g.out("BASE_COLOR", col)
    g.out("ROUGHNESS", r)
    g.out("METALLIC", metal)
    if key == "Day":
        g.out("EMISSIVE_COLOR", (5.6, 5.2, 4.3))
    g.save()
g = Graph("Alpine", two_sided=True, shading_model=u.MaterialShadingModel.MSM_UNLIT)
bg = g.tex("Lake")
g.out(
    "EMISSIVE_COLOR",
    g.custom("Window view", "return float3(1.46,1.58,1.62)*Color+.044;", 3, -108, Color=(bg, "RGB")),
)
g.save()
# Import one combined static shell, no world collision or simulation cache.
name = "SM_Natatorium"
if not A.does_asset_exist(D + "/" + name) or os.getenv("AF_MESH"):
    task = put(
        u.AssetImportTask(),
        filename=str(R / "SourceArt/Shore" / (name + ".fbx")),
        destination_path=D,
        automated=True,
        save=True,
        replace_existing=True,
        replace_existing_settings=True,
    )
    opt = u.FbxImportUI()
    opt.set_editor_property("automated_import_should_detect_type", False)
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_as_skeletal = False
    opt.import_mesh = True
    opt.import_materials = False
    opt.import_textures = False
    d = opt.static_mesh_import_data
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("auto_generate_collision", False)
    d.set_editor_property("generate_lightmap_u_vs", False)
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options = opt
    T.import_asset_tasks([task])
mesh = load(name)
for i, slot in enumerate(mesh.get_editor_property("static_materials")):
    key = str(slot.get_editor_property("material_slot_name"))
    mesh.set_material(i, load("M_" + key))
assert A.save_loaded_asset(mesh, False)
print("PASS pool architecture and water", mesh.get_bounds())
