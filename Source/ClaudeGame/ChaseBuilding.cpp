#include "ChaseBuilding.h"
#include "ClaudeGame.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"

namespace
{
	constexpr int32 PieceLookSize = 4;
}

AChaseBuilding::AChaseBuilding()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Static);
}

void AChaseBuilding::AddPieces(UStaticMesh* Piece, const TArray<FTransform>& Places, const TArray<float>& Look, bool bCastShadow, bool bInRayTracing)
{
	if (!Piece || Places.IsEmpty() || Look.Num() != Places.Num() * PieceLookSize)
	{
		UE_LOG(LogChase, Error, TEXT("%s: piece %s got %d places and %d look numbers, so it is left out."), *GetName(), *GetNameSafe(Piece), Places.Num(), Look.Num());
		return;
	}
	UInstancedStaticMeshComponent* Copies = NewObject<UInstancedStaticMeshComponent>(this, NAME_None, RF_Transactional);
	Copies->SetMobility(EComponentMobility::Static);
	Copies->SetStaticMesh(Piece);
	Copies->SetupAttachment(RootComponent);
	Copies->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Copies->SetCastShadow(bCastShadow);
	Copies->bVisibleInRayTracing = bInRayTracing;
	Copies->bAffectDistanceFieldLighting = false;
	Copies->SetNumCustomDataFloats(PieceLookSize);
	AddInstanceComponent(Copies);
	Copies->RegisterComponent();
	Copies->AddInstances(Places, false, true);
	for (int32 Index = 0; Index < Places.Num(); ++Index)
	{
		Copies->SetCustomData(Index, MakeArrayView(&Look[Index * PieceLookSize], PieceLookSize), false);
	}
	Copies->MarkRenderStateDirty();
}
