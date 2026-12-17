using UnrealBuildTool;
public class Afterform : ModuleRules
{
    public Afterform(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] {"HairStrandsCore", "Renderer"});
        PublicDependencyModuleNames.AddRange(new[] {"Core", "CoreUObject", "Engine", "InputCore", "Slate", "SlateCore", "AfterformDynamics", "RHI", "RenderCore"});
    }
}
