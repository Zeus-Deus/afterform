"""Generate sport knit, seam hardware and hair materials. The original suit is never removed."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from shaders import Graph, u, image, load, E

from shaders import A, D

if not A.does_asset_exist(D + "/Knit"):
    image("Knit")
masked = dict(blend_mode=u.BlendMode.BLEND_MASKED, two_sided=True, opacity_mask_clip_value=0.465)
# A masked pass writes underwater depth before UE Single Layer Water. The optional
# translucent pass draws only exposed, wet fibres. Both share the exact same simulation.
for smooth in (False, True):
    g = (
        Graph(
            "Voile",
            two_sided=True,
            blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
            translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
            translucency_pass=u.MaterialTranslucencyPass.MTP_BEFORE_DOF,
        )
        if smooth
        else Graph("Vest", **masked)
    )
    uv = g.obj("TextureCoordinate")
    vc = g.obj("VertexColor")
    tex = g.tex("Knit")
    shell = g.par("Shell")
    rain = g.par("WeaveWet", 1.0)
    w = g.custom("Water carried by thread", "return saturate(State.r*Gain);", 1, -900, State=vc, Gain=rain)
    color = g.custom(
        "Absorbent cotton or hydrophobic shell",
        """
    float print=smoothstep(.22,.62,Pigment.g);
    float3 sky=lerp(float3(1.,1.,1.),float3(.055,.54,.595),ShellMode*print);
    return Pigment*sky*lerp(1.,lerp(.655,.84,ShellMode),Water)*(1.-.08*State.b);
    """,
        3,
        -410,
        Pigment=(tex, "RGB"),
        ShellMode=shell,
        Water=w,
        State=vc,
    )
    g.out("BASE_COLOR", color)
    g.out(
        "ROUGHNESS",
        g.custom(
            "Saturated microfibres",
            "return lerp(.69,.33,Water)-.061*ShellMode;",
            1,
            -172,
            Water=w,
            ShellMode=shell,
        ),
    )
    g.out("SPECULAR", 0.28)
    g.out(
        "NORMAL",
        g.custom(
            "Diagonal rib and top stitch",
            """
    float2 st=Coord*float2(1120.,638.);
    float k=saturate(1.-max(fwidth(st.x),fwidth(st.y))*.31);
    float2 rib=sin(st*3.14159265+sin(st.yx*3.14159265)*.75)*float2(.21,.17)*k;
    float hem=Coord.y>.925?.098*sin(278.*Coord.y):0.;
    float fold=.023*sin(Coord.y*222.+Coord.x*55.)+.028*sin(137.*Coord.x+Coord.y*43.);
    return normalize(float3(rib+float2(fold,hem),1.));
    """,
            3,
            180,
            Coord=uv,
        ),
    )
    alpha = g.custom(
        "Fibre coverage over opaque underlayer",
        """
    float white=smoothstep(.24,.62,Pigment.g);
    float gauze=lerp(.415,.022,ShellMode);
    return 1.-Water*gauze*white*saturate(Transmit);
    """,
        1,
        392,
        Water=w,
        Pigment=(tex, "RGB"),
        ShellMode=shell,
        Transmit=g.par("Transmission", 1.0),
    )
    if smooth:
        # Avoid opaque two-sided self-blending: draw facing surfaces, preserving panel reversals.
        g.out(
            "EMISSIVE_COLOR",
            g.custom(
                "Diffuse transmission from sky",
                "return Pigment*float3(.089,.094,.1)*(.46+.54*Water);",
                3,
                693,
                Pigment=(tex, "RGB"),
                Water=w,
            ),
        )
        g.out(
            "OPACITY",
            g.custom(
                "Exposed fibres only",
                """
float front = Facing>0. ? 1. : .87;
return State.g < .08 && Water>.025 ? Coverage*front : 0.;
""",
                1,
                589,
                State=vc,
                Water=w,
                Coverage=alpha,
                Facing=g.obj("TwoSidedSign"),
            ),
        )
    else:
        dith = g.obj("MaterialFunctionCall", -210, 539)
        f = load("/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA")
        assert dith.set_material_function(f)
        g.connect(alpha, dith, str(E.get_material_expression_input_names(dith)[0]))
        g.out(
            "OPACITY_MASK",
            g.custom(
                "Depth or fallback",
                """
return Smooth>.5 ? (State.g>=.08 || Water<=.025 ? 1. : 0.) : lerp(Dots,1.,smoothstep(.15,.83,State.g));
""",
                1,
                740,
                Smooth=g.par("UseVoile"),
                State=vc,
                Water=w,
                Dots=dith,
            ),
        )
    g.save()
for key, col, r, metal in [
    ("Zip", (0.92, 0.56, 0.165), 0.205, 0.83),
    ("Cord", (0.79, 0.091, 0.012), 0.49, 0),
    ("Carbon", (0.009, 0.032, 0.046), 0.39, 0.15),
    ("Accent", (0.03, 0.57, 0.45), 0.29, 0.17),
    ("Indicator", (0.985, 0.203, 0.033), 0.34, 0.08),
]:
    g = Graph(key, two_sided=True)
    g.out("BASE_COLOR", col)
    g.out("ROUGHNESS", r)
    g.out("METALLIC", metal)
    g.save()
# Keep original scalp fibres, replace only the tail below the tie for the long-hair example.
g = Graph("Scalp", **masked, used_with_skeletal_mesh=True, used_with_morph_targets=True)
tex = g.tex("/Game/Lab/Maps/Mira_Hair")
wet = g.par("HairWet")
g.out(
    "BASE_COLOR",
    g.custom("Wet undercoat", "return Base*(1.-.39*Water);", 3, -450, Base=(tex, "RGB"), Water=wet),
)
g.out("NORMAL", g.tex("/Game/Lab/Maps/Mira_HairN", True), "RGB")
g.out("ROUGHNESS", g.custom("Film", "return .55-.23*Water;", 1, -110, Water=wet))
g.out("SPECULAR", 0.215)
pivot = g.obj("VertexInterpolator")
g.connect(g.obj("PreSkinnedPosition"), pivot, "")
mask = g.custom(
    "Gather into the elastic",
    """
