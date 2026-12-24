#include "ChaseTraffic.h"
#include "Async/ParallelFor.h"
#include "Camera/PlayerCameraManager.h"
#include "ClaudeGame.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "GameFramework/PlayerController.h"

namespace
{
	// Slowing down and speeding up. M_CarTail works out the brake lights from the same two numbers, so keep them the same there.
	constexpr float PaceRate = 0.25f;			// radians per second
	constexpr float AxleReach = 135.f;			// cm from the middle of a car to its axles, which stay on the lane
	constexpr int32 LitCars = 36;
	constexpr float LitReach = 16000.f;			// cm from the camera
	constexpr float LitFade = 4000.f;			// cm over which the lights fade in, so they never pop
	constexpr float KeepLit = 0.8f;				// a car that has lights counts as this much nearer, so they do not jump about
	constexpr float BeamReach = 3800.f;			// cm
	constexpr float BeamDip = 4.f;				// degrees below level, as dipped headlights are
}

AChaseTraffic::AChaseTraffic()
{
	PrimaryActorTick.bCanEverTick = true;		// the cars drive
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

int32 AChaseTraffic::AddModel(UStaticMesh* Mesh, FVector HeadLamp, FVector TailLamp)
{
	FChaseCarModel& Model = Models.AddDefaulted_GetRef();
	Model.Mesh = Mesh;
	Model.HeadLamp = HeadLamp;
	Model.TailLamp = TailLamp;
	return Models.Num() - 1;
}

int32 AChaseTraffic::AddLane(const TArray<FVector>& Points, float Speed, float Phase, float Sway)
{
	FChaseLane& Lane = Lanes.AddDefaulted_GetRef();
	Lane.Points = Points;
	Lane.Speed = Speed;
	Lane.Phase = Phase;
	Lane.Sway = Sway;
	return Lanes.Num() - 1;
}

void AChaseTraffic::AddCar(int32 Model, int32 Lane, float Start, float Paint, float Signal)
{
	FChaseCar& Car = Cars.AddDefaulted_GetRef();
	Car.Model = Model;
	Car.Lane = Lane;
	Car.Start = Start;
	Car.Paint = Paint;
	Car.Signal = Signal;
}

void AChaseTraffic::BeginPlay()
{
	Super::BeginPlay();
	for (FChaseLane& Lane : Lanes)
	{
		float Far = 0.f;
		for (int32 Index = 0; Index < Lane.Points.Num(); ++Index)
		{
			Far += Index ? FVector::Dist(Lane.Points[Index - 1], Lane.Points[Index]) : 0.f;
			Lane.Along.Add(Far);
		}
	}
	const int32 Asked = Cars.RemoveAll([this](const FChaseCar& Car)
	{
		return !Models.IsValidIndex(Car.Model) || !Models[Car.Model].Mesh || !Lanes.IsValidIndex(Car.Lane) || Lanes[Car.Lane].Points.Num() < 2;
	});
	if (Asked > 0 || Cars.IsEmpty())
	{
		UE_LOG(LogChase, Error, TEXT("%s: %d cars have no model or no lane, %d are left."), *GetName(), Asked, Cars.Num());
	}
	for (FChaseCarModel& Model : Models)
	{
		UInstancedStaticMeshComponent* Copy = NewObject<UInstancedStaticMeshComponent>(this);
		Copy->SetMobility(EComponentMobility::Movable);
		Copy->SetStaticMesh(Model.Mesh);
		Copy->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Copy->SetNumCustomDataFloats(3);
		Copy->SetupAttachment(RootComponent);
		Copy->RegisterComponent();
		Copies.Add(Copy);
	}
	for (FChaseCar& Car : Cars)
	{
		Car.Copy = Copies[Car.Model]->AddInstance(FTransform::Identity, true);
		Models[Car.Model].Places.Add(FTransform::Identity);
		Copies[Car.Model]->SetCustomDataValue(Car.Copy, 0, Car.Paint);
		Copies[Car.Model]->SetCustomDataValue(Car.Copy, 1, Lanes[Car.Lane].Phase);
		Copies[Car.Model]->SetCustomDataValue(Car.Copy, 2, Car.Signal);
	}
	for (int32 Index = 0; Index < LitCars; ++Index)
	{
		for (int32 Side = 0; Side < 2; ++Side)
		{
			USpotLightComponent* Head = NewObject<USpotLightComponent>(this);
			Head->SetMobility(EComponentMobility::Movable);
			Head->SetupAttachment(RootComponent);
			Head->SetIntensityUnits(ELightUnits::Candelas);
			Head->SetLightColor(FLinearColor(1.f, 0.93f, 0.82f));
			Head->SetAttenuationRadius(BeamReach);
			Head->SetInnerConeAngle(9.f);
			Head->SetOuterConeAngle(34.f);
			Head->SetSourceRadius(6.f);
			Head->SetVolumetricScatteringIntensity(0.6f);
			Head->SetVisibility(false);
			Head->RegisterComponent();
			HeadLights.Add(Head);
		}
		UPointLightComponent* Tail = NewObject<UPointLightComponent>(this);
		Tail->SetMobility(EComponentMobility::Movable);
		Tail->SetupAttachment(RootComponent);
		Tail->SetIntensityUnits(ELightUnits::Candelas);
		Tail->SetLightColor(FLinearColor(1.f, 0.03f, 0.01f));
		Tail->SetAttenuationRadius(900.f);
		Tail->SetSourceRadius(10.f);
		Tail->SetVisibility(false);
		Tail->RegisterComponent();
		TailLights.Add(Tail);
		Lit.Add(INDEX_NONE);
	}
}

void AChaseTraffic::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	PlaceCars();
	PlaceLights();
}

