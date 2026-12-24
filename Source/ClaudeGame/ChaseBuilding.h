#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseBuilding.generated.h"

class UStaticMesh;

/** Building fronts and rooms put together from repeated pieces. Each kind of piece is drawn in one go, however many there are. Filled by build_city.py. */
UCLASS()
class AChaseBuilding : public AActor
{
	GENERATED_BODY()

public:
	AChaseBuilding();

	/**
	 * Places copies of Piece. Look holds four numbers per copy, which the materials read:
	 * the building's own number, how bright its lamps are (0 is off), how warm they are, and a number of its own.
	 */
	UFUNCTION(BlueprintCallable, Category = "Building")
	void AddPieces(UStaticMesh* Piece, const TArray<FTransform>& Places, const TArray<float>& Look, bool bCastShadow, bool bInRayTracing);
};
