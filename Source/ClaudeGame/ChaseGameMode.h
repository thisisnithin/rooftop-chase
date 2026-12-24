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
};