FVector AChaseTraffic::PointOn(const FChaseLane& Lane, float Distance, int32& Point)
{
	const int32 Last = Lane.Points.Num() - 2;
	Point = FMath::Clamp(Point, 0, Last);
	if (Distance < Lane.Along[Point])
	{
		Point = 0;
	}
	while (Point < Last && Distance > Lane.Along[Point + 1])
	{
		++Point;
	}
	const float Long = FMath::Max(1.f, Lane.Along[Point + 1] - Lane.Along[Point]);
	return FMath::Lerp(Lane.Points[Point], Lane.Points[Point + 1], FMath::Clamp((Distance - Lane.Along[Point]) / Long, 0.f, 1.f));
}

void AChaseTraffic::PlaceCars()
{
	const float Now = GetWorld()->GetTimeSeconds();
	ParallelFor(Cars.Num(), [this, Now](int32 Index)
	{
		FChaseCar& Car = Cars[Index];
		const FChaseLane& Lane = Lanes[Car.Lane];
		const float Gone = Lane.Speed * (Now - Lane.Sway / PaceRate * (FMath::Cos(PaceRate * Now + Lane.Phase) - FMath::Cos(Lane.Phase)));
		const float Usable = FMath::Max(1.f, Lane.Along.Last() - 2.f * AxleReach);
		const float Middle = AxleReach + FMath::Fmod(Car.Start + Gone, Usable);
		const FVector Back = PointOn(Lane, Middle - AxleReach, Car.Point);
		int32 Ahead = Car.Point;
		const FVector Front = PointOn(Lane, Middle + AxleReach, Ahead);
		Car.Place = FTransform((Front - Back).Rotation(), (Front + Back) * 0.5f);
		Models[Car.Model].Places[Car.Copy] = Car.Place;
	});
	for (int32 Index = 0; Index < Models.Num(); ++Index)
	{
		if (Models[Index].Places.Num() > 0)
		{
			Copies[Index]->BatchUpdateInstancesTransforms(0, Models[Index].Places, true, true, false);
		}
	}
}

void AChaseTraffic::PlaceLights()
{
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager)
	{
		return;
	}
	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
	TArray<TPair<float, int32>, TInlineAllocator<256>> Near;
	for (int32 Index = 0; Index < Cars.Num(); ++Index)
	{
		if (Models[Cars[Index].Model].HeadLamp.IsZero())
		{
			continue;
		}
		const float Away = FVector::Dist(Eye, Cars[Index].Place.GetLocation());
		if (Away < LitReach)
		{
			Near.Emplace(Lit.Contains(Index) ? Away * KeepLit : Away, Index);
		}
	}
	Near.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	if (Near.Num() > LitCars)
	{
		Near.SetNum(LitCars);
	}
	// Lights stay on the car they are on for as long as it is among the nearest.
	TArray<int32, TInlineAllocator<LitCars>> Waiting;
	for (const TPair<float, int32>& One : Near)
	{
		if (!Lit.Contains(One.Value))
		{
			Waiting.Add(One.Value);
		}
	}
	for (int32 Slot = 0; Slot < LitCars; ++Slot)
	{
		if (!Near.ContainsByPredicate([this, Slot](const TPair<float, int32>& One) { return One.Value == Lit[Slot]; }))
		{
			Lit[Slot] = Waiting.IsEmpty() ? INDEX_NONE : Waiting.Pop();
		}
		const bool bOn = Lit[Slot] != INDEX_NONE;
		HeadLights[Slot * 2]->SetVisibility(bOn);
		HeadLights[Slot * 2 + 1]->SetVisibility(bOn);
		TailLights[Slot]->SetVisibility(bOn);
		if (!bOn)
		{
			continue;
		}
		const FChaseCar& Car = Cars[Lit[Slot]];
		const FChaseCarModel& Model = Models[Car.Model];
		const float Share = FMath::Clamp((LitReach - FVector::Dist(Eye, Car.Place.GetLocation())) / LitFade, 0.f, 1.f);
		const FQuat Aim = Car.Place.GetRotation() * FRotator(-BeamDip, 0.f, 0.f).Quaternion();
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FVector Lamp = Model.HeadLamp * FVector(1.f, Side ? -1.f : 1.f, 1.f);
			HeadLights[Slot * 2 + Side]->SetWorldLocationAndRotation(Car.Place.TransformPosition(Lamp), Aim);
			HeadLights[Slot * 2 + Side]->SetIntensity(HeadBrightness * Share);
		}
		TailLights[Slot]->SetWorldLocation(Car.Place.TransformPosition(Model.TailLamp * FVector(1.f, 0.f, 1.f)));
		TailLights[Slot]->SetIntensity(TailBrightness * Share);
	}
}