// Existing short hair remains over the skull. Taper only the old tied bundle at the nape.
// Even the forward-curving tips of the original tail reach ~4 cm behind
// the head axis. Suppress their detached ends without losing the temples.
float behind=smoothstep(1.65,4.05,-Rest.y);
float radial=length(float2(Rest.x,(-Rest.y-8.6)*.91));
float scatter=.17*sin(11.9*Rest.x+2.7*Rest.y)+.11*sin(23.1*Rest.x-5.8*Rest.y);
float rim=Height+.49*min(radial,5.5)-1.08+scatter;
float guard=smoothstep(Height-9.0,Height-7.5,Rest.z);
return Alpha*guard*lerp(1.,smoothstep(rim-1.10,rim+.44,Rest.z),behind);
""",
    1,
    235,
    Alpha=(tex, "A"),
    Rest=pivot,
    Height=g.par("GatherHeight", 155.45),
)
g.out("OPACITY_MASK", mask)
g.save()
g = Graph("Fibres", **masked)
uv = g.obj("TextureCoordinate")
vc = g.obj("VertexColor")
wet = g.par("HairWet")
g.out(
    "BASE_COLOR",
    g.custom(
        "Chestnut flyaways",
        """
float2 axis=float2(Coord.x,Coord.y);
float flow=axis.x+.011*sin(9.*axis.y+State.r*8.);
float strand=sin(flow*51.+.16*sin(axis.y*18.))*sin(flow*81.+axis.y*3.);
// Pigment is linear. Match the fitted chestnut undercoat on a lit two-sided ribbon.
return float3(.0229,.0095,.0049)*(.57+.25*strand+1.23*State.r)*lerp(1.,.53,Water)*(.83+.29*axis.y);
""",
        3,
        -330,
        Coord=uv,
        State=vc,
        Water=wet,
    ),
)
g.out("SPECULAR", 0.122)
g.out("ROUGHNESS", g.custom("Combed fibres", "return .575-.22*Water;", 1, 12, Water=wet))
g.out(
    "NORMAL",
    g.custom(
        "Ridge",
        "return normalize(float3(.26*sin(Coord.x*47.+1.7*sin(Coord.y*10.)),.035,1.));",
        3,
        174,
        Coord=uv,
    ),
)
g.out(
    "OPACITY_MASK",
    g.custom(
        "Split tips",
        """
// Taper is geometric. Subpixel cards cannot support 9 alternating
// holes across their width; retire those grooves in favour of a solid centre.
float f=abs(Coord.x-.5)*2.;
float band=(1.-smoothstep(.007,.058,fwidth(Coord.x)))*(1.-smoothstep(.63,.91,Coord.y));
float strand=sin(Coord.x*59.+.59*sin(Coord.y*15.));
return saturate(1.11-f*.69+.17*strand*band);
""",
        1,
        325,
        Coord=uv,
    ),
)
g.save()
# This second garment is loaded through the stand-alone Blender exporter, with
# a corner UV seam down the back and no dependence on the demo knit atlas.
g = Graph("Cape", two_sided=True)
uv = g.obj("TextureCoordinate")
vc = g.obj("VertexColor")
shell = g.par("Shell")
g.out(
    "BASE_COLOR",
    g.custom(
        "Twill, facing and stitched double hem",
        """
float2 st=Coord;
float side=abs(st.x-.5);
float phase=st.y+.004*cos(st.x*40.);
float2 yarn=st*float2(690.,360.);
float3 pigment=lerp(float3(.021,.116,.127),float3(.064,.207,.248),Shell);
float satin=smoothstep(.454,.462,side)+smoothstep(.936,.942,phase);
pigment=lerp(pigment,float3(.006,.032,.042),saturate(satin));
float edge=1.-smoothstep(.0022,.0038,min(abs(phase-.936),abs(phase-.914)));
float braid=1.-smoothstep(.0012,.0027,abs(side-.456));
pigment=lerp(pigment,float3(.87,.488,.151),max(edge,braid));
float twill=sin(6.283185*(yarn.x+.52*yarn.y))*sin(yarn.y*3.141593);
float folded=.96+.04*sin(93.*st.x+3.*st.y)+.08*twill*saturate(1.-length(fwidth(yarn))*.6);
return pigment*folded*(1.-.33*State.r);
""",
        3,
        -220,
        Coord=uv,
        State=vc,
        Shell=shell,
    ),
)
g.out("ROUGHNESS", g.custom("Saturated wool", "return lerp(.74,.37,State.r);", 1, 22, State=vc))
g.out(
    "NORMAL",
    g.custom(
        "Subtle diagonal weave",
        """
float2 st=Coord*float2(601.,319.);
float3 n=float3(.10*sin(st.x*6.28+.5*st.y),.08*sin(st.y*6.28),1.);
n.xy*=saturate(1.-length(fwidth(st))*.6);
return normalize(n);
""",
        3,
        222,
        Coord=uv,
    ),
)
g.out("SPECULAR", 0.22)
g.save()
print("PASS Shore wardrobe authored")
