#include "ChaseHookPoint.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float BlockSize = 1.1f;		// metres
	constexpr float LitScale = 1.6f;
	constexpr float CableThickness = 0.12f;	// metres
}

AChaseHookPoint::AChaseHookPoint()
{
	PrimaryActorTick.bCanEverTick = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Block = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Block"));
	Block->SetupAttachment(RootComponent);
	Block->SetStaticMesh(Sphere.Object);
	Block->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Block->SetRelativeScale3D(FVector(BlockSize));
	Cable = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cable"));
	Cable->SetupAttachment(RootComponent);
	Cable->SetStaticMesh(Cylinder.Object);
	Cable->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void AChaseHookPoint::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Cable->SetVisibility(CableLength > 0.f);
	Cable->SetRelativeLocation(FVector(0.f, 0.f, CableLength * 0.5f));
	Cable->SetRelativeScale3D(FVector(CableThickness, CableThickness, CableLength / 100.f));
}

void AChaseHookPoint::SetLit(bool bLit)
{
	Block->SetRelativeScale3D(FVector(bLit ? BlockSize * LitScale : BlockSize));
}
