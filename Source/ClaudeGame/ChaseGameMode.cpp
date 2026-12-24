#include "ChaseGameMode.h"
#include "ChaseDirector.h"
#include "ChaseHero.h"
#include "ChaseHUD.h"

AChaseGameMode::AChaseGameMode()
{
	DefaultPawnClass = AChaseHero::StaticClass();
	HUDClass = AChaseHUD::StaticClass();
}

void AChaseGameMode::StartPlay()
{
	Super::StartPlay();
	GetWorld()->SpawnActor<AChaseDirector>();
}
