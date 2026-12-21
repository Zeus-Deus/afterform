"""UE 5.9 commandlet: import the coastal survey, then build only the game's live Shoal material."""

import os
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Shore"))
import shaders as graph

graph.D = "/Game/Hall/Shoal"
D = graph.D
A = graph.A
T = graph.T
files = ("Horizon", "Shingle", "Mineral", "Shelf", "Ledge", "Swell", "Contour")
scans = ("CapeRock", "Basalt")
colors = ("Shingle", "Ledge", "CapeRockColor", "BasaltColor")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
for slug in scans:
    n = "SM_" + slug
    if not A.does_asset_exist(D + "/" + n) or os.getenv("AF_MESH"):
        opts = graph.put(u.FbxImportUI(), automated_import_should_detect_type=False)
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_as_skeletal = False
        opts.import_mesh = True
        opts.import_materials = opts.import_textures = False
        graph.put(
            opts.static_mesh_import_data,
            combine_meshes=True,
            auto_generate_collision=False,
            generate_lightmap_u_vs=False,
            normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
        )
        task = graph.put(
            u.AssetImportTask(),
            filename=str(graph.R / "SourceArt/Shoal" / (n + ".fbx")),
            destination_path=D,
            automated=True,
            save=True,
            replace_existing=True,
            replace_existing_settings=True,
            options=opts,
        )
        T.import_asset_tasks([task])
    obj = graph.load(n)
    print("SHOAL SCAN " + slug + " " + str(obj.get_bounds()))
