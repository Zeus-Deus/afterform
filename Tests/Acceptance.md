# Game validation contract

- Loading /Game/Hall/L_Gallery must spawn the native lab pawn, not the default spectator. Both full-body meshes, 20-joint clips, 47 morphs for Mira and 45 for Theo, and the correct reference-bone transforms must match after cook as well as in-editor.
- Both character tabs, all body and mechanical sliders, manual inputs and every motion button use the same routes in a capture and in the live controller. Holding a slider endpoint must stay bounded. Swapping characters must restore their own profiles.
- With motion disabled every dynamic weight must be zero; enabled motion must produce a bounded nonzero response during running or landing. Standing still after a stop must allow recovery. Check matched on/off footage, not just a nonzero number.
- A jump must include a visible crouch, airborne phase and landing; moving must change world position and not just phase. Check zoomed and full-body camera framing, direction change and the course limits.
- Build the distributed executable, launch its own content, exercise it and inspect actual rendered gameplay; the editor binary alone is not a shipping test.
- Every cold room cut and character change must include both backdrop and subject on the first frame. Exercise HDR and Lumen separately, including cap, wardrobe and wet/dry changes.
- In a clean profile, hover with the spatial glove, hide it temporarily without interrupting the grip and change the sign of a held grab. Paused stepping must advance exactly four solver samples at normal or slow speed. Repeat at changed firmness on the same triangle.
- Wet finish, hand display, eye response, expression and hair detail must not alter the recorded motion. Verify actual image differences between pairs with identical pose and contact traces, and check material coverage independently.
- An extracted copy must contain the same executable and packs recorded in the evidence index. Check writable state outside the install and independently rebuild the editable source.
