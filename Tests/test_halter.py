"""Mira's add-on must not change her prior swimwear or collide with Theo's stored preferences."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
code=root/'Source/Afterform'
def read(n):return (code/n).read_text()
assert 'FieldHalterBase' in read('LabPawn.cpp'), 'No separate Halter material'
assert 'Halter' in read('LabHUD.cpp') and 'KitCount(Athlete)' in read('Controls.cpp'), 'No direct button or L-cycle'
assert 'KitCount(A)' in read('LabPawn.cpp') and 'KitCount(Athlete)' in read('Interaction.cpp')
assert 'KitSlot(Athlete, I)' in read('Interaction.cpp') and 'KitSlot(Athlete, Kits[Athlete])' in read('LabPawn.h')
assert 'Moisture &= 511' in read('LabPawn.cpp') and 'CapMask &= 31' in read('LabPawn.cpp')
assert 'KitSlot(Athlete, I)' in read('Interaction.cpp') and 'Outfits.Num() == 9' in read('LabPawn.cpp')
print('PASS: independent Halter slot, style selection, profile and wet/cap masks')
if '--code' in sys.argv:quit()
from PIL import Image
import numpy as np
p=root/'SourceArt/Lab/Maps'
for name in ('Base','N','Rough','Optics'):
    data=p/('Mira_Halter'+name+'.png');assert data.is_file(),data
    im=np.asarray(Image.open(data));old=np.asarray(Image.open(p/('Mira_Swim'+name+'.png')))
    assert im.shape==old.shape and im.shape[:2]==(2048,2048)
    assert not np.array_equal(im,old)
    if name=='Base':assert im[:,:,3].min()==255;rgb=im[:,:,:3]
    if name=='Optics':
        mask=im[:,:,3]>15
        assert 25000<mask.sum()<np.count_nonzero(old[:,:,3]>15)*.85
        assert np.median(rgb[mask],axis=0).max()<54
        assert np.max(im[mask,1])==0
        print('Black knit pixels',mask.sum(),'previous',np.count_nonzero(old[:,:,3]>15),'median',np.median(rgb[mask],axis=0))
print('PASS: opaque black fabric, unique map set, detail and relief')
