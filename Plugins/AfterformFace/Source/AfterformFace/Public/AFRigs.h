#pragma once
#include <vector>
#include "AFPerformance.h"
namespace af
{
// How a face with its own control names is moved by the usual shapes. Each control is a weighted sum.
struct Part
{
    Shape shape;
    float weight;
};
struct Control
{
    const char* name;
    std::vector<Part> parts;
    float of(const Expression& e) const
    {
        float x = 0;
        for (const Part& p : parts)
            x += e[p.shape] * p.weight;
        return std::clamp(x, 0.f, 1.f);
    }
};
// MetaHuman faces. Written from what the control names mean, with weights set by eye.
inline const std::vector<Control>& metaHuman()
{
    using enum Shape;
    static const std::vector<Control> all = {
        {"browDownL", {{BrowDownL, .85f}}},
        {"browDownR", {{BrowDownR, .85f}}},
        {"browLateralL", {{BrowDownL, .6f}, {BrowInnerUp, .35f}}},
        {"browLateralR", {{BrowDownR, .6f}, {BrowInnerUp, .35f}}},
        {"browRaiseInL", {{BrowInnerUp, 1}, {BrowOuterUpL, .55f}}},
        {"browRaiseInR", {{BrowInnerUp, 1}, {BrowOuterUpR, .55f}}},
        {"browRaiseOuterL", {{BrowOuterUpL, 1}}},
        {"browRaiseOuterR", {{BrowOuterUpR, 1}}},
        {"eyeBlinkL", {{EyeBlinkL, 1}}},
        {"eyeBlinkR", {{EyeBlinkR, 1}}},
        {"eyeWidenL", {{EyeWideL, 1}}},
        {"eyeWidenR", {{EyeWideR, 1}}},
        {"eyeSquintInnerL", {{EyeSquintL, .6f}}},
        {"eyeSquintInnerR", {{EyeSquintR, .6f}}},
        {"eyeCheekRaiseL", {{CheekSquintL, .5f}}},
        {"eyeCheekRaiseR", {{CheekSquintR, .5f}}},
        // Left and right here are directions, and each eye has its own set.
        {"eyeLookLeftL", {{EyeLookOutL, 1}}},
        {"eyeLookLeftR", {{EyeLookInR, 1}}},
        {"eyeLookRightL", {{EyeLookInL, 1}}},
        {"eyeLookRightR", {{EyeLookOutR, 1}}},
        {"eyeLookUpL", {{EyeLookUpL, 1}}},
        {"eyeLookUpR", {{EyeLookUpR, 1}}},
        {"eyeLookDownL", {{EyeLookDownL, 1}}},
        {"eyeLookDownR", {{EyeLookDownR, 1}}},
        {"noseWrinkleL", {{NoseSneerL, 1}}},
        {"noseWrinkleR", {{NoseSneerR, 1}}},
        {"jawOpen", {{JawOpen, 1}}},
        {"jawLeft", {{JawLeft, 1}}},
        {"jawRight", {{JawRight, 1}}},
        {"jawFwd", {{JawForward, 1}}},
        {"jawChinRaiseDL", {{MouthShrugLower, 1}}},
        {"jawChinRaiseDR", {{MouthShrugLower, 1}}},
        {"jawChinRaiseUL", {{MouthShrugUpper, 1}}},
        {"jawChinRaiseUR", {{MouthShrugUpper, 1}}},
        {"mouthLeft", {{MouthLeft, 1}}},
        {"mouthRight", {{MouthRight, 1}}},
        {"mouthLipsTogetherUL", {{MouthClose, 1}}},
        {"mouthLipsTogetherUR", {{MouthClose, 1}}},
        {"mouthLipsTogetherDL", {{MouthClose, 1}}},
        {"mouthLipsTogetherDR", {{MouthClose, 1}}},
        {"mouthFunnelUL", {{MouthFunnel, 1}, {MouthPucker, .5f}}},
        {"mouthFunnelUR", {{MouthFunnel, 1}, {MouthPucker, .5f}}},
        {"mouthFunnelDL", {{MouthFunnel, 1}, {MouthPucker, .5f}}},
        {"mouthFunnelDR", {{MouthFunnel, 1}, {MouthPucker, .5f}}},
        {"mouthLipsPurseUL", {{MouthPucker, 1}}},
        {"mouthLipsPurseUR", {{MouthPucker, 1}}},
        {"mouthLipsPurseDL", {{MouthPucker, 1}}},
        {"mouthLipsPurseDR", {{MouthPucker, 1}}},
        {"mouthCornerPullL", {{MouthSmileL, 1.2f}}},
        {"mouthCornerPullR", {{MouthSmileR, 1.2f}}},
        {"mouthCornerDepressL", {{MouthFrownL, 1}}},
        {"mouthCornerDepressR", {{MouthFrownR, 1}}},
        {"mouthDimpleL", {{MouthDimpleL, 1}}},
        {"mouthDimpleR", {{MouthDimpleR, 1}}},
        {"mouthStretchL", {{MouthStretchL, 1}}},
        {"mouthStretchR", {{MouthStretchR, 1}}},
        {"mouthLowerLipDepressL", {{MouthLowerDownL, 1}}},
        {"mouthLowerLipDepressR", {{MouthLowerDownR, 1}}},
        {"mouthUpperLipRaiseL", {{MouthUpperUpL, 1}}},
        {"mouthUpperLipRaiseR", {{MouthUpperUpR, 1}}},
        {"mouthLowerLipRollInL", {{MouthRollLower, 1}}},
        {"mouthLowerLipRollInR", {{MouthRollLower, 1}}},
        {"mouthUpperLipRollInL", {{MouthRollUpper, 1}}},
        {"mouthUpperLipRollInR", {{MouthRollUpper, 1}}},
        {"mouthPressUL", {{MouthPressL, 1}}},
        {"mouthPressUR", {{MouthPressR, 1}}},
        {"mouthPressDL", {{MouthPressL, 1}}},
        {"mouthPressDR", {{MouthPressR, 1}}},
        {"mouthLipsBlowL", {{CheekPuff, .5f}}},
        {"mouthLipsBlowR", {{CheekPuff, .5f}}},
        {"mouthCheekBlowL", {{CheekPuff, 1}}},
        {"mouthCheekBlowR", {{CheekPuff, 1}}},
        {"tongueOut", {{TongueOut, 1}}},
    };
    return all;
}
} // namespace af
