"""Generate unified, fully clothed training meshes and anatomically localized delta bases.
All coordinates are converted to cm before FBX export, X left / -Y forward / Z up.
The smooth sport-knit surface replaces the covered body, so shape changes cannot expose skin underneath.
"""

import sys, math, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from base import create, cache, dest, DATA
import bpy as b, bmesh
from mathutils import Quaternion
import numpy as np


def smooth(lo, hi, x):
    p = np.clip((x - lo) / (hi - lo), 0, 1)
    return p * p * (3 - 2 * p)


def bell(x):
    return np.exp(-x * x)


def mix(start, end, a):
    return start * (1 - a) + end * a


def blur(A, E, passes, factor):
    i, j = E.T
    v = np.r_[i, j]
    n = np.r_[j, i]
    deg = np.bincount(v, minlength=len(A)).clip(1)
    for _ in range(passes):
        mean = np.column_stack([np.bincount(v, weights=c[n], minlength=len(A)) / deg for c in A.T])
        A += factor * (mean - A)
    return A


def bind(src):
    def p(n):
        return np.array(src.data.bones[n].head_local[:], float)

    joints = {
        "root": (None, np.zeros(3)),
        "pelvis": ("root", (p("pelvis.L") + p("pelvis.R")) * 0.5),
        "spine": ("pelvis", p("spine04")),
        "chest": ("spine", p("spine02")),
        "neck": ("chest", p("neck01")),
        "head": ("neck", p("head")),
    }
    for S in "LR":
        suffix = "_" + S.lower()
        parents = [
            ("clav", "chest", "clavicle"),
            ("upperarm", "clav" + suffix, "upperarm01"),
            ("lowerarm", "upperarm" + suffix, "lowerarm01"),
            ("hand", "lowerarm" + suffix, "wrist"),
            ("thigh", "pelvis", "upperleg01"),
            ("calf", "thigh" + suffix, "lowerleg01"),
            ("foot", "calf" + suffix, "foot"),
        ]
        for name, parent, srcname in parents:
            joints[name + suffix] = (parent, p(srcname + "." + S))
    return joints


def group(n):
    suf = "_" + n[-1].lower() if n.endswith((".L", ".R")) else ""
    if n == "root" or n.startswith("pelvis."):
        return "pelvis"
    if n.startswith("spine"):
        return {
            "spine01": "chest",
            "spine02": "chest",
            "spine03": "spine",
            "spine04": "spine",
            "spine05": "pelvis",
        }[n]
    if n.startswith("breast"):
        return "chest"
    if n.startswith("neck"):
        return "neck"
    for pre, t in [
        ("clavicle", "clav"),
        ("shoulder", "clav"),
        ("upperarm", "upperarm"),
        ("lowerarm", "lowerarm"),
        ("wrist", "hand"),
        ("finger", "hand"),
        ("metacarpal", "hand"),
        ("upperleg", "thigh"),
        ("lowerleg", "calf"),
        ("foot", "foot"),
        ("toe", "foot"),
        ("tarsal", "foot"),
    ]:
        if n.startswith(pre):
            return t + suf
    return "head"


def cpu_mesh(ob, sub):
    if sub:
        m = ob.modifiers.new("Smooth", "SUBSURF")
        m.levels = 1
        m.render_levels = 1
        m.uv_smooth = "PRESERVE_BOUNDARIES"
    b.context.view_layer.update()
    dg = b.context.evaluated_depsgraph_get()
    me = b.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    return me