textures = {}
for name in (*files, "Sunrise", "ShelfDawn", *(n + k for n in scans for k in ("Color", "Detail"))):
    path = D + "/" + name
    if not A.does_asset_exist(path) or os.getenv("AF_IMAGES"):
        src = graph.R / "SourceArt/Shoal" / (name + ".png")
        task = graph.put(
            u.AssetImportTask(),
            filename=str(src),
            destination_path=D,
            automated=True,
            save=False,
            replace_existing=True,
            replace_existing_settings=True,
        )
        T.import_asset_tasks([task])
        assert len(task.imported_object_paths) == 1, name
        tex = graph.load(name)
        mode = u.TextureCompressionSettings.TC_BC7
        if name in ("Shelf", "ShelfDawn", "Contour"):
            mode = u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP
        graph.put(tex, compression_settings=mode, never_stream=True, srgb=name in colors)
        if name in ("Shelf", "ShelfDawn", "Contour"):
            graph.put(tex, mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        assert A.save_loaded_asset(tex, False)
    t = graph.load(name)
    assert t.get_editor_property("srgb") == (name in colors)
    textures[name] = t
    print(
        "SHOAL MAP",
        name,
        t.blueprint_get_size_x(),
        t.blueprint_get_size_y(),
        t.get_editor_property("compression_settings"),
    )

if not os.environ.get("AF_IMAGES_ONLY"):

    def body(name):
        return Path(__file__).with_name(name + ".ush").read_text(encoding="utf-8")

    library = body("Cove")
    hlsl = library + body("Shoal")
    g = graph.Graph("Shoal", two_sided=True, shading_model=u.MaterialShadingModel.MSM_UNLIT)
    inputs = {"Film": g.obj("TextureCoordinate", -1830, -1060)}
    for i, (name, values) in enumerate(
        {
            "Eye": (-3.56, 0.44, 0.83, 0.65),
            "Look": (0, 0, 0, 0),
            "Mirror": (0, 0, 0, 0),
            "Across": (0.16, 0.99, 0, 0),
            "Mooring": (0, 0, 0, 0),
            "Options": (1, 1, 1, 1),
            "Layout": (96, 48, 97, 145),
            "Solar": (0.949, 0.1386, 0.2837, 0),
        }.items()
    ):
        pin = g.obj(
            "VectorParameter",
            -1840,
            -860 + i * 232,
            parameter_name=name,
            default_value=u.LinearColor(*values),
        )
        inputs[name] = (pin, "RGBA")
    for i, name in enumerate(("Field", "RockView", *files)):
        sample = (
            u.MaterialSamplerType.SAMPLERTYPE_COLOR
            if name in colors
            else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        )
        inputs[name] = g.obj(
            "TextureObjectParameter",
            -1160,
            -1110 + i * 305,
            texture=textures["Swell" if name in ("Field", "RockView") else name],
            parameter_name=name,
            sampler_type=sample,
        )
    color = g.custom("Shoal   /   survey, live water & optics", hlsl, 3, -286, **inputs)
    g.out("EMISSIVE_COLOR", color)
    displace = g.custom(
        "Actual vertex height in cm",
        library + "return float3(0.,0.,100.*cove.water(Film,Field,FieldSampler,Layout));",
        3,
        655,
        **{k: inputs[k] for k in ("Film", "Field", "Layout")},
    )
    g.out("WORLD_POSITION_OFFSET", displace)
    g.save()
    print("SHOAL GRAPH", list(inputs), len(hlsl))

    def obj(g, name):
        return g.obj(
            "TextureObjectParameter",
            parameter_name=name,
            texture=textures["Swell" if name == "Field" else name],
            sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
        )

    def scene(g):
        return {
            "WorldCm": g.obj("WorldPosition"),
            "Origin": (g.vec("Origin", (0, 0, 25000, 1)), "RGBA"),
            "ToEye": g.obj("CameraVectorWS"),
            "Field": obj(g, "Field"),
            "Solar": (g.vec("Solar", (0.949, 0.1386, 0.2837, 0)), "RGBA"),
            "Layout": (g.vec("Layout", (96, 48, 97, 145)), "RGBA"),
        }

    def unlit(name, **kwargs):
        return graph.Graph(name, shading_model=u.MaterialShadingModel.MSM_UNLIT, **kwargs)

    # Passive, camera-facing beads and a short sheet. Geometry, visibility and age are game parameters.
    g = unlit(
        "Burst",
        two_sided=True,
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
    )
    vc = g.obj("VertexColor")
    uv = g.obj("TextureCoordinate")
    g.out(
        "EMISSIVE_COLOR",
        g.custom(
            "Transmitted light",
            """
float2 q=Coord*2.-1.;
float rim=pow(saturate(dot(q,q)),2.);
float sparkle=pow(saturate(1.-length(q-float2(.36,-.43))),4.);
float3 bead=lerp(float3(.047,.22,.29),float3(1.05,1.65,2.1),rim)+float3(5.,4.7,3.8)*sparkle;
float u=Coord.x*6.2831853;
float fold=.5+.5*sin(u*17.+Coord.y*3.77+1.91*sin(9.*u+2.6*Coord.y));
float rimLine=smoothstep(.918,1.,Coord.y);
// Do not leave a cool, uniformly white rim in warm light. Fold angle, sun direction
// and the same day/dawn selector as the sea determine which pieces catch the sun.
float face=saturate(.5+.5*dot(float2(cos(u),sin(u)),Solar.xy));
float spec=pow(saturate(fold),5.)*(.13+.87*State.g)+rimLine*(.19+.56*fold+.16*face);
float3 pigment=lerp(float3(.42,.79,.87),float3(.603,.457,.364),Solar.w);
float3 transmitted=lerp(float3(.016,.054,.084),pigment,saturate(.89*State.g+.19*fold));
float3 glint=lerp(float3(1.18,1.35,1.56),float3(1.66,1.08,.61),Solar.w);
float3 spray=transmitted+spec*glint*(.64+.41*face);
bead*=lerp(float3(1.,1.,1.),float3(1.34,.83,.57),Solar.w);
return lerp(bead*(.34+.84*State.g),spray,State.b);
""",
            3,
            -300,
            State=vc,
            Coord=uv,
            Solar=(g.vec("Solar", (0.949, 0.1386, 0.2837, 0)), "RGBA"),
        ),
    )
    g.out(
        "OPACITY",
        g.custom(
            "Bead / lace",
            """
float r=length(Coord*2.-1.);
float bead=1.-smoothstep(.72,1.,r);
float u=Coord.x*6.2831853;
float fibre=.5+.5*sin(29.*u-3.*Coord.y+1.9*cos(9.*u));
float puncture=1.-smoothstep(.76,.97,fibre)*smoothstep(.42,.71,Coord.y)*(1.-smoothstep(.9,1.,Coord.y));
float lace=(.21+.26*State.g+.44*smoothstep(.86,1.,Coord.y)+.21*fibre)*smoothstep(.0,.17,Coord.y);
return State.r*lerp(.92*bead,lace*puncture,State.b);
""",
            1,
            203,
            State=vc,
            Coord=uv,
        ),
    )
    g.save()

    g = unlit("Haze", two_sided=True)

    sky = g.custom(
        "Northern arc / upper hemisphere",
        library + "return cove.environment(-normalize(ToEye),0.,Horizon,HorizonSampler,Solar.w);",
        ToEye=g.obj("CameraVectorWS"),
        Horizon=obj(g, "Horizon"),
        Solar=(g.vec("Solar", (0.949, 0.1386, 0.2837, 0)), "RGBA"),
    )
    g.out("EMISSIVE_COLOR", sky)
    g.save()
    g = unlit("Marker")
    buoy = g.custom(
        "Retroreflective mooring",
        library
        + """
float3 local=(WorldCm-Origin.xyz)*.01;
float3 c=float3(1.35,-.85,Across.w);
float3 n=normalize(local-c);
float lift=local.z-cove.water(local.xy,Field,FieldSampler,Layout);
float3 color=cove.floatPaint(n,-normalize(ToEye),normalize(Solar.xyz),
    lerp(float3(2.46,2.08,1.54),float3(3.41,1.33,.44),Solar.w),smoothstep(.0,.024,lift),Mooring.xy);
// Project in body space. The surface wear moves with the cap and has no longitude seam.
float3 paint=cove.paintSpace(n,Mooring.xy);
float2 uv=paint.xy*float2(.45,.48)+paint.z*float2(-.136,.35);
float2 scuff=Swell.SampleLevel(SwellSampler,uv*1.35,1.1).ba;
float wear=Swell.SampleLevel(SwellSampler,float2(paint.y*.82,paint.z*1.46)+.41*uv,1.6).b;
float scratch=smoothstep(.62,.84,wear)*smoothstep(.6,.81,scuff.x);
float fresh=1.-smoothstep(.0,.037,max(0.,lift));
float rim=pow(1.-saturate(dot(n,normalize(ToEye))),3.);
return color*(.83+.18*scuff.x+.15*wear)+float3(.13,.092,.057)*scratch*(1.-fresh)
       +fresh*(.01+.045*scuff.y)*(.21+.79*rim)*float3(1.,.92,.8);
""",
        **scene(g),
        Across=(g.vec("Across", (0, 1, 0, 0)), "RGBA"),
        Mooring=(g.vec("Mooring", (0, 0, 0, 0)), "RGBA"),
        Swell=obj(g, "Swell"),
    )
    g.out("EMISSIVE_COLOR", buoy)
    g.save()
    for tag in scans:
        g = unlit(tag, two_sided=True, used_with_instanced_static_meshes=True)
        detail = g.obj(
            "TextureSample",
            -2160,
            815,
            texture=textures[tag + "Detail"],
            sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
        )
        diffuse = g.obj(
            "TextureSample",
            -1710,
            534,
            texture=textures[tag + "Color"],
            sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR,
        )
        tangent = g.custom("Scan normal", "return normalize(N*2.-1.);", 3, 888, N=(detail, "RGB"))
        world = g.obj(
            "Transform",
            -790,
            1266,
            transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT,
            transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
        )
        g.connect(tangent, world, "")
        shade = g.custom(
            "Sun, bounce and wet contact",
            library + body("Stack"),
            **scene(g),
            Eye=(g.vec("Eye", (-3, 0, 0.8, 0.44)), "RGBA"),
            Shelf=obj(g, "Shelf"),
            NormalWS=world,
            Tint=(diffuse, "RGBA"),
            Rough=(detail, "A"),
        )
        g.out("EMISSIVE_COLOR", shade)
        g.save()
        mesh = graph.load("SM_" + tag)
        assert len(mesh.get_editor_property("static_materials")) == 1
        mesh.set_material(0, g.mat)
        assert A.save_loaded_asset(mesh, False)
