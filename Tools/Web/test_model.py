"""Validate the single skinned sample used by the browser game, before packaging."""

import argparse
import json
from pathlib import Path
import struct

if not __debug__:
    raise SystemExit('Assertions must be enabled')


def check(model):
    assert model.is_file(), 'No playable character export'
    data = model.read_bytes()
    magic, version, length, size, kind = struct.unpack_from('<4sIII4s', data)
    assert magic == b'glTF' and version == 2 and length == len(data) and kind == b'JSON'
    doc = json.loads(data[20:20+size])
    assert len(doc['skins']) == 1 and len(doc['meshes']) == 1 and not doc.get('animations')
    bones = {doc['nodes'][i]['name'] for i in doc['skins'][0]['joints']}
    assert {'spine','pelvis','head','chest','thigh_l','calf_r','foot_l','hand_r'} <= bones
    mesh = doc['meshes'][0]
    keys = mesh['extras']['targetNames']
    assert len(set(keys)) == len(keys) and not any(mesh['weights'])
    assert {'jawOpen', 'mouthClose', 'eyeBlinkLeft', 'eyeBlinkRight', 'mouthSmileRight', 'TailX', 'TailZ',
            'TissueBellyZ', 'TissueLegRZ', 'TissueHipLZ'} <= set(keys)
    assert len(keys) <= 48, 'Avoid oversized morph atlases'
    materials = {m['name'] for m in doc['materials']}
    assert {'Mira_Base', 'Mira_Hair', 'Mira_Eyes', 'Mira_Shoes', 'Teeth', 'Gums'} <= materials
    assert not doc.get('images') and not doc.get('textures')
    assert not any('uri' in b for b in doc['buffers'])
    for primitive in mesh['primitives']:
        assert {'POSITION', 'NORMAL', 'JOINTS_0', 'WEIGHTS_0'} <= set(primitive['attributes'])
        assert len(primitive.get('targets', [])) == len(keys)
    # Index buffers can contain the three bytes 2e 2e 2f. Paths belong only in the JSON chunk.
    assert b'../' not in data[20:20+size]
    for t in ('/home/', '/Users/', 'file:', '.blend', '.fbx'):
        assert t.encode() not in data and t.encode('utf-16le') not in data
    size2, kind2 = struct.unpack_from('<I4s', data, 20 + size)
    assert kind2 == b'BIN\0' and 28 + size + size2 == length
    assert len(doc['buffers']) == 1 and 0 <= size2 - doc['buffers'][0]['byteLength'] <= 3
    for view in doc['bufferViews']:
        assert view['buffer'] == 0 and view.get('byteOffset', 0) + view['byteLength'] <= size2
    print('PASS', len(bones), 'bones,', len(keys), 'neutral targets,',len(materials),'materials and no external links')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    check(parser.parse_args().model)