def norm(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def limb(P, a, b):
    t = ((P - a) @ (b - a)) / np.dot(b - a, b - a)
    vec = P - (a + (b - a) * t[:, None])
    return vec, t


def garment(P, me, W, I, J, sex):
    # Coordinates canonicalized to the shoulder/pelvis/ankle spacing. P is in metres.
    P = P.copy()
    E = np.array([e.vertices[:] for e in me.edges])
    arm = sum(
        W[:, I.index(k + "_" + letter)] for k in ["upperarm", "lowerarm", "hand"] for letter in "lr"
    ).clip(0, 1)
    leg = sum(W[:, I.index(k + "_" + letter)] for k in ["thigh", "calf", "foot"] for letter in "lr").clip(
        0, 1
    )
    shoulder = J["upperarm_l"][1][2]
    hip = J["pelvis"][1][2]
    h = shoulder - hip
    X, Y, Z = P.T
    x = np.abs(X)
    side = np.sign(X)
    q = (Z - hip) / h
    Yc = Y + 0.025
    # Compress and bridge under the garment. Remove fine anatomical contours on covered regions.
    base = P.copy()
    shrink = np.zeros(len(P))
    cover = (1 - smooth(1.05, 1.22, q)) * (1 - smooth(0.10, 0.19, x - 0.14) * arm) * smooth(0.14, 0.41, Z)
    armpit = arm * (1 - arm) * 4
    front = smooth(-0.04, -0.107, Y)
    back = smooth(0.008, 0.075, Y)
    amp = cover * (0.48 + 0.38 * front * bell((q - 0.73) / 0.18) + 0.36 * bell((q + 0.14) / 0.19))
    P = blur(P, E, 8, (0.32 * amp.clip(0, 1))[:, None])
    normal = np.array([v.normal[:] for v in me.vertices])
    normal = norm(blur(normal, E, 5, 0.5))
    P += (
        normal
        * (0.0038 * cover + 0.0025 * bell((q + 0.32) / 0.34) + 0.003 * bell((q - 0.26) / 0.17) * (1 - arm))[
            :, None
        ]
    )
    delta = P - base
    P[:, 0] += side * 0.003 * cover * (1 - arm) * bell((q - 0.32) / 0.3)
    # Smooth front panel from left to right with slight tension. Avoid painted-on concavities at the waist.
    if sex:
        P[:, 1] -= 0.012 * bell((q - 0.73) / 0.11) * bell(x / 0.047) * front
        P[:, 1] -= 0.009 * bell((q - 0.56) / 0.115) * bell(x / 0.112) * front
    else:
        P[:, 1] -= 0.006 * bell((q - 0.69) / 0.17) * bell(x / 0.08) * front
    P[:, 1] -= 0.0055 * bell((q - 0.22) / 0.17) * front
    P[:, 1] += back * 0.012 * bell(x / 0.042) * bell((q + 0.1) / 0.2)
    # Soft gathers below ribcage, across the waist and above knees.
    t = Z + 0.057 * np.sin(X * 11 + Y * 18) + 0.011 * np.sin(X * 46 + Y * 25)
    f = (
        (np.sin(174 * t) + 0.47 * np.sin(270 * t + 0.5) + 0.22 * np.sin(142 * t + 3))
        * 0.0016
        * bell((q - 0.28) / 0.14)
        * (1 - arm)
    )
    f += 0.0016 * bell((q - 0.179) / 0.014) * (1 - arm) - 0.001 * bell((q - 0.163) / 0.009)
    f += 0.0011 * bell((Z - J["calf_l"][1][2]) / 0.073) * np.sin(200 * Z + 20 * Y + 47 * x)
    P += normal * f[:, None]
    # Field maps for consistent texture seams and protected limbs.
    armT = np.zeros(len(P))
    armRad = np.zeros_like(P)
    legRad = np.zeros_like(P)
    thighT = np.zeros(len(P))
    calfT = np.zeros(len(P))
    for s, sel in [("l", X >= 0), ("r", X < 0)]:
        R, A = limb(base, J["upperarm_" + s][1], J["lowerarm_" + s][1])
        F, B = limb(base, J["lowerarm_" + s][1], J["hand_" + s][1])
        blend = smooth(0.84, 1.16, A)
        armT[sel] = mix(A, B + 1, blend)[sel]
        armRad[sel] = mix(R, F, blend[:, None])[sel]
        R, A = limb(base, J["thigh_" + s][1], J["calf_" + s][1])
        F, B = limb(base, J["calf_" + s][1], J["foot_" + s][1])
        blend = smooth(0.85, 1.13, A)
        thighT[sel] = A[sel]
        calfT[sel] = B[sel]
        legRad[sel] = mix(R, F, blend[:, None])[sel]
    armGate = smooth(0.05, 0.97, arm)
    legGate = smooth(0.02, 0.91, leg)
    sleeveline = armT - 0.56
    collar = q - 1.11 + 0.045 * front - 0.12 * (x / 0.091) ** 2
    P += normal * (0.0017 * bell(sleeveline / 0.035) * armGate + 0.002 * bell(collar / 0.024))[:, None]
    # Keep a continuous full-length lower garment. Fits over the integrated trainer socks.
    P += (
        normal
        * (0.0018 * bell((thighT - 0.54) / 0.018) * legGate + 0.0015 * bell((q - 0.171) / 0.014) * (1 - arm))[
            :, None
        ]
    )
    P = blur(P, E, 1, (0.16 * cover)[:, None])
    fields = np.column_stack([base, normal, arm, leg, armT, q, thighT, calfT, legRad, collar])
    # Exposed shape keys. UE uses [-1,1] with separate asymmetric UI mapping.
    masks = {}
    morphs = {}
    chest = (
        bell((q - 0.737) / (0.164 if sex else 0.182))
        * smooth(-0.051, -0.131, Y)
        * (1 - armGate)
        * bell((x - 0.068) / 0.091)
    )
    dx = side * (x - 0.046) * 0.33
    morphs["Chest"] = (
        np.column_stack(
            [dx, -(0.068 if sex else 0.048) * np.ones_like(Z), 0.028 * np.tanh((q - 0.79) * 8) - 0.006]
        )
        * chest[:, None]
    )
    shoulderW = (
        bell((q - 0.97) / 0.26)
        * smooth(0.05, 0.178, x)
        * (1 - smooth(0.16, 0.76, armT) * armGate)
        * (1 - smooth(0.22, 0.31, x))
    )
    morphs["Shoulders"] = (
        np.column_stack([side * 0.035, -0.009 * front, 0.012 * bell((q - 1.03) / 0.085)]) * shoulderW[:, None]
    )
    belly = bell((q - 0.267) / 0.33) * smooth(-0.02, -0.115, Y) * (1 - armGate) * bell(x / 0.151)
    morphs["Abdomen"] = np.column_stack(
        [
            X * 0.27 * bell((q - 0.23) / 0.33) * (1 - armGate) * (1 - smooth(0.14, 0.226, x)),
            -belly * 0.103,
            0.014 * belly * np.tanh((q - 0.34) * 7),
        ]
    )
    # Arms, thighs, and calf volume scale around centerlines rather than scaling the whole rig.
    armMask = (
        armGate
        * (0.84 * bell((armT - 0.41) / 0.44) + 0.48 * bell((armT - 1.36) / 0.39))
        * smooth(-0.12, 0.08, armT)
    )
    morphs["Arms"] = armRad * armMask[:, None] * 0.61
    legMask = (
        legGate
        * (0.86 * bell((thighT - 0.29) / 0.48) + 0.72 * bell((calfT - 0.34) / 0.32))
        * smooth(-0.28, 0.13, thighT)
        * (1 - smooth(0.49, 0.61, calfT))
    )
    morphs["Legs"] = legRad * legMask[:, None] * 0.45
    # Prevent widening the medial thigh into its counterpart.
    morphs["Legs"][:, 0] *= np.where(legRad[:, 0] * side < 0, smooth(0.012, 0.065, x), 1)
    glute = bell((q + 0.093) / 0.225) * smooth(-0.002, 0.08, Y) * (1 - armGate)
    morphs["Hips"] = np.column_stack(
        [
            X * 0.19 * bell((q + 0.014) / 0.32) * (1 - armGate),
            0.061 * glute,
            0.015 * glute * np.tanh((q + 0.07) * 7),
        ]
    )
    morphs["Breath"] = np.column_stack(
        [
            X * 0.019 * bell((q - 0.59) / 0.32) * (1 - armGate),
            -0.0053 * front * bell((q - 0.53) / 0.41) * (1 - armGate),
            0.0042 * bell((q - 0.77) / 0.34) * (1 - armGate),
        ]
    )
    for s, direction in [("L", 1), ("R", -1)]:
        lateral = smooth(-0.015, 0.057, direction * X)
        masks["Chest" + s] = chest * lateral
        masks["Hip" + s] = glute * lateral
        masks["Leg" + s] = legMask * lateral * bell((thighT - 0.28) / 0.56)
        masks["Arm" + s] = armMask * lateral * bell((armT - 0.37) / 0.48)
    masks["Belly"] = belly
    # Each centimetre-valued axis has a smooth boundary and a low-amplitude compensating bulge.
    for key, m in masks.items():
        m = blur(m[:, None], E, 3, 0.4)[:, 0]
        m = m / max(0.01, m.max())
        m[m < 0.003] = 0
        for k, axis in enumerate("XYZ"):
            v = np.zeros_like(P)
            v[:, k] = m
            v -= normal * (m * normal[:, k] * 0.19)[:, None]
            # The -Y forward / Z up FBX path mirrors the Y basis into UE mesh space.
            # Author the whole compensating vector with the opposite sign for this one key.
            # All imported +1 targets must drive the corresponding positive bind-space axis.
            morphs["Tissue" + key + axis] = (-0.04 if axis == "Y" else 0.04) * v
    for k in morphs:
        morphs[k] = blur(morphs[k], E, 3, 0.39)
        morphs[k][np.linalg.norm(morphs[k], axis=-1) < 0.00004] = 0
    # Footwear conversion leaves the ankle and toe topology intact for the pool kit.
    ankle = legGate * smooth(0.107, 0.145, Z) * (1 - smooth(0.194, 0.230, Z))
    morphs["SockFit"] = -legRad * (0.21 * ankle)[:, None]
    morphs["Summer"] = (
        -normal
        * (
            f
            + 0.0017 * bell(sleeveline / 0.035) * armGate
            + 0.002 * bell(collar / 0.024)
            + 0.0018 * bell((thighT - 0.54) / 0.018) * legGate
            + 0.0015 * bell((q - 0.171) / 0.014) * (1 - arm)
        )[:, None]
    )
    if sex:
        from correct import condition, stabilize

        morphs = condition(P, E, morphs, blur)
        me.calc_loop_triangles()
        tris = np.array([triangle.vertices[:] for triangle in me.loop_triangles])
        morphs = stabilize(P, tris, morphs, True)
    return P, fields, morphs


def build(name):
    body, src, parts = create(name)
    isf = name == "Mira"
    J = bind(src)
    I = list(J)
    # Keep feet for barefoot race kits. Shoe variants cut away the hidden area using opacity.
    for mod in body.modifiers:
        if "Delete.shoes05" in mod.name:
            mod.show_viewport = False
    for bone in src.pose.bones:
        if bone.name.startswith("finger"):
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = Quaternion(
                (1, 0, 0), math.radians(9 if bone.name[6] == "1" else 11 + (int(bone.name[6]) - 2) * 2.8)
            )
    b.context.view_layer.update()
    verts = []
    faces = []
    loops = []
    mats = []
    weights = []
    keys = {}
    faceids = []
    bases = {}
    shoes = None
    extras = {}
    ranges = {}
    for idx, (part, obj) in enumerate(parts.items()):
        me = cpu_mesh(obj, part == "Base")
        P = np.array([v.co[:] for v in me.vertices], float)
        W = np.zeros((len(P), len(I)))
        groups = list(obj.vertex_groups.keys())
        bones = set(src.data.bones.keys())
        indices = {a: I.index(group(n)) for a, n in enumerate(groups) if n in bones}
        for v in me.vertices:
            for w in v.groups:
                if w.group in indices:
                    W[v.index, indices[w.group]] += w.weight
        if part in ["Eyes", "Hair", "Eyebrows", "Eyelashes"]:
            W[:] = 0
            W[:, I.index("head")] = 1
            if part == "Hair" and isf:
                anchor = smooth(1.47, 1.27, P[:, 2]) * smooth(-0.008, 0.052, P[:, 1])
                W[:, I.index("head")] -= anchor
                W[:, I.index("chest")] += anchor
        if part == "Clothes":
            # Moderate flared sock cuff, cut level and cover the tights by several centimetres.
            sel = P[:, 2] > 0.119
            for sign in (-1, 1):
                k = sel & (P[:, 0] * sign > 0)
                xy = P[k, :2]
                C = xy.mean(0)
                P[k, :2] = C + (xy - C) * (1 + 0.13 * smooth(0.135, 0.20, P[k, 2]))[:, None]
                P[k, 2] = mix(P[k, 2], 0.217, smooth(0.194, 0.204, P[k, 2]))
            shoes = P.copy()
            W[:] = 0
            for letter, select in [("l", P[:, 0] >= 0), ("r", P[:, 0] < 0)]:
                foot = smooth(0.135, 0.076, P[:, 2])
                W[select, I.index("foot_" + letter)] = foot[select]
                W[select, I.index("calf_" + letter)] = 1 - foot[select]
        bad = W.sum(1) < 0.001
        W[bad, I.index("pelvis")] = 1
        W[np.arange(len(W))[:, None], np.argsort(W, axis=1)[:, :-4]] = 0
        W /= W.sum(1)[:, None]
        if part == "Base":
            P, fields, keys = garment(P, me, W, I, J, isf)

            # Keep authored muscle wrinkles separate from the lid/gesture shapes.
            def group_weight(n):
                if n not in groups:
                    return np.zeros(len(P))
                j = groups.index(n)
                return np.array([sum(vg.weight for vg in v.groups if vg.group == j) for v in me.vertices])

            upper = group_weight("orbicularis03.L") + group_weight("orbicularis03.R")
            lower = group_weight("orbicularis04.L") + group_weight("orbicularis04.R")
            blink = np.zeros_like(P)
            blink[:, 2] = -0.0086 * upper + 0.0036 * lower
            blink[:, 1] = -0.00084 * (upper + lower)
            smile = np.zeros_like(P)
            cheek = group_weight("risorius03.L") + group_weight("risorius03.R")
            lip = group_weight("oris03.L") + group_weight("oris03.R")
            smile[:, 2] = 0.003 * cheek + 0.0008 * lip
            smile[:, 0] = np.sign(P[:, 0]) * (0.00125 * cheek + 0.0006 * lip)
            extras["Blink"] = [(0, blink)]
            extras["Smile"] = [(0, smile)]
            me.calc_loop_triangles()
            tris = np.array([t.vertices[:] for t in me.loop_triangles])
            uv = np.array([l.uv[:] for l in me.uv_layers.active.data])
            uvt = uv[np.array([t.loops[:] for t in me.loop_triangles])]
            np.savez(
                cache / (name + "_atlas.npz"),
                fields=fields.astype("f"),
                tris=tris.astype("i"),
                uvt=uvt.astype("f"),
            )
        start = sum(map(len, verts))
        ranges[part] = (start, len(P))
        if part == "Eyes":
            look = np.zeros_like(P)
            for sign in (-1, 1):
                K = P[:, 0] * sign > 0
                Q = P[K]
                c = np.linalg.lstsq(np.c_[2 * Q, np.ones(len(Q))], (Q**2).sum(1), rcond=None)[0][:3]
                # Level the male downward gaze; preserve natural eye separation.
                P[K] = (Q - c) @ np.array(Quaternion((1, 0, 0), -0.035 if isf else -0.104).to_matrix()).T + c
                look[K] = (P[K] - c) @ np.array(Quaternion((0, 0, 1), 0.115).to_matrix()).T + c - P[K]
            extras["Look"] = [(start, look)]
        if part == "Eyelashes":
            h = src.data.bones["eye.L"].head_local.z - (0.0004 if isf else 0.0026)
            v = P[:, 2] - h
            D = np.zeros_like(P)
            D[:, 2] = np.where(v > 0, -0.0079, 0.0027) * bell((abs(P[:, 0]) - 0.031) / 0.022)
            D[:, 1] = -0.00072
            extras["Blink"].append((start, D))
        if part == "Hair" and isf:
            tail = smooth(1.539, 1.235, P[:, 2]) * smooth(0.022, 0.069, P[:, 1])
            extras["TailX"] = [(start, np.column_stack([tail * 0.06, tail * 0.004, tail * 0.004]))]
            extras["TailZ"] = [(start, np.column_stack([tail * 0, tail * 0.058, tail * 0.03]))]
        verts.append(P)
        weights.append(W)
        for f in me.polygons:
            faces.append(tuple(start + v for v in f.vertices))
            faceids.append(idx)
        loops.append(np.array([l.uv[:] for l in me.uv_layers.active.data]))
        mats.append(part if part != "Clothes" else "Shoes")
        print(
            "AFPART",
            name,
            part,
            len(P),
            int(bad.sum()),
            np.round(P.min(0), 3),
            np.round(P.max(0), 3),
            flush=True,
        )
    P = np.concatenate(verts)
    W = np.concatenate(weights)
    minZ = shoes[:, 2].min()
    scale = (171 if isf else 185) / (P[:, 2].max() - minZ)
    shift = np.array([0.0, 0.0, minZ])
    for ob in list(b.data.objects):
        b.data.objects.remove(ob, do_unlink=True)
    b.context.scene.unit_settings.system = "METRIC"
    b.context.scene.unit_settings.scale_length = 0.01
    joints = {
        n: [parent, ((p - shift) * scale).tolist() if n != "root" else [0, 0, 0]]
        for n, (parent, p) in J.items()
    }
    (cache / (name + "_bind.json")).write_text(
        json.dumps(
            {
                "bones": joints,
                "sole": ((shoes - shift) * scale)[::3].tolist(),
                "size": scale,
                "to_floor": float((verts[0][:, 2].min() - minZ) * scale),
            }
        )
    )
    mesh = b.data.meshes.new(name + "_knit")
    mesh.from_pydata((P - shift) * scale, [], faces)
    mesh.update()
    assert not mesh.validate()
    mesh.shade_smooth()
    ob = b.data.objects.new("SK_" + name, mesh)
    b.context.scene.collection.objects.link(ob)
    uv = mesh.uv_layers.new(name="SurfaceUV")
    uv.data.foreach_set("uv", np.concatenate(loops).astype("f").ravel())
    for ma in mats:
        mesh.materials.append(b.data.materials.new(name + "_" + ma))
    mesh.polygons.foreach_set("material_index", np.array(faceids, "i"))
    ob.shape_key_add(name="Basis", from_mix=False)
    pos = (P - shift) * scale
    for n, delta in keys.items():
        key = ob.shape_key_add(name=n, from_mix=False)
        key.slider_min = -1
        key.slider_max = 1
        key.value = 0.0
        D = pos.copy()
        D[: len(delta)] += delta * scale
        key.data.foreach_set("co", D.astype("f").ravel())
    for n, segments in extras.items():
        key = ob.shape_key_add(name=n, from_mix=False)
        key.slider_min = -1
        key.slider_max = 1
        key.value = 0.0
        D = pos.copy()
        for start, delta in segments:
            D[start : start + len(delta)] += delta * scale
        key.data.foreach_set("co", D.astype("f").ravel())
    n = ranges["Base"][1]
    norm_names = ["Chest", "Abdomen", "Hips", "Arms", "Legs", "Shoulders", "Breath", "Summer", "SockFit"]
    for r in ["ChestL", "ChestR", "Belly", "HipL", "HipR", "LegL", "LegR", "ArmL", "ArmR"]:
        norm_names.extend("Tissue" + r + a for a in "XYZ")
    np.savez(
        cache / (name + "_contact.npz"),
        position=pos[:n].astype("f"),
        triangles=tris,
        weights=W[:n].astype("f"),
        delta=np.stack([keys[k] * scale for k in norm_names]).astype("f"),
        names=norm_names,
    )
    b.ops.object.armature_add(enter_editmode=True)
    arm = b.context.object
    arm.name = "Armature"
    edit = arm.data.edit_bones
    edit.remove(edit[0])
    eb = {}
    for n, (parent, p) in joints.items():
        bone = edit.new(n)
        bone.head = p
        bone.tail = [p[0], p[1] + 4, p[2]]
        eb[n] = bone
        if parent:
            bone.parent = eb[parent]
    b.ops.object.mode_set(mode="OBJECT")
    ob.parent = arm
    ob.modifiers.new("Rig", "ARMATURE").object = arm
    for i, n in enumerate(I):
        vg = ob.vertex_groups.new(name=n)
        for k in np.flatnonzero(W[:, i] > 0.0001):
            vg.add([int(k)], float(W[k, i]), "REPLACE")
    b.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    ob.select_set(True)
    b.context.view_layer.objects.active = ob
    b.context.preferences.filepaths.save_version = 0
    b.ops.export_scene.fbx(
        filepath=str(dest / ("SK_" + name + ".fbx")),
        use_selection=True,
        apply_scale_options="FBX_SCALE_UNITS",
        apply_unit_scale=True,
        use_mesh_modifiers=False,
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="STRIP",
    )
    b.ops.wm.save_as_mainfile(filepath=str(cache / (name + ".blend")))
    print("AF GENERATED", name, len(P), len(faces), len(keys), list(joints), flush=True)


if __name__ == "__main__":
    for n in sys.argv[sys.argv.index("--") + 1 :] or ["Mira", "Theo"]:
        build(n)
