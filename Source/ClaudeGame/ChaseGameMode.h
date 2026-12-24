#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "ChaseGameMode.generated.h"

UCLASS()
class CLAUDEGAME_API AChaseGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AChaseGameMode();
	virtual void StartPlay() override;

	/** The next picture quality: sharp, balanced or fast. Remembered for the next time. */
	void NextQuality();
	/** What the picture quality is called, for a moment after it was changed. */
	FString GetQualityText() const;

private:
	void ApplyQuality();

	int32 Quality = 1;
	double ShownUntil = 0.0;
};
