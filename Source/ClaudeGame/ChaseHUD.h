#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "ChaseHUD.generated.h"

class AChaseDirector;
class AChaseRoute;

/** Grey-room display: crosshair, hook marker, charge bar, the chase and the controls. */
UCLASS()
class CLAUDEGAME_API AChaseHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	void DrawChase(const AChaseRoute& Route, float Size);
	void DrawHelicopterMark(const AChaseRoute& Route, float Size);

	/** The film parts: black bars, fades and the result at the end. */
	void DrawScene(const AChaseDirector& Scene, float Size);

	TWeakObjectPtr<const AChaseRoute> ChaseRoute;
	TWeakObjectPtr<const AChaseDirector> Director;

	void DrawLabel(const FString& Text, float X, float Y, float Scale, const FLinearColor& Colour, bool bCentred);
};
