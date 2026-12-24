#include "ChaseHookPoint.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float DimLamp = 25.f;			// cd
	constexpr float LitLamp = 260.f;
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
	Block->SetRelativeScale3D(FVector(BulbSize));
	Cable = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Cable"));
	Cable->SetupAttachment(RootComponent);
	Cable->SetStaticMesh(Cylinder.Object);
	Cable->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Lamp = CreateDefaultSubobject<UPointLightComponent>(TEXT("Lamp"));
	Lamp->SetupAttachment(Block);
	Lamp->SetIntensityUnits(ELightUnits::Candelas);
	Lamp->SetIntensity(DimLamp);
	Lamp->SetLightColor(FLinearColor(1.f, 0.55f, 0.12f));
	Lamp->SetAttenuationRadius(2500.f);
	Lamp->SetVisibility(false);
}

void AChaseHookPoint::MakeLamp(float Size, float Up, UMaterialInterface* Glow)
{
	BulbSize = Size;
	Block->SetRelativeScale3D(FVector(Size));
	Block->SetRelativeLocation(FVector(0.f, 0.f, Up));
	Block->SetMaterial(0, Glow);
	Block->SetCastShadow(false);
	CableLength = 0.f;
	Cable->SetVisibility(false);
	Lamp->SetVisibility(true);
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
	Block->SetRelativeScale3D(FVector(bLit ? BulbSize * LitScale : BulbSize));
	Lamp->SetIntensity(bLit ? LitLamp : DimLamp);
}
