using UnrealBuildTool;

public class ClaudeGame : ModuleRules
{
	public ClaudeGame(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;		// every file names its own small constants, and they clash when files are compiled as one
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "GeometryCore", "GeometryFramework", "HairStrandsCore" });
	}
}
