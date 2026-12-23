#include "ChaseGameMode.h"
#include "ChaseHero.h"
#include "ChaseHUD.h"

AChaseGameMode::AChaseGameMode()
{
	DefaultPawnClass = AChaseHero::StaticClass();
	HUDClass = AChaseHUD::StaticClass();
}
