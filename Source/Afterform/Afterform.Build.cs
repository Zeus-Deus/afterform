using UnrealBuildTool;
public class Afterform : ModuleRules
{
    public Afterform(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {"HairStrandsCore", "Renderer", "ProceduralMeshComponent",
            "AfterformCore", "AfterformHair", "AfterformCloth", "AfterformInteraction", "AfterformEnvironment"});
        bool Relay = Target.Configuration != UnrealTargetConfiguration.Shipping &&
                     Target.Configuration != UnrealTargetConfiguration.Test &&
                     System.IO.File.Exists(System.IO.Path.Combine(ModuleDirectory, "..", "..", "Plugins", "PlayRelay", "PlayRelay.uplugin"));
        PrivateDefinitions.Add("AF_WITH_RELAY=" + (Relay ? "1" : "0"));
        if (Relay)
            PrivateDependencyModuleNames.Add("PlayRelay");
        PublicDependencyModuleNames.AddRange(new[] {"Core", "CoreUObject", "Engine", "InputCore", "Slate", "SlateCore", "AfterformDynamics", "RHI", "RenderCore"});
    }
}
