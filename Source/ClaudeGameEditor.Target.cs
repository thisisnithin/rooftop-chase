using UnrealBuildTool;

public class ClaudeGameEditorTarget : TargetRules
{
	public ClaudeGameEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V8;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
		ExtraModuleNames.Add("ClaudeGame");
	}
}
