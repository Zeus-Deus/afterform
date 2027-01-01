#include "LabPawn.h"
#include "ShoreLab.h"
#include "ShoalStudy.h"
#include "CowlStudy.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Engine/Texture2D.h"
#include "UObject/ConstructorHelpers.h"
#include "Atlas.inl"

ALabHUD::ALabHUD()
{
    static ConstructorHelpers::FObjectFinder<UTexture2D> FontPack(TEXT("/Game/Lab/UI/TypeAtlas.TypeAtlas"));
    Atlas = FontPack.Object;
}
void ALabHUD::DrawHUD()
{
    Super::DrawHUD();
    if (!Canvas || !PlayerOwner)
        return;
    ALabPawn* L = Cast<ALabPawn>(PlayerOwner->GetPawn());
    if (!L || !L->StillPath.IsEmpty())
        return;
    if (!L->bReady)
    {
        DrawText(TEXT("Afterform: athlete or motion data missing. Check Content/Motion.  /  Esc to quit"), FLinearColor::Red, 40,
                 50);
        return;
    }
    float S = FMath::Min(Canvas->SizeY / 900.f, Canvas->SizeX / 1290.f);
    S = FMath::Max(S, .3f);
    L->ControlScale = S;
    L->ScreenWidth = Canvas->SizeX;
    L->ScreenHeight = Canvas->SizeY;
    const float W = Canvas->SizeX / S, H = Canvas->SizeY / S, X = L->PanelLeft(), Y = L->PanelTop();
    L->Hits.Reset();
    using C = FLinearColor;
    auto Col = [](uint32 V, float Alpha = 1.f)
    {
        auto O = FLinearColor::FromSRGBColor(FColor((V >> 16) & 255, (V >> 8) & 255, V & 255));
        O.A = Alpha;
        return O;
    };
    const C Panel = Col(0x10191D, .982), Accent = Col(L->Athlete ? 0xFFBD83 : 0x78E6CF), Ink = Col(0x142125),
            White = Col(0xF5F8F9), Quiet = Col(0xAEC0C5), Hair = Col(0x35444A), Pill = Col(0x253339);
    auto Rect = [&](float x, float y, float a, float h, C c) { DrawRect(c, x * S, y * S, a * S, h * S); };
    auto Line = [&](double x, double y, double x2, double y2, float z, C c)
    { DrawLine(x * S, y * S, x2 * S, y2 * S, c, z * S); };
    auto Text = [&](FString Label, float x, float y, int Size, C Tint, bool Bold = false, float Align = 0.f)
    {
        if (!Atlas)
            return;
        auto Index = [](TCHAR Chr) { return FMath::Clamp(int(Chr) - 32, 0, 94); };
        const int Face = Bold ? 1 : 0;
        const float K = Size * S / 42.f;
        float Advance = 0;
        for (TCHAR Chr : Label)
            Advance += AFWidth[Face][Index(Chr)];
        float Left = x * S - Advance * K * Align;
        for (TCHAR Chr : Label)
        {
            int J = Index(Chr);
            if (J > 0)
                DrawTexture(Atlas, Left - 4 * K, y * S - 31 * K, 61 * K, 62 * K, ((J % 16) * 64 + 1) / 1024.f,
                            ((J / 16 + Face * 6) * 64 + 1) / 1024.f, 61 / 1024.f, 62 / 1024.f, Tint);
            Left += AFWidth[Face][J] * K;
        }
    };
    auto Hit = [&](int Id, float x, float y, float w, float h)
    {
        L->Hits.Add({Id, x, y, w, h});
        return L->Mouse.X >= x && L->Mouse.X <= x + w && L->Mouse.Y >= y && L->Mouse.Y <= y + h;
    };
    auto Round = [&](float x, float y, float w, float h, float r, C c)
    {
        Rect(x, y + r, w, h - 2 * r, c);
        int n = FMath::Max(1, FMath::CeilToInt(r * S));
        for (int i = 0; i < n; ++i)
        {
            float u = (i + .5f) * r / n;
            float a = r - FMath::Sqrt(FMath::Max(0.f, r * r - (r - u) * (r - u)));
            Rect(x + a, y + i * r / n, w - 2 * a, r / n + .03, c);
            Rect(x + a, y + h - (i + 1) * r / n, w - 2 * a, r / n + .03, c);
        }
    };
    auto Button = [&](int Id, const TCHAR* Word, float x, float y, float w, float h, bool On = false)
    {
        bool Hover = Hit(Id, x, y, w, h);
        Round(x, y, w, h, 7, On ? Accent : (Hover ? Col(0x3E535B) : Pill));
        Text(Word, x + w * .5f, y + h * .5f, 15, On ? Ink : White, true, .5f);
    };
    if (L->Shoal)
    {
        const auto& Water = *L->Shoal;
        if (!Water.bHud || L->bLoading) return;
        const float Bar = W * .5f - 620;
        Round(Bar, H - 115, 1240, 95, 14, Col(0x102326, .955f));
        Text(TEXT("AFTERFORM    /    SHOAL"), Bar + 18, H - 90, 17, Accent, true);
        Text(Water.Readout(), Bar + 246, H - 90, 17, White);
        // The retry button stays visible; briefly acknowledge photos before
        // returning to the persistent reason that the studio did not open.
        const FString Hint = L->MessageTTL > 0.f ? L->Note :
            Water.Hold == FShoalStudy::EHold::Assets ? TEXT("Check lab data  /  F7 retry lab  /  Esc quit") :
            Water.RoomHeld() ? TEXT("Low GPU memory  /  F7 retry lab  /  Esc quit") :
            FString::Printf(TEXT("Drag water  /  RMB look  /  M float  /  L light  /  P photo  /  O optics: %s"), Water.DrawingLabel());
        Text(Hint, Bar + 1222, H - 90, 16, Water.RoomHeld() || L->MessageTTL > 0.f ? Accent : Quiet, false, 1.f);
        const TCHAR* Views[] = {TEXT("Shore"), TEXT("Float"), TEXT("Aerial"), TEXT("Drift"), TEXT("Impact"), TEXT("Wash")};
        for (int I = 0; I < 6; ++I)
            Button(12 + I, Views[I], Bar + 16 + I * 68, H - 70, 63, 37, Water.View == I);
        Button(4, Water.bPaused ? TEXT("Play") : TEXT("Pause"), Bar + 438, H - 70, 74, 37);
        Button(5, TEXT("Step"), Bar + 517, H - 70, 67, 37);
        Button(6, Water.bCalm ? TEXT("Add swell") : TEXT("Still water"), Bar + 589, H - 70, 93, 37);
        Button(7, TEXT("Drop"), Bar + 687, H - 70, 70, 37);
        Button(8, TEXT("Reset"), Bar + 762, H - 70, 71, 37);
        const TCHAR* Tier[] = {TEXT("Low detail"), TEXT("Medium detail"), TEXT("High detail")};
        Button(9, Tier[Water.Quality], Bar + 851, H - 70, 141, 37);
        Button(10, TEXT("Hide   H"), Bar + 1010, H - 70, 91, 37);
        Button(11, Water.RoomHeld() ? TEXT("Retry   F7") : TEXT("Lab   Esc"), Bar + 1106, H - 70, 116, 37);
        // Buttons win first-match hit testing. The rest of the drawn strip still consumes input.
        Hit(INDEX_NONE, Bar, H - 115, 1240, 95);
        return;
    }
    if (L->Cowl)
    {
        const auto& Study = *L->Cowl;
        if (!Study.bHud)
            return;
        const float Bar = W * .5f - 560;
        Round(Bar, H - 115, 1120, 95, 14, Col(0x102326, .955f));
        Text(TEXT("AFTERFORM    /    COWL"), Bar + 18, H - 90, 17, Accent, true);
        Text(Study.Readout(), Bar + 246, H - 90, 17, White);
        Text(L->MessageTTL > 0.f ? L->Note : TEXT("Arrows lean  /  Drag body or skirt  /  RMB orbit  /  H hide"),
             Bar + 1102, H - 90, 16, Quiet, false, 1.f);
        const TCHAR* Angles[] = {TEXT("Front"), TEXT("Neckline"), TEXT("Side"), TEXT("Back")};
        const TCHAR* Poses[] = {TEXT("Move"), TEXT("Upright"), TEXT("Forward"), TEXT("Left"), TEXT("Right")};
        for (int I = 0; I < 4; ++I)
            Button(100 + I, Angles[I], Bar + 16 + I * 84, H - 70, 79, 37, Study.View == I);
        for (int I = 0; I < 5; ++I)
            Button(110 + I, Poses[I], Bar + 366 + I * 80, H - 70, 75, 37, I == 0 && Study.bMoving);
        Button(120, Study.bFree ? TEXT("Free   B") : TEXT("Guided B"), Bar + 780, H - 70, 82, 37, Study.bFree);
        Button(121, TEXT("Load   L"), Bar + 867, H - 70, 76, 37, Study.bLoad);
        Button(122, Study.bPaused ? TEXT("Play") : TEXT("Pause"), Bar + 948, H - 70, 70, 37);
        Button(124, TEXT("Lab   Esc"), Bar + 1023, H - 70, 82, 37);
        Hit(INDEX_NONE, Bar, H - 115, 1120, 95);
        return;
    }
    if (L->bLoading || L->LoadFade > 0.f)
    {
        const float A = L->LoadFade;
        Rect(0, 0, W, H, Col(0x0F191D, A));
        for (int k = 0; k < 3; ++k)
            Line(W * .5f - 25 + k * 18, H * .5f - 62, W * .5f - 10 + k * 18, H * .5f - 105 - k * 7, 10,
                 Col(0x78E6CF, A));
        Text(TEXT("AFTERFORM"), W * .5f, H * .5f + 6, 39, Col(0xEFF5F8, A), true, .5);
        Text(TEXT("Preparing the motion studio"), W * .5f, H * .5f + 57, 19, Col(0xACBEC4, A), false, .5);
        Rect(W * .5f - 143, H * .5f + 108, 286, 3, Col(0x2C414B, A));
        float U = (FMath::Sin((FPlatformTime::Seconds() - L->StartTime) * 3.2) + 1) * .5f;
        Rect(W * .5f - 143 + U * 210, H * .5f + 108, 76, 3, Col(0x78E6CF, A));
        return;
    }
    if(L->Shore){
        auto& D=*L->Shore;if(!L->bPanel)return;
        using F=FShoreLab;
        float xx=X,yy=Y+7.f;
        Round(xx,yy,268,620,16,Panel);
        Text(TEXT("AFTERFORM    /    07"),xx+20,yy+29,15,Accent,true);
        Text(TEXT("Waterline"),xx+19,yy+64,30,White,true);
        if(D.Mode==F::Fitting&&L->Athlete==0)Button(F::PatternStudy,D.bArtist?TEXT("Vest / C"):TEXT("Cape / C"),xx+163,yy+46,87,34,D.bArtist);
        Text(D.bArtist?TEXT("IMPORTED PATTERN"):TEXT("STUDY"),xx+20,yy+106,13,Quiet,true);
        const TCHAR* Names[]={TEXT("Pool exit"),TEXT("Fasteners"),TEXT("Hair turn"),TEXT("Pressure"),TEXT("Stride")};
        for(int i=0;i<5;i++)Button(F::Pool+i,Names[i],xx+18+(i%2)*119,yy+122+(i/2)*41,113,35,D.Mode==i);
        Button(F::Actor,L->Athlete?TEXT("Theo   /  Tab"):TEXT("Mira   /  Tab"),xx+137,yy+204,113,35);
        Text(TEXT("CLOSURE"),xx+20,yy+264,13,Quiet,true);
        for(int i=0;i<3;i++) Button(F::Slider+i,i==0?TEXT("Zip"):i==1?TEXT("Tie"):TEXT("Tear"),xx+18+79*i,yy+280,74,35,D.Fastening==i);
        Button(F::Pull,D.Mode==F::Pressure?TEXT("Press / Enter"):TEXT("Pull / Enter"),xx+18,yy+322,113,35);Button(F::Mend,TEXT("Reset seam"),xx+137,yy+322,113,35);
        Text(TEXT("LAYERS"),xx+20,yy+384,13,Quiet,true);
        Button(F::Cloth,TEXT("Cloth"),xx+18,yy+400,113,35,D.Enabled(af::Fabric));Button(F::Guides,D.bLong?TEXT("Hair"):TEXT("Short hair"),xx+137,yy+400,113,35,D.Enabled(af::Guides)&&D.bLong);
        Button(F::Water,TEXT("Water"),xx+18,yy+441,113,35,D.Enabled(af::Water));Button(F::Feedback,TEXT("Feedback"),xx+137,yy+441,113,35,D.bFeedback&&D.Enabled(af::Fabric)&&D.Enabled(af::Tissue));
        Button(F::Tissue,TEXT("Tissue"),xx+18,yy+482,113,35,D.Enabled(af::Tissue));Button(F::Shell,D.bTechnical?TEXT("Shell"):TEXT("Cotton"),xx+137,yy+482,113,35);
        Button(F::Reference,D.bBaseline?TEXT("Motion / B"):TEXT("Live / B"),xx+18,yy+533,113,39,!D.bBaseline);
        Button(F::Quality,D.Level==1?TEXT("Lite"):D.Level==2?TEXT("Balanced"):TEXT("Hero"),xx+137,yy+533,113,39);
        Button(F::Back,TEXT("Movement Lab   /   F10"),xx+18,yy+581,232,30);
        // A narrow transport column keeps the hem, shoe contact and waterline unobstructed.
        float xf=W-276;
        Round(xf,yy,254,183,14,Panel);
        Text(D.bBaseline?TEXT("ANIMATION ONLY"):D.Tier()==af::Tier::Dormant?TEXT("SLEEPING"):TEXT("LIVE LAYERS"),xf+18,yy+25,14,Accent,true);
        Text(FString::Printf(TEXT("%.2f s"),D.Seconds),xf+235,yy+25,14,Quiet,true,1.f);
        Text(FString::Printf(TEXT("%d closed    /    %.1f cm gap"),D.Garment->ClosedStitches(),D.Opening),xf+18,yy+55,15,White);
        int Rows=int(D.Garment->Cloth.stitches.size());
        for(int I=0;I<Rows;I++){
            float Unit=218.f/Rows;
            Rect(xf+18+Unit*I,yy+75,FMath::Max(1.f,Unit-2.f),5,D.Garment->Cloth.seam.closed(I)?Accent:Hair);
        }
        Text(FString::Printf(TEXT("Fabric   %.0f%% wet"),D.Damp*100.f),xf+18,yy+103,15,White);
        if(D.bLong)Text(FString::Printf(TEXT("Hair   %.0f%%"),D.HairFilm.moisture*100.f),xf+235,yy+103,15,White,false,1.f);
        Text(FString::Printf(TEXT("Hem   %.1f cm"),D.Hem),xf+18,yy+131,15,White);
        if(D.bLong)Text(FString::Printf(TEXT("Tip   %.1f cm"),D.HairLag),xf+235,yy+131,15,White,false,1.f);
        Text(FString::Printf(TEXT("Layer CPU    %.2f ms"),D.CpuMs+D.DrawMs),xf+18,yy+159,14,Quiet);
        const float Bar=yy+195;
        Round(xf,Bar,254,262,14,Panel);
        Text(TEXT("PLAYBACK"),xf+18,Bar+23,13,Quiet,true);
        Button(F::Replay,TEXT("Replay / R"),xf+16,Bar+43,107,34);
        Button(F::Pause,L->bPaused?TEXT("Play / P"):TEXT("Pause / P"),xf+131,Bar+43,107,34,L->bPaused);
        Button(F::Slow,TEXT("0.35x / T"),xf+16,Bar+84,107,34,L->bSlow);
        Button(F::StepFrame,TEXT("Step / F5"),xf+131,Bar+84,107,34);
        Button(F::Wind,TEXT("Wind / 9"),xf+16,Bar+125,107,34,D.bWind);
        Button(F::Drip,D.Mode==F::Exit?TEXT("Dive / 8"):TEXT("Soak / 8"),xf+131,Bar+125,107,34,D.Mode==F::Exit?D.Lens==6:D.bWet);
        const TCHAR* Views[]={TEXT("Follow"),TEXT("Front"),TEXT("Side"),TEXT("Rear"),TEXT("Detail"),TEXT("Face"),TEXT("Surface")};
        const auto LensLabel=FString::Printf(TEXT("%s / V"),Views[D.Lens]);
        Button(F::Camera,*LensLabel,xf+16,Bar+166,107,34);
        if(D.bLong)Button(F::DrawDebug,TEXT("Guides / G"),xf+131,Bar+166,107,34,D.bDebug);
        else Button(F::CycleLight,TEXT("Light / F6"),xf+131,Bar+166,107,34);
        Button(F::Hud,TEXT("Hide controls   /   H"),xf+16,Bar+207,222,37);
        const float Hint=Bar+274;
        Round(xf,Hint,254,120,14,Panel);
        Text(D.bBaseline?TEXT("B   /   Return to live"):
            D.Mode==F::Pressure?TEXT("Drag the probes"):
            D.Mode==F::Swing?TEXT("R   /   Repeat the head turn"):
            D.Mode==F::Exit?TEXT("8   /   Underwater camera"):
            D.Fastening==1?TEXT("Pull a cord end sideways"):D.Fastening==0?TEXT("Drag the zip up or down"):TEXT("Pull across the seam"),xf+17,Hint+22,15,Accent,true);
        Text(TEXT("Left drag    Move fabric"),xf+17,Hint+50,15,White);
        Text(TEXT("Right drag    Orbit"),xf+17,Hint+75,15,White);
        Text(TEXT("Wheel    Zoom or pull"),xf+17,Hint+99,15,White);
        if(L->MessageTTL<=0.f){
            Round(xf,Hint+132,254,39,10,Panel);
            Text(TEXT("E   Export CSV     F9   Still"),xf+127,Hint+151,14,Quiet,true,.5f);
        }
        if(L->MessageTTL>0.f){Round(xf,Hint+132,254,41,10,Panel);Text(L->Note,xf+127,Hint+152,13,Accent,true,.5f);}
        return;
    }
    auto Cursor = [&]()
    {
        // The triangle stays alive through the rebound. The ghost hand should not:
        // on release return to the user's real pointer or the control they clicked.
        const bool Recorded = L->bReplaying && L->Held.Valid() && L->bHolding;
        const bool Pinned = Recorded || (L->bHolding && L->Held.Valid() && (!L->bShowHand || L->bGrabCamera));
        if (!L->bShowHand && !Pinned)
            return;
        const float cx = Pinned ? L->ContactScreen.X : L->Mouse.X;
        const float cy = Pinned ? L->ContactScreen.Y : L->Mouse.Y;
        const bool Closed = L->HandMode == 5 || (L->bHolding && L->HandMode != 4);
        C Mark = Recorded ? Col(0xffbe80) : (L->bPalmOver || Closed ? Accent : White);
        auto Ring = [&](FVector2D O, float R, C Color)
        {
            for (int k = 0; k < 32; ++k)
            {
                double a = k * 2. * PI / 32, b = (k + 1) * 2. * PI / 32;
                Line(O.X + R * FMath::Cos(a), O.Y + R * FMath::Sin(a), O.X + R * FMath::Cos(b),
                     O.Y + R * FMath::Sin(b), 1.85, Color);
            }
        };
        if (L->Held.Valid() && (Closed || L->ContactAge < .42))
        {
            const FVector2D Q = L->ContactScreen;
            Ring(Q, 10 + FMath::Min(17., L->ContactAge * 105), Col(0x102124, .8));
            Ring(Q, 8 + FMath::Min(17., L->ContactAge * 105), Mark);
            if (Closed && !L->bClearSight)
                Line(cx, cy, Q.X, Q.Y, 2.15, Mark);
        }
        if (L->bPalmOver && !Closed)
            Ring({cx, cy}, 8, Mark);
        if (!L->bClearSight && L->Held.Valid() && L->ContactAge < .28 && L->HandMode == 4)
        {
            const auto Q = L->ContactScreen;
            const float U = FMath::Clamp(float(L->ContactAge / .24), 0.f, 1.f);
            for (int j = 0; j < 3; ++j)
                Line(Q.X - 54 + U * 82, Q.Y - 13 + j * 9, Q.X - 22 + U * 54, Q.Y - 17 + j * 9, 2, Mark);
        }
        // A compact readout beside the silhouette follows the target rather than
        // the cursor. Keep the contact itself and both control rails unobstructed.
        const bool Live = L->Held.Valid() && (!L->bReplaying || Recorded);
        const FVector2D Q = Live ? L->ContactScreen : L->Mouse;
        if (L->bPanel && (Live || L->bPalmOver) && Q.X > 365 && Q.X < W - 292 && Q.Y > Y + 16 && Q.Y < Y + 797)
        {
            const float Start = 375.f, End = W - 302.f, BW = 139.f, BH = Live ? 55.f : 34.f;
            const float Space = FMath::Clamp(204.f / FMath::Max(.45f, L->Zoom), 152.f, 245.f);
            const bool PreferRight = Live ? L->bCalloutRight : Q.X > (W * .5f + (L->bCompare ? 37.f : 73.f));
            const float ToLeft = Q.X - Start - BW, ToRight = End - Q.X - BW;
            const bool Right =
                PreferRight ? (ToRight >= Space || ToRight > ToLeft) : (ToLeft < Space && ToRight > ToLeft);
            const float Edge =
                Right ? FMath::Min(End - BW, float(Q.X) + Space) : FMath::Max(Start, float(Q.X) - Space - BW);
            const float Level = FMath::Clamp(float(Q.Y) - 75.f, Y + 65.f, Y + 795.f - BH);
            const float Corner = Edge + (Right ? 0.f : BW);
            const float xMark = Edge + BW * .5f;
            if (FMath::Abs(Corner - Q.X) > 68.)
            {
                const FVector2D A =
                    Q + (FVector2D(Corner, Level + BH * .5f) - Q).GetSafeNormal() * (Live ? 31.f : 14.f);
                Line(A.X, A.Y, Corner, Level + BH * .5f, 1.15f, Col(0xb9d7d2, .68f));
                Round(Edge, Level, BW, BH, 8, Col(0x111d21));
                Text(L->RegionTitle(), xMark, Level + 17.f, 15, White, true, .5f);
                if (Live)
                {
                    const bool Depth =
                        L->HandMode == afterform::LocalContact::Grab && FMath::Abs(L->GripDepth) > .01f;
                    const float Travel =
                        Depth ? float(L->Pressure.Dot(L->Held.Normal) * 10.) : L->CurrentIndent * 10.f;
                    const TCHAR* Metric = Depth ? (Travel < 0.f ? TEXT("Press") : TEXT("Pull")) : TEXT("Travel");
                    Text(FString::Printf(TEXT("%s  %.1f mm"), Metric, FMath::Abs(Travel)), xMark, Level + 38.f, 14,
                         Mark, true, .5f);
                }
            }
        }
        // Keep the outside ring and readout, but leave the centre visible.
        if (L->bClearSight)
            return;
        Round(cx - 3, cy - 3, 6, 6, 3, Ink);
        if (L->bGloveVisible)
        {
            Round(cx - 2, cy - 2, 4, 4, 2, Mark);
            return;
        }
        // Open palm / clasp silhouettes, drawn independently of OS cursor capture.
        for (int Pass = 0; Pass < 2; ++Pass)
        {
            const float D = Pass ? 0 : 1.75f;
            C Fill = Pass ? Mark : Ink;
            Round(cx + 8 - D, cy + 18 - D, 24 + 2 * D, 18 + 2 * D, 8, Fill);
            for (int j = 0; j < 4; ++j)
            {
                float dy = Closed ? 16 + (j == 3 ? 2 : 0) : (j == 0 ? 7 : j == 1 ? 4 : j == 2 ? 6 : 11);
                Round(cx + 8 + 6.25f * j - D, cy + dy - D, 5.25 + 2 * D, 22 - dy + 2 * D, 2.5f + D, Fill);
            }
            Line(cx + 10, cy + 28, cx + 3, cy + 20, 6 + 2 * D, Fill);
            Round(cx + 1 - D, cy + 17 - D, 6 + 2 * D, 6 + 2 * D, 3 + D, Fill);
        }
    };
    if (!L->bPanel)
    {
        if (!L->bCapture)
        {
            Round(18, 18, 161, 39, 9, Panel);
            Text(TEXT("H   Show controls"), 99, 37, 15, White, true, .5);
            Hit(19, 18, 18, 161, 39);
        }
        Cursor();
        return;
    }
    Round(X + 2, Y + 4, 338, 864, 16, Col(0x000000, .15f));
    Round(X, Y, 338, 864, 16, Panel);
    for (int k = 0; k < 3; ++k)
        Line(X + 22 + k * 8, Y + 49, X + 29 + k * 8, Y + 33 - k * 3, 4.4, Accent);
    Text(TEXT("AFTERFORM"), X + 60, Y + 39, 22, White, true);
    Button(54, L->bLightPanel ? TEXT("Body / F2") : TEXT("Lights / F2"), X + 210, Y + 20, 108, 38);
    Rect(X + 21, Y + 72, 296, 1, Hair);
    Text(TEXT("CHARACTER"), X + 21, Y + 96, 13, Quiet, true);
    Button(10, TEXT("Mira"), X + 20, Y + 115, 145, 39, L->Athlete == 0);
    Button(11, TEXT("Theo"), X + 173, Y + 115, 145, 39, L->Athlete == 1);
    if (L->bLightPanel)
    {
        const auto& Edit = L->CurrentLighting();
        const TCHAR* Rooms[] = {TEXT("TRACK"), TEXT("DAYLIGHT"), TEXT("POOL DECK"), TEXT("PORTRAIT")};
        Text(FString::Printf(TEXT("LIGHTING   /   %s"), Rooms[L->Stage]), X + 21, Y + 183, 13, Quiet, true);
        const FString Look = FString::Printf(TEXT("%s / F6"), L->LookName());
        Button(69, *Look, X + 202, Y + 167, 116, 32, L->PhotoLook[L->Stage] != 0);
        const TCHAR* Labels[] = {TEXT("Direction"), TEXT("Height"), TEXT("Key light"), TEXT("Fill light"),
                                 TEXT("Rim light"), TEXT("Warmth"), TEXT("Exposure")};
        const float Readings[] = {Edit.Yaw(), Edit.Pitch(),  Edit.Key(),     Edit.Fill(),
                                  Edit.Rim(), Edit.Warmth(), Edit.Exposure()};
        for (int i = 0; i < FRoomLightEdit::Count; ++i)
        {
            const float Pos = Y + 221 + 44 * i, Left = X + 129, V = Edit.Dial[i];
            const bool Active = Hit(60 + i, X + 111, Pos - 19, 207, 38) || L->Drag == 60 + i;
            const FString Value = i < 2   ? FString::Printf(TEXT("%+.0f"), Readings[i])
                                  : i < 5 ? FString::Printf(TEXT("%.2fx"), Readings[i])
                                          : FString::Printf(TEXT("%+.2f"), Readings[i]);
            Text(Labels[i], X + 21, Pos, 16, Active ? Accent : White);
            Round(Left, Pos - 2.5f, 144, 5, 2.5, Hair);
            const float From = (i < 2 || i > 4) ? .5f : 0.f;
            Rect(Left + 144 * FMath::Min(V, From), Pos - 2.5f, 144 * FMath::Abs(V - From), 5, Accent);
            Rect(Left + 71, Pos - 6, 2, 12, Quiet);
            const float Radius = Active ? 8.f : 6.f;
            Round(Left + 144 * V - Radius, Pos - Radius, Radius * 2, Radius * 2, Radius, Active ? White : Accent);
            Text(Value, X + 305, Pos, 13, Active ? White : Quiet, true, .5f);
        }
        Button(55, TEXT("Reset lights"), X + 20, Y + 527, 144, 38);
        Button(56, TEXT("Save PNG / F9"), X + 173, Y + 527, 144, 38);
        Button(59, L->bStrandSupport ? TEXT("Strands / F4") : TEXT("Fitted hair"), X + 20, Y + 575, 144, 38,
               L->bStrandSupport && L->bFibreDetail);
        Button(57, L->bHeadshot ? TEXT("Return / F8") : TEXT("Close-up / F8"), X + 173, Y + 575, 144, 38,
               L->bHeadshot);
    }
    else
    {
        Text(TEXT("BODY SHAPE"), X + 21, Y + 183, 13, Quiet, true);
        bool Hover = Hit(18, X + 251, Y + 168, 68, 31);
        Text(TEXT("Reset"), X + 268, Y + 183, 14, Hover ? White : Accent, true);
        const TCHAR* Names[] = {TEXT("Chest"),   TEXT("Abdomen"),   TEXT("Hips"),     TEXT("Arms"),
                                TEXT("Legs"),    TEXT("Shoulders"), TEXT("Firmness"), TEXT("Damping"),
                                TEXT("Support"), TEXT("Response")};
        auto Slider = [&](int K, float y)
        {
            const bool Active = Hit(K, X + 111, y - 17, 205, 34) || L->Drag == K;
            float A = L->Settings().Knob[K];
            float x = X + 129;
            Text(Names[K], X + 21, y, 16, Active ? Accent : White);
            Round(x, y - 2.5f, 144, 5, 2.5, Hair);
            if (A > 0)
                Rect(x, y - 2.5f, 144 * A, 5, K > 5 && !L->Tissue->bSimulate ? Quiet : Accent);
            float R = Active ? 8 : 6;
            Round(x + A * 144 - R, y - R, 2 * R, 2 * R, R, Active ? White : Accent);
            Text(FString::FromInt(FMath::RoundToInt(A * 100)), X + 303, y, 14, Active ? White : Quiet, true, .5f);
        };
        for (int k = 0; k < 6; ++k)
            Slider(k, Y + 214 + k * 37);
        Rect(X + 21, Y + 427, 296, 1, Hair);
        Text(TEXT("TISSUE DYNAMICS"), X + 21, Y + 452, 13, Quiet, true);
        Button(16, L->Tissue->bSimulate ? TEXT("On") : TEXT("Off"), X + 261, Y + 438, 57, 28, L->Tissue->bSimulate);
        for (int k = 6; k < 10; ++k)
            Slider(k, Y + 487 + (k - 6) * 37);
    }
    Rect(X + 21, Y + 626, 296, 1, Hair);
    Text(TEXT("MOTION PREVIEW"), X + 21, Y + 651, 13, Quiet, true);
    Button(70,TEXT("Waterline / F10"),X+166,Y+635,152,32);
    Button(12, TEXT("Idle"), X + 20, Y + 674, 65, 37, L->JumpPhase < 0 && L->Preview == 0 && L->Speed <= 4);
    Button(13, TEXT("Walk"), X + 91, Y + 674, 70, 37,
           L->JumpPhase < 0 && (L->Preview == 1 || (L->Speed > 4 && L->RunFrac < .5)));
    Button(14, TEXT("Run"), X + 167, Y + 674, 67, 37, L->JumpPhase < 0 && (L->Preview == 2 || L->RunFrac >= .5));
    Button(15, TEXT("Jump"), X + 240, Y + 674, 78, 37, L->JumpPhase >= 0);
    Button(21, L->bPaused ? TEXT("Resume") : TEXT("Pause"), X + 20, Y + 723, 98, 36, L->bPaused);
    Button(17, TEXT("0.35x"), X + 124, Y + 723, 80, 36, L->bSlow);
    Button(22, TEXT("Chase"), X + 210, Y + 723, 108, 36, L->bFollow);
    Button(23, TEXT("Save profiles"), X + 20, Y + 779, 144, 37);
    Button(20, TEXT("Recenter"), X + 171, Y + 779, 147, 37);
    Text(TEXT("H  Hide panel"), X + 23, Y + 840, 13, Quiet);
    Hit(19, X + 18, Y + 823, 120, 31);
    Button(68, TEXT("Step / F5"), X + 140, Y + 824, 94, 31, L->bPaused);
    Text(TEXT("Esc  Exit"), X + 255, Y + 840, 13, Quiet);
    Hit(25, X + 246, Y + 823, 76, 31);
    // Live measurements are solver offsets, not arbitrary progress bars.
    const float tx = W - 288, ty = Y;
    Round(tx, ty, 267, 122, 13, Panel);
    Hit(24, tx, ty, 267, 91);
    Hit(24, tx, ty + 91, 180, 31);
    const TCHAR* Region[] = {TEXT("Chest"), TEXT("Chest"), TEXT("Abdomen"), TEXT("Hips"), TEXT("Hips"),
                             TEXT("Legs"),  TEXT("Legs"),  TEXT("Arms"),    TEXT("Arms")};
    const bool PressPlot = L->bMeasureNormal && L->HasHand();
    const bool Peak = PressPlot && L->LastPeak > .025f;
    Text(PressPlot ? FString(TEXT("Local  /  normal")) : FString(Region[L->FocusRegion]) + TEXT("  /  vertical"),
         tx + 17, ty + 24, 15, White, true);
    Text(FString::Printf(TEXT("%+.1f mm"), L->Readout()), tx + 215, ty + 24, 15, Accent, true, .5);
    for (int j = 0; j < 3; ++j)
        Rect(tx + 18, ty + 47 + 21 * j, 231, 1, j == 1 ? Col(0x5D7177) : Hair);
    for (int j = 1; j < 125; ++j)
    {
        auto Point = [&](int i)
        {
            return ty + 68
                   - FMath::Clamp(L->Signals[(L->Cursor + i) % 125] * (PressPlot ? .46f : 1.17f), -25.f, 25.f);
        };
        Line(tx + 18 + (j - 1) * 1.864f, Point(j - 1), tx + 18 + j * 1.864f, Point(j), 1.8f, Accent);
    }
    if (Peak)
        Text(FString::Printf(TEXT("Peak travel   %.1f mm"), L->LastPeak), tx + 18, ty + 106, 13, Quiet);
    else
        Text(PressPlot ? TEXT("2 s   /   + pull    - press") : TEXT("2 s   /   click to cycle"), tx + 18, ty + 106,
             13, Quiet);
    bool ExportHover = Hit(45, tx + 181, ty + 91, 85, 31);
    Text(TEXT("CSV   /   E"), tx + 222, ty + 106, 13, ExportHover ? White : Accent, true, .5f);
    Round(tx, ty + 134, 267, 139, 12, Panel);
    Text(TEXT("PRESETS"), tx + 16, ty + 160, 13, Quiet, true);
    if (L->LastTake[L->Athlete].Ready() && !L->bHolding)
        Button(53, TEXT("Repeat / Enter"), tx + 112, ty + 144, 141, 29);
    else if (L->bReplaying)
        Text(TEXT("REPEATING"), tx + 181, ty + 160, 13, Col(0xFFBE80), true, .5f);
    Button(28, TEXT("Lean"), tx + 14, ty + 179, 76, 35, L->Style == 0);
    Button(29, TEXT("Power"), tx + 96, ty + 179, 76, 35, L->Style == 1);
    Button(30, TEXT("Soft"), tx + 178, ty + 179, 75, 35, L->Style == 2);
    Button(26, TEXT("Compare  /  V"), tx + 14, ty + 223, 119, 35, L->bCompare);
    Button(27, L->Tissue->bNeural ? TEXT("Neural  /  N") : TEXT("Spring  /  N"), tx + 139, ty + 223, 114, 35,
           L->Tissue->bNeural);
    Round(tx, ty + 285, 267, 122, 12, Panel);
    Text(TEXT("OUTFIT"), tx + 16, ty + 306, 13, Quiet, true);
    const int Outfit = L->Kits[L->Athlete];
    Button(67, TEXT("Wet / 8"), tx + 72, ty + 293, 57, 26, L->IsWet());
    if (Outfit >= 2)
        Button(52, TEXT("Cap / 7"), tx + 133, ty + 293, 57, 26, L->HasCap());
    const TCHAR* Drapes[] = {TEXT("Drape 9"), TEXT("Skirt 9"), TEXT("Cape 9")};
    Button(72, Drapes[L->DrapeChoice], tx + 194, ty + 293, 59, 26, L->DrapeChoice != 0);
    Button(31, TEXT("Training"), tx + 14, ty + 323, 116, 32, Outfit == 0);
    Button(32, TEXT("Shorts"), tx + 137, ty + 323, 116, 32, Outfit == 1);
    if (L->Athlete == 0)
    {
        Button(33, TEXT("1-piece"), tx + 14, ty + 362, 77, 32, Outfit == 2);
        Button(34, TEXT("2-piece"), tx + 95, ty + 362, 77, 32, Outfit == 3);
        Button(71, TEXT("Blue/white"), tx + 176, ty + 362, 77, 32, Outfit == 4);
    }
    else
    {
        Button(33, TEXT("Jammers"), tx + 14, ty + 362, 116, 32, Outfit == 2);
        Button(34, TEXT("Briefs"), tx + 137, ty + 362, 116, 32, Outfit == 3);
    }
    Round(tx, ty + 419, 267, 181, 12, Panel);
    Text(TEXT("CONTACT"), tx + 16, ty + 441, 13, Quiet, true);
    const FString Target = !L->HasHand()                     ? TEXT("Drag")
                           : L->bPalmOver || L->Held.Valid() ? L->RegionTitle()
                           : L->bCompare                     ? TEXT("Aim at B")
                                                             : TEXT("Hover");
    Text(Target, tx + 129, ty + 441, 13, Accent, false, .5);
    Button(58, TEXT("3D / F3"), tx + 178, ty + 427, 75, 27, L->bDisplayGlove);
    Button(35, TEXT("Orbit"), tx + 12, ty + 460, 56, 34, L->HandMode == 0);
    Button(36, TEXT("Tap"), tx + 73, ty + 460, 54, 34, L->HandMode == 1);
    Button(37, TEXT("Push"), tx + 132, ty + 460, 57, 34, L->HandMode == 2);
    Button(38, TEXT("Grab"), tx + 194, ty + 460, 60, 34, L->HandMode == 3);
    Text(TEXT("Force"), tx + 13, ty + 519, 14, White, false);
    Text(FString::FromInt(FMath::RoundToInt(100.f * L->Force)), tx + 67, ty + 519, 13, Accent, true, .5f);
    float ForceX = W - 198;
    Round(ForceX, ty + 517, 151, 5, 2.5, Hair);
    Rect(ForceX, ty + 517, 151 * L->Force, 5, Accent);
    Round(ForceX + 151 * L->Force - 6, ty + 513.5f, 12, 12, 6, Accent);
    Hit(50, ForceX - 9, ty + 501, 172, 34);
    const TCHAR* Tip[] = {TEXT("Pick a contact tool above"),   TEXT("Click for an impact"),
                          TEXT("Hold left to apply pressure"), TEXT("Left-drag + wheel for depth"),
                          TEXT("Click or swipe sideways"),     TEXT("Click for a direct impact")};
    const bool Adjusting = L->HandMode == afterform::LocalContact::Grab && L->bHolding;
    if (Adjusting)
    {
        const float Travel = float(L->Pressure.Dot(L->Held.Normal) * 10.);
        Text(FString::Printf(TEXT("%s   %.1f mm"), Travel < 0.f ? TEXT("Press") : TEXT("Pull"), FMath::Abs(Travel)),
             tx + 16, ty + 545, 14, Accent, true);
        Rect(tx + 148, ty + 544, 100, 3, Hair);
        Rect(tx + 197, ty + 539, 2, 13, Quiet);
        Round(tx + 193 + FMath::Clamp(Travel, -60.f, 60.f) * .79f, ty + 540, 10, 10, 5, Accent);
    }
    else if (L->LastReturnMs >= 0)
    {
        // Leave the two results visible even after the rolling graph expires.
        Text(FString::Printf(TEXT("Peak %.1f mm"), L->LastPeak), tx + 15, ty + 545, 13, White, true);
        Text(FString::Printf(TEXT("Below 1 mm   %d ms"), L->LastReturnMs), tx + 253, ty + 545, 13, Accent, true,
             1.f);
    }
    else
        Text(Tip[L->HandMode], tx + 16, ty + 545, 14, White);
    Button(43, TEXT("Slap   /   U"), tx + 14, ty + 563, 116, 29, L->HandMode == 4);
    Button(44, TEXT("Punch   /   I"), tx + 137, ty + 563, 116, 29, L->HandMode == 5);
    Round(tx, ty + 612, 267, 125, 12, Panel);
    Text(TEXT("LOCATION / M"), tx + 16, ty + 635, 13, Quiet, true);
    Button(51, L->bLightRoom ? TEXT("HDR  /  Lite") : L->UseLumen() ? TEXT("Lumen  /  Y") : TEXT("HDR  /  Y"), tx + 137, ty + 620, 116, 26, L->UseLumen());
    Button(39, TEXT("Track"), tx + 14, ty + 650, 116, 32, L->Stage == 0);
    Button(40, TEXT("Daylight"), tx + 137, ty + 650, 116, 32, L->Stage == 1);
    Button(41, TEXT("Pool deck"), tx + 14, ty + 689, 116, 32, L->Stage == 2);
    Button(42, TEXT("Portrait"), tx + 137, ty + 689, 116, 32, L->Stage == 3);
    Round(tx, ty + 748, 267, 54, 12, Panel);
    Button(46, TEXT("Front"), tx + 9, ty + 759, 57, 32);
    Button(47, TEXT("Side"), tx + 71, ty + 759, 53, 32);
    Button(48, TEXT("Back"), tx + 129, ty + 759, 56, 32);
    Button(49, (L->bFocused || L->bHeadshot) ? TEXT("Return") : TEXT("Focus"), tx + 190, ty + 759, 68, 32);
    if (L->bCompare)
    {
        float Mid = W * .5f + 37.f * L->PanelShift;
        const float Gap = FMath::Clamp(62.f * L->Zoom, 42.f, 80.f) / L->CameraSpan * H;
        for (int i = 0; i < 2; ++i)
        {
            float cx = Mid + (i ? Gap : -Gap);
            Round(cx - 91, Y + 12, 182, 34, 8, Panel);
            Text(i ? (L->Tissue->bSimulate ? (L->Tissue->bNeural ? TEXT("B   /   Neural") : TEXT("B   /   Spring"))
                                           : TEXT("B   /   Off"))
                   : TEXT("A   /   Motion only"),
                 cx, Y + 29, 15, i ? Accent : White, true, .5f);
        }
    }
    float bx = X + 356, by = Y + 816;
    Round(bx, by, W - bx - 21, 48, 10, Panel);
    const TCHAR* Help = W < 1440 ? TEXT("WASD / ZQSD   Move   Shift   Run   Space   Jump   Right drag   Orbit   "
                                        "Middle   Pan   Wheel   Zoom   X   Focus   Tab   Switch")
                                 : TEXT("WASD / ZQSD   Move     Shift   Run     Space   Jump     Right drag   "
                                        "Orbit     Middle   Pan     Wheel   Zoom     X   Focus     Tab   Switch");
    if (Adjusting)
        Help = TEXT("Grab    Drag to move    Wheel up to pull    Wheel down to press    Hold Ctrl to hide hand");
    else if (L->LastReturnMs >= 0 && L->HandHistory > 0 && L->LastTake[L->Athlete].Ready())
        Help = TEXT("Time from release to stay below 1 mm     Enter   Repeat     T   Slow motion     P   Pause");
    else if (L->HandMode == afterform::LocalContact::Grab && L->bPalmOver)
        Help = TEXT(
            "Left-drag   Grab      Wheel up   Pull      Wheel down   Press      X   Focus      Right drag   Orbit");
    else if (L->HasHand() && L->bPalmOver)
        Help = TEXT("Left mouse    Apply tool      Hold Ctrl    Hide hand      X    Focus      Right drag    Orbit "
                    "     T    Slow motion");
    if (L->bPaused)
        Help = TEXT("Paused     F5   Step one frame     P   Resume     Right drag   Orbit     F9   Save clean PNG");
    if (L->bClearSight && L->HasHand())
        Help = TEXT("Hand hidden    Release Ctrl to show it again. The ring marks the contact point.");
    if (L->MessageTTL <= 0)
        Text(Help, bx + (W - bx - 21) * .5f, by + 24, W < 1440 ? 13 : 15, White, false, .5);
    if (L->MessageTTL > 0)
    {
        float XMid = bx + (W - bx - 21) * .5f;
        float Width = 0;
        for (TCHAR Chr : L->Note)
            Width += AFWidth[1][FMath::Clamp(int(Chr) - 32, 0, 94)] * (15.f / 42.f);
        const float HalfWidth = FMath::Max(152.f, Width * .5f + 22.f);
        Round(XMid - HalfWidth, by + 3, 2 * HalfWidth, 42, 9, Pill);
        Text(L->Note, XMid, by + 24, 15, Accent, true, .5);
    }
    Cursor();
    if ((L->bDemo || L->bRetestDemo || L->bRelightDemo) && L->Drag >= 0)
        Round(L->Mouse.X - 10, L->Mouse.Y - 10, 20, 20, 10, White);
}
