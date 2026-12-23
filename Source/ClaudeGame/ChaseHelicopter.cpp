#include "ChaseHelicopter.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float NoseDownPerSpeed = 14.f / 3000.f;	// degrees of nose-down per cm/s
	constexpr float BankPerTurn = 0.6f;					// degrees of bank per degree per second of turning
	constexpr float BankPerDrift = 0.9f / 100.f;		// degrees of bank per cm/s of sliding sideways
	constexpr float MaxBank = 25.f;
	constexpr float WeightKick = 55.f;					// degrees per second of roll when he catches the bar
	constexpr float WeightRoll = 5.f;					// degrees it keeps leaning with him on one side
	constexpr float SwayStiffness = 14.f;
	constexpr float SwayDamping = 2.6f;
	constexpr float TurnEase = 2.5f;					// 1/s
	constexpr float MainRotorSpin = 1300.f;				// degrees per second
	constexpr float TailRotorSpin = 1900.f;
}

AChaseHelicopter::AChaseHelicopter()
{
	PrimaryActorTick.bCanEverTick = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Hull = CreateDefaultSubobject<USceneComponent>(TEXT("Hull"));
	Hull->SetupAttachment(RootComponent);
	MainRotor = CreateDefaultSubobject<USceneComponent>(TEXT("MainRotor"));
	MainRotor->SetupAttachment(Hull);
	MainRotor->SetRelativeLocation(FVector(0.f, 0.f, 210.f));
	TailRotor = CreateDefaultSubobject<USceneComponent>(TEXT("TailRotor"));
	TailRotor->SetupAttachment(Hull);
	TailRotor->SetRelativeLocation(FVector(-880.f, 35.f, 130.f));
	GrabBarRight = CreateDefaultSubobject<USceneComponent>(TEXT("GrabBarRight"));
	GrabBarRight->SetupAttachment(Hull);
	GrabBarRight->SetRelativeLocation(FVector(0.f, 130.f, -210.f));
	GrabBarLeft = CreateDefaultSubobject<USceneComponent>(TEXT("GrabBarLeft"));
	GrabBarLeft->SetupAttachment(Hull);
	GrabBarLeft->SetRelativeLocation(FVector(0.f, -130.f, -210.f));

	const FRotator Flat(90.f, 0.f, 0.f);		// lays a cylinder along the body
	BodyParts.Add(AddPart(TEXT("Cabin"), Sphere.Object, Hull, FVector::ZeroVector, FRotator::ZeroRotator, FVector(6.2f, 2.4f, 2.7f)));
	BodyParts.Add(AddPart(TEXT("Boom"), Cylinder.Object, Hull, FVector(-560.f, 0.f, 40.f), Flat, FVector(0.55f, 0.55f, 6.4f)));
	BodyParts.Add(AddPart(TEXT("Fin"), Cube.Object, Hull, FVector(-880.f, 0.f, 110.f), FRotator::ZeroRotator, FVector(0.9f, 0.12f, 1.9f)));
	DarkParts.Add(AddPart(TEXT("Mast"), Cylinder.Object, Hull, FVector(0.f, 0.f, 165.f), FRotator::ZeroRotator, FVector(0.3f, 0.3f, 0.9f)));
	DarkParts.Add(AddPart(TEXT("Window"), Sphere.Object, Hull, FVector(150.f, 0.f, 25.f), FRotator::ZeroRotator, FVector(3.5f, 2.2f, 2.f)));
	DarkParts.Add(AddPart(TEXT("SkidRight"), Cylinder.Object, Hull, FVector(0.f, 130.f, -210.f), Flat, FVector(0.14f, 0.14f, 5.2f)));
	DarkParts.Add(AddPart(TEXT("SkidLeft"), Cylinder.Object, Hull, FVector(0.f, -130.f, -210.f), Flat, FVector(0.14f, 0.14f, 5.2f)));
	for (int32 Index = 0; Index < 4; ++Index)
	{
		const float X = Index < 2 ? 130.f : -130.f;
		const float Side = Index % 2 ? 1.f : -1.f;
		DarkParts.Add(AddPart(*FString::Printf(TEXT("Leg%d"), Index), Cylinder.Object, Hull, FVector(X, 105.f * Side, -150.f), FRotator(0.f, 0.f, -20.f * Side), FVector(0.1f, 0.1f, 1.5f)));
	}
	DarkParts.Add(AddPart(TEXT("BladeA"), Cube.Object, MainRotor, FVector::ZeroVector, FRotator::ZeroRotator, FVector(11.f, 0.35f, 0.06f)));
	DarkParts.Add(AddPart(TEXT("BladeB"), Cube.Object, MainRotor, FVector::ZeroVector, FRotator(0.f, 90.f, 0.f), FVector(11.f, 0.35f, 0.06f)));
	DarkParts.Add(AddPart(TEXT("TailBlade"), Cube.Object, TailRotor, FVector::ZeroVector, FRotator::ZeroRotator, FVector(2.f, 0.05f, 0.2f)));
}

