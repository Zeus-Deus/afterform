"""Mira's image-gen-inspired string halter remains a non-default selectable kit."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
code=root/'Source/Afterform'
def read(n):return (code/n).read_text()
assert 'FieldHalterBase' in read('LabPawn.cpp'), 'No separate Halter material'
hud=read('LabHUD.cpp')
assert ('Halter' in hud or 'Blue/white' in hud) and 'KitCount(Athlete)' in read('Controls.cpp'), 'No direct button or L-cycle'
assert 'Button(70,TEXT("Waterline / F10")' in hud and 'Button(71, TEXT("Blue/white")' in hud, 'Wardrobe action IDs collide'
assert 'else if (Code == 71 && Athlete == 0)' in read('LabPawn.cpp'), 'Blue/white button has no kit-4 action'
assert 'KitCount(A)' in read('LabPawn.cpp') and 'KitCount(Athlete)' in read('Interaction.cpp')
assert 'KitSlot(Athlete, I)' in read('Interaction.cpp') and 'KitSlot(Athlete, Kits[Athlete])' in read('LabPawn.h')
assert 'Moisture &= 511' in read('LabPawn.cpp') and 'CapMask &= 31' in read('LabPawn.cpp')
assert 'KitSlot(Athlete, I)' in read('Interaction.cpp') and 'Outfits.Num() == 9' in read('LabPawn.cpp')
halter=(root/'Tools/Lab/halter.py').read_text()
assert 'horizontal blue-and-white' in halter and 'string ties' in halter, 'Pattern does not declare the image-gen construction'
assert all(token in halter for token in ('cup_width', 'bridge', 'under|=bridge')), 'Pattern lost triangle/string construction'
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
        fabric=rgb[mask]
        blue=(fabric[:,2]>fabric[:,0]+28)&(fabric[:,2]>fabric[:,1]+8)
        white=(fabric.min(1)>178)
        assert blue.mean()>.20, 'No pale-blue fabric bands'
        assert white.mean()>.08, 'No contrasting white binding/stripe'
        assert np.percentile(fabric[:,2],75)>150, 'Fabric is still too dark'
        print('Striped halter pixels',mask.sum(),'blue',round(float(blue.mean()),3),'white',round(float(white.mean()),3))
print('PASS: opaque blue-white string halter, unique maps, detail and relief')
