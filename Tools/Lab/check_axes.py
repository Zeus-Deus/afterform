"""Blender-side sign gate. This export configuration preserves X/Z and mirrors Y in Unreal."""
from pathlib import Path
import bpy as b
import numpy as np
R=Path(__file__).resolve().parents[2]
for name in ('Mira','Theo'):
    b.ops.wm.open_mainfile(filepath=str(R/f'SourceArt/Lab/SK_{name}.blend'))
    m=b.data.objects['SK_'+name].data
    ref=np.zeros(len(m.vertices)*3,np.float32);m.shape_keys.key_blocks[0].data.foreach_get('co',ref)
    results=[]
    for key in m.shape_keys.key_blocks:
        if not key.name.startswith('Tissue'): continue
        j='XYZ'.index(key.name[-1]);p=np.empty_like(ref);key.data.foreach_get('co',p)
        delta=(p-ref).reshape(-1,3)*[1.,-1.,1.]
        strongest=delta[np.argmax(np.abs(delta[:,j])),j]
        assert strongest>1.0 and delta[:,j].sum()>0,(name,key.name,strongest)
        results.append(strongest)
    assert len(results)==27
    print('AF PASS Blender signs',name,len(results),'channels')
