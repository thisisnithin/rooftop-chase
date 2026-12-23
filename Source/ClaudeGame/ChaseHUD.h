#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ChaseHUD.generated.h"

/** Grey-room display: crosshair, hook marker, charge bar, speed and the controls. */
UCLASS()
class CLAUDEGAME_API AChaseHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void DrawLabel(const FString& Text, float X, float Y, float Scale, const FLinearColor& Colour, bool bCentred);
};
