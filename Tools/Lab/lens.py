"""Glints are evaluated at runtime from the actual ray, spherical cornea and light directions."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
CODE = """
float3 d0 = PosWS-GlobeL;
float3 d1 = PosWS-GlobeR;
float3 r = dot(d0,d0)<dot(d1,d1) ? d0 : d1;
float enabled = step(.5, dot(GlobeL-GlobeR, GlobeL-GlobeR));
// GlobeL/R track the centres of curvature of the clear corneas, not the
// centres of the larger eyeballs. Broadening below is angular, not baked UV paint.
float3 N = normalize(r+float3(0,0,.0001));
float3 V = normalize(ViewWS);
float3 A = normalize(SunWS+float3(0,0,.0001));
float3 B = normalize(FillWS+float3(0,0,.0001));
// A smooth overlying cornea, not the normals in the concave iris bed.
float3 R = reflect(-V,N);
float n = saturate(dot(V,N));
float aa = min(.12, max(.012, length(ddx(R))*.22 + length(ddy(R))*.22));
float key = min(2.,length(SunWS)) * (1-smoothstep(.058-aa,.146+aa,length(R-A))) * saturate(5*dot(N,A));
// Angular window footprint in the reflected ray. Flatten it in the emitter's
// own frame so a turn of the head moves the glint rather than rotating a decal.
float3 H = normalize(cross(float3(0,0,1),B)+float3(.00001,0,0));
float3 U = cross(B,H);
float2 plane = abs(float2(dot(R,H),dot(R,U)));
// Diffuse corners of the broad source, rather than a hard white rectangle.
float2 pane=plane/float2(.151,.084);
float edge=sqrt(dot(pane*pane,pane*pane));
float window = min(2.,length(FillWS)) * (1.-smoothstep(.31-aa,1.38+aa,edge))*saturate(6*dot(N,B))*smoothstep(.7,.82,dot(B,R));
float3 top = normalize(HeadUpWS+float3(0,0,.001));
float eyelid = dot(top,r);
float LidShade = 1.-.54*smoothstep(.115,.438,eyelid+.43*LidClosure);
// Let the tear meniscus turn up towards the corners, but attenuate the
// return near the canthi rather than drawing a bright line across the eye.
float3 lateral = normalize(GlobeL-GlobeR+float3(.001,0,0));
float x = abs(dot(lateral,r));
float tearY = eyelid+.443-.119*x*x-.21*LidClosure;
float meniscus = (1.-smoothstep(.006,.061,abs(tearY)))*(1.-smoothstep(.64,1.11,x));
float rim = meniscus*(.029+.092*saturate(dot(N,B)))*min(1.,length(FillWS));
float fresnel = .015 + .077*pow(1.-n,4);
return enabled * smoothstep(.18,.48,n) * (LidShade*((key*1.97)*float3(1,.943,.858) + (window*1.05)*float3(.84,.924,1.)) + float3(.56,.67,.71)*(rim+fresnel*saturate(R.z)));
"""


def glints(add):
    controls = {}
    for i, name in enumerate(("GlobeL", "GlobeR", "SunWS", "FillWS")):
        v = add(u.MaterialExpressionVectorParameter, -1160, 310 + 173 * i)
        v.set_editor_property("parameter_name", name)
        v.set_editor_property("default_value", u.LinearColor(0, 0, 0, 0))
        controls[name] = v
    controls["PosWS"] = add(u.MaterialExpressionWorldPosition, -1140, -110)
    controls["ViewWS"] = add(u.MaterialExpressionCameraVectorWS, -1140, 126)
    direction = add(u.MaterialExpressionVectorParameter, -1160, 1040)
    direction.set_editor_property("parameter_name", "HeadUpWS")
    direction.set_editor_property("default_value", u.LinearColor(0, 0, 1, 0))
    close = add(u.MaterialExpressionScalarParameter, -1160, 1260)
    close.set_editor_property("parameter_name", "LidClosure")
    close.set_editor_property("default_value", 0.0)
    controls["HeadUpWS"] = direction
    controls["LidClosure"] = close
    node = add(u.MaterialExpressionCustom, -483, 325)
    node.set_editor_property("description", "Curved corneal reflection")
    node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for n in controls:
        t = u.CustomInput()
        t.set_editor_property("input_name", n)
        pins.append(t)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("code", CODE)
    for label, v in controls.items():
        assert E.connect_material_expressions(v, "", node, label)
    assert E.connect_material_property(node, "", P.MP_EMISSIVE_COLOR)