UStaticMeshComponent* AChaseHelicopter::AddPart(const TCHAR* Name, UStaticMesh* Mesh, USceneComponent* Parent, const FVector& Place, const FRotator& Turn, const FVector& Metres)
{
	UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
	Part->SetupAttachment(Parent);
	Part->SetStaticMesh(Mesh);			// the basic shapes are one metre across
	Part->SetRelativeLocationAndRotation(Place, Turn);
	Part->SetRelativeScale3D(Metres);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	return Part;
}

void AChaseHelicopter::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	for (UStaticMeshComponent* Part : BodyParts)
	{
		Part->SetMaterial(0, BodyMaterial);
	}
	for (UStaticMeshComponent* Part : DarkParts)
	{
		Part->SetMaterial(0, DarkMaterial);
	}
}

USceneComponent* AChaseHelicopter::GetGrabBar(const FVector& From) const
{
	return FVector::DotProduct(From - GetActorLocation(), GetActorRightVector()) >= 0.f ? GrabBarRight : GrabBarLeft;
}

void AChaseHelicopter::TakeWeight(const USceneComponent* Bar)
{
	WeightSide = Bar == GrabBarLeft ? -1.f : 1.f;
	SwaySpeed += WeightKick * WeightSide;
}

void AChaseHelicopter::Fly(const FVector& Location, const FVector& Velocity, const FVector& Heading, float DeltaSeconds, bool bSnap)
{
	const float Alpha = bSnap ? 1.f : 1.f - FMath::Exp(-TurnEase * DeltaSeconds);
	const float Yaw = GetActorRotation().Yaw;
	const float Turn = FMath::FindDeltaAngleDegrees(Yaw, Heading.Rotation().Yaw) * Alpha;
	SetActorLocationAndRotation(Location, FRotator(0.f, Yaw + Turn, 0.f));

	const float TurnRate = bSnap || DeltaSeconds <= 0.f ? 0.f : Turn / DeltaSeconds;
	const float Ahead = FVector::DotProduct(Velocity, GetActorForwardVector());
	const float Drift = FVector::DotProduct(Velocity, GetActorRightVector());
	const FRotator Wanted(-Ahead * NoseDownPerSpeed, 0.f, FMath::Clamp(TurnRate * BankPerTurn + Drift * BankPerDrift, -MaxBank, MaxBank));
	Lean = FMath::Lerp(Lean, Wanted, Alpha);
	if (bSnap)
	{
		Sway = SwaySpeed = WeightSide = 0.f;
	}
	SwaySpeed += ((WeightSide * WeightRoll - Sway) * SwayStiffness - SwaySpeed * SwayDamping) * DeltaSeconds;
	Sway += SwaySpeed * DeltaSeconds;
	Hull->SetRelativeRotation(Lean + FRotator(0.f, 0.f, Sway));
	MainRotor->AddLocalRotation(FRotator(0.f, MainRotorSpin * DeltaSeconds, 0.f));
	TailRotor->AddLocalRotation(FRotator(TailRotorSpin * DeltaSeconds, 0.f, 0.f));
}