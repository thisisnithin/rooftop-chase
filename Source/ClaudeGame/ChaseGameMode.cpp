#include "ChaseGameMode.h"
#include "ChaseDirector.h"
#include "ChaseHero.h"
#include "ChaseHUD.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "Misc/ConfigCacheIni.h"

namespace
{
	/** How sharp the picture is worked out before it is enlarged, in percent of the screen each way, and Unreal's own quality level, 3 being the highest. */
	struct FQuality { const TCHAR* Name; float Percent; int32 Level; };
	constexpr FQuality Qualities[] = { { TEXT("SHARP"), 75.f, 3 }, { TEXT("BALANCED"), 60.f, 3 }, { TEXT("FAST"), 50.f, 1 } };
	constexpr double ShowFor = 2.5;		// s
	const TCHAR* const Section = TEXT("Chase.Picture");
}

AChaseGameMode::AChaseGameMode()
{
	DefaultPawnClass = AChaseHero::StaticClass();
	HUDClass = AChaseHUD::StaticClass();
}

void AChaseGameMode::StartPlay()
{
	Super::StartPlay();
	GetWorld()->SpawnActor<AChaseDirector>();
#if !WITH_EDITOR
	GConfig->GetInt(Section, TEXT("Quality"), Quality, GGameUserSettingsIni);
	UGameUserSettings* Settings = UGameUserSettings::GetGameUserSettings();
	bool bSetBefore = false;
	GConfig->GetBool(Section, TEXT("SetBefore"), bSetBefore, GGameUserSettingsIni);
	if (!bSetBefore)
	{
		// The first start: fill the screen it is on.
		Settings->SetFullscreenMode(EWindowMode::WindowedFullscreen);
		Settings->SetScreenResolution(Settings->GetDesktopResolution());
		Settings->SetVSyncEnabled(false);
		Settings->ApplyResolutionSettings(false);
		GConfig->SetBool(Section, TEXT("SetBefore"), true, GGameUserSettingsIni);
	}
	ApplyQuality();
#endif
}

void AChaseGameMode::NextQuality()
{
	Quality = (Quality + 1) % UE_ARRAY_COUNT(Qualities);
	ShownUntil = FPlatformTime::Seconds() + ShowFor;
	GConfig->SetInt(Section, TEXT("Quality"), Quality, GGameUserSettingsIni);
	ApplyQuality();
}

void AChaseGameMode::ApplyQuality()
{
	Quality = FMath::Clamp(Quality, 0, int32(UE_ARRAY_COUNT(Qualities)) - 1);
	UGameUserSettings* Settings = UGameUserSettings::GetGameUserSettings();
	Settings->SetOverallScalabilityLevel(Qualities[Quality].Level);
	Settings->SetResolutionScaleValueEx(Qualities[Quality].Percent);
	Settings->ApplyNonResolutionSettings();
	Settings->SaveSettings();
	GConfig->Flush(false, GGameUserSettingsIni);
}

FString AChaseGameMode::GetQualityText() const
{
	return FPlatformTime::Seconds() < ShownUntil ? FString::Printf(TEXT("PICTURE   %s"), Qualities[Quality].Name) : FString();
}
