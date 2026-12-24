#include "ChaseWeather.h"
#include "Camera/PlayerCameraManager.h"
#include "ClaudeGame.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"

namespace
{
	const FName RoofTag(TEXT("Roof"));			// put on the boxes he runs on by build_city.py
	// Copies of hash, noise and cloud in make_city_materials.py. Keep them the same.
	float Part(float X) { return X - FMath::FloorToFloat(X); }
	float Hash(FVector2f P)
	{
		P = FVector2f(Part(P.X * 0.1031f), Part(P.Y * 0.1030f));
		const float Add = P.X * (P.Y + 33.33f) + P.Y * (P.X + 33.33f);
		P += FVector2f(Add, Add);
		return Part((P.X + P.Y) * P.X);
	}
	float Noise(const FVector2f& P)
	{
		const FVector2f I(FMath::FloorToFloat(P.X), FMath::FloorToFloat(P.Y));
		FVector2f F = P - I;
		F = F * F * (FVector2f(3.f, 3.f) - F * 2.f);
		return FMath::Lerp(FMath::Lerp(Hash(I), Hash(I + FVector2f(1.f, 0.f)), F.X), FMath::Lerp(Hash(I + FVector2f(0.f, 1.f)), Hash(I + FVector2f(1.f, 1.f)), F.X), F.Y);
	}
	float Cloud(const FVector2f& P)
	{
		auto Shift = [](const FVector2f& Q, float By) { return Q + FVector2f(By, By); };
		return Noise(P) * 0.5f + Noise(Shift(P * 2.03f, 17.f)) * 0.27f + Noise(Shift(P * 4.1f, 5.f)) * 0.15f + Noise(Shift(P * 8.3f, 9.f)) * 0.08f;
	}

	constexpr int32 StepSlots = 8;				// Step0 to Step7 in the parameter collection
	constexpr int32 SplashRoofs = 3;
	constexpr int32 StompSlots = 2;
	constexpr float PuddleDepth = 4.f;			// cm of water in a puddle and on roof that is only damp
	constexpr float DampDepth = 0.8f;
	constexpr float StepDepth = 2.2f;			// cm of water in the two simulations (DEPTH in splash_sim.py). Drawn n times as big they need n times as deep water
	constexpr float StompDepth = 1.33f;
	constexpr float StompSwept = 120.f;			// cm around him that the simulated wave took its water from
	constexpr int32 StompSamples = 40;
	constexpr float StompSmall = 1.5f;			// size of the wave for no charge and for a full one, as multiples of the simulated one. front() in make_city_materials.py uses the same
	constexpr float StompLarge = 3.f;
	constexpr int32 SplashSlots = 6;			// steps whose water is still in the air
	constexpr float SplashRate = 60.f;			// simulated frames per second
	constexpr float SplashThin = 0.15f;			// s at the end in which the last drops shrink away
	constexpr float SplashSmall = 0.8f;			// size of the splash for the softest step, as a multiple of the simulated one
	constexpr float SplashFull = 1.8f;			// a running step at full speed
	constexpr float EyeSpeedEase = 18.f;		// 1/s
	constexpr float EyeSpeedMax = 9000.f;		// cm/s; a cut to another place is not wind
	constexpr float RainFall = 1150.f;			// cm/s straight down for the slowest drops
	constexpr double RainWrap = 28000.0;		// cm; both rain boxes (1750 and 5600) fit in it a whole number of times, so drops never jump
	constexpr float GustRise = 3.2f;			// 1/s: gusts hit suddenly and let go slowly
	constexpr float GustDrop = 0.9f;
	constexpr float BoltNear = 70000.f;			// cm from the camera to a strike
	constexpr float BoltFar = 170000.f;
	constexpr float BoltAhead = 0.75f;			// share of strikes that come down in front of the camera
	constexpr float BoltSpread = 42.f;			// degrees to either side for those
	constexpr float StrikePower = 0.9f;			// a stomp this hard is answered by lightning
	constexpr float BoundsScale = 60.f;			// the drops are moved by the material, far outside the small mesh
}

AChaseWeather::AChaseWeather()
{
	PrimaryActorTick.bCanEverTick = true;		// follows the camera
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	auto AddLayer = [this](const TCHAR* Name)
	{
		UStaticMeshComponent* Layer = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Layer->SetupAttachment(RootComponent);
		Layer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Layer->SetCastShadow(false);
		Layer->SetBoundsScale(BoundsScale);
		Layer->bVisibleInRayTracing = false;
		Layer->bAffectDynamicIndirectLighting = false;
		Layer->bAffectDistanceFieldLighting = false;
		return Layer;
	};
	Rain = AddLayer(TEXT("Rain"));
	FarRain = AddLayer(TEXT("FarRain"));
	Bolt = AddLayer(TEXT("Bolt"));
	Bolt->SetUsingAbsoluteLocation(true);
	Bolt->SetUsingAbsoluteRotation(true);
	Bolt->SetUsingAbsoluteScale(true);
	Bolt->SetBoundsScale(1.f);
	Bolt->bVisibleInRayTracing = true;			// so it shows in the puddles and the glass
	Bolt->SetVisibility(false);
	for (int32 Index = 0; Index < SplashRoofs; ++Index)
	{
		Splashes.Add(AddLayer(*FString::Printf(TEXT("Splashes%d"), Index)));
	}
	for (int32 Index = 0; Index < StompSlots + SplashSlots; ++Index)
	{
		UStaticMeshComponent* Water = AddLayer(*FString::Printf(TEXT("Water%d"), Index));
		Water->SetUsingAbsoluteLocation(true);
		Water->SetUsingAbsoluteRotation(true);
		Water->SetUsingAbsoluteScale(true);
		Water->SetBoundsScale(1.5f);
		Water->SetVisibility(false);
		Waters.Add(Water);
		WaterAges.Add(-1.f);
	}
}

void AChaseWeather::BeginPlay()
{
	Super::BeginPlay();
	if (!Shared || !RainMesh || !RainMaterial || !FarRainMaterial || !SplashMesh || !SplashMaterial)
	{
		UE_LOG(LogChase, Error, TEXT("%s is missing a mesh, a material or its shared parameters, so there is no rain."), *GetName());
		SetActorTickEnabled(false);
		return;
	}
	Bolt->SetStaticMesh(BoltMesh);
	Bolt->SetMaterial(0, BoltMaterial);
	UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, TEXT("Blast"), FLinearColor(0.f, 0.f, -100.f, 0.f));
	Rain->SetStaticMesh(RainMesh);
	Rain->SetMaterial(0, RainMaterial);
	FarRain->SetStaticMesh(RainMesh);
	FarRain->SetMaterial(0, FarRainMaterial);
	for (UStaticMeshComponent* Layer : Splashes)
	{
		Layer->SetStaticMesh(SplashMesh);
		SplashLooks.Add(Layer->CreateDynamicMaterialInstance(0, SplashMaterial));
	}
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (It->ActorHasTag(RoofTag))
		{
			Roofs.Add(*It);
		}
	}
	for (int32 Index = 0; Index < StepSlots; ++Index)
	{
		UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, *FString::Printf(TEXT("Step%d"), Index), FLinearColor(0.f, 0.f, -100.f, 0.f));
	}
}

void AChaseWeather::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager || DeltaSeconds <= 0.f)
	{
		return;
	}
	const FVector Now = Player->PlayerCameraManager->GetCameraLocation();
	const FVector Speed = bHasEye ? (Now - Eye) / DeltaSeconds : FVector::ZeroVector;
	if (Speed.SizeSquared() < FMath::Square(EyeSpeedMax))
	{
		EyeSpeed = FMath::Lerp(EyeSpeed, Speed, 1.f - FMath::Exp(-EyeSpeedEase * DeltaSeconds));
	}
	Eye = Now;
	bHasEye = true;
	SetActorLocation(Eye);
	UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, TEXT("Eye"), FLinearColor(Eye.X, Eye.Y, Eye.Z, 0.f));
	UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, TEXT("EyeSpeed"), FLinearColor(EyeSpeed.X, EyeSpeed.Y, EyeSpeed.Z, 0.f));
	UKismetMaterialLibrary::SetScalarParameterValue(this, Shared, TEXT("Now"), GetWorld()->GetTimeSeconds());
	UpdateWind(DeltaSeconds);
	UpdateSplashes();
	UpdateWater(DeltaSeconds);
	UpdateLightning(DeltaSeconds);
}

void AChaseWeather::UpdateSplashes()
{
	// The boxes are one metre across before scaling, so their scale is their size.
	Roofs.Sort([this](const AActor& A, const AActor& B)
	{
		auto Away = [this](const AActor& Roof)
		{
			const FVector Local = Roof.GetActorTransform().InverseTransformPositionNoScale(Eye);
			const FVector Half = Roof.GetActorScale3D() * 50.f;
			return FMath::Square(FMath::Max(0.f, FMath::Abs(Local.X) - Half.X)) + FMath::Square(FMath::Max(0.f, FMath::Abs(Local.Y) - Half.Y));
		};
		return Away(A) < Away(B);
	});
	for (int32 Index = 0; Index < Splashes.Num(); ++Index)
	{
		const bool bUsed = Roofs.IsValidIndex(Index) && Roofs[Index];
		Splashes[Index]->SetVisibility(bUsed);
		if (bUsed)
		{
			const FTransform Place = Roofs[Index]->GetActorTransform();
			const FVector Half = Place.GetScale3D() * 50.f;
			const FVector Along = Place.GetUnitAxis(EAxis::X);
			SplashLooks[Index]->SetVectorParameterValue(TEXT("RoofMiddle"), FLinearColor(Place.GetLocation().X, Place.GetLocation().Y, Place.GetLocation().Z + Half.Z, 0.f));
			SplashLooks[Index]->SetVectorParameterValue(TEXT("RoofSize"), FLinearColor(Half.X, Half.Y, Along.X, Along.Y));
		}
	}
}

void AChaseWeather::UpdateWind(float DeltaSeconds)
{
	GustLeft -= DeltaSeconds;
	if (GustLeft <= 0.f)
	{
		const bool bCalm = GustGoal <= 0.f;
		GustGoal = bCalm ? FMath::FRandRange(0.55f, 1.f) : 0.f;
		const FVector2D& Range = bCalm ? GustHold : GustWait;
		GustLeft = FMath::FRandRange(Range.X, Range.Y);
	}
	// It flutters while it blows.
	const float Now = GetWorld()->GetTimeSeconds();
	const float Goal = GustGoal * (1.f + 0.18f * FMath::Sin(5.3f * Now) + 0.12f * FMath::Sin(8.9f * Now));
	Gust = FMath::Lerp(Gust, Goal, 1.f - FMath::Exp(-(Goal > Gust ? GustRise : GustDrop) * DeltaSeconds));
	const FVector Fall = Wind * (1.f + (GustForce - 1.f) * Gust) - FVector::UpVector * RainFall;
	// The way the rain has fallen so far is added up here, so a change of wind bends its path and never makes it jump.
	RainGone += Fall * DeltaSeconds;
	RainGone = FVector(FMath::Fmod(RainGone.X, RainWrap), FMath::Fmod(RainGone.Y, RainWrap), FMath::Fmod(RainGone.Z, RainWrap));
	UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, TEXT("RainFall"), FLinearColor(Fall.X, Fall.Y, Fall.Z, Gust));
	UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, TEXT("RainGone"), FLinearColor(RainGone.X, RainGone.Y, RainGone.Z, 0.f));
}

void AChaseWeather::UpdateLightning(float DeltaSeconds)
{
	if (!Lightning)
	{
		return;
	}
	FlashAge += DeltaSeconds;
	NextFlash -= DeltaSeconds;
	if (NextFlash <= 0.f)
	{
		FlashAge = 0.f;
		FlashPower = FMath::FRandRange(0.5f, 1.f);
		NextFlash = FMath::FRandRange(FlashWait.X, FlashWait.Y);
		const APlayerController* Player = GetWorld()->GetFirstPlayerController();
		const float Facing = Player && Player->PlayerCameraManager ? Player->PlayerCameraManager->GetCameraRotation().Yaw : 0.f;
		const float Yaw = Facing + (FMath::FRand() < BoltAhead ? FMath::FRandRange(-BoltSpread, BoltSpread) : FMath::FRandRange(0.f, 360.f));
		const FVector Way = FRotator(0.f, Yaw, 0.f).Vector();
		Bolt->SetWorldLocationAndRotation(FVector(Eye.X, Eye.Y, 0.f) + Way * FMath::FRandRange(BoltNear, BoltFar), FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f));
		// The flash comes from where the bolt is.
		Lightning->SetActorRotation(FRotator(FMath::FRandRange(-48.f, -22.f), Yaw + 180.f, 0.f));
	}
	// One hard flash, then a weaker second one, as real lightning flickers.
	const float First = FMath::Exp(-FlashAge * 14.f);
	const float Second = FlashAge > 0.16f ? 0.6f * FMath::Exp(-(FlashAge - 0.16f) * 7.f) : 0.f;
	const float Flash = FlashPower * FMath::Max(First, Second);
	Lightning->GetLightComponent()->SetIntensity(Flash * FlashBrightness);
	Lightning->GetLightComponent()->SetVisibility(Flash > 0.01f);
	Bolt->SetVisibility(Flash > 0.04f);
	UKismetMaterialLibrary::SetScalarParameterValue(this, Shared, TEXT("Flash"), Flash);
}

float AChaseWeather::GetWater(const FVector& Location)
{
	const FVector2f At(Location.X, Location.Y);
	return FMath::SmoothStep(0.44f, 0.52f, Cloud(At / 420.f) + 0.10f * Cloud(At / 60.f));
}

float AChaseWeather::GetDepth(const FVector& Location)
{
	return FMath::Lerp(DampDepth, PuddleDepth, GetWater(Location));
}

void AChaseWeather::Blast(const FVector& Location, float Power)
{
	if (Shared)
	{
		// The wave is only as big as the water that lies around him allows.
		float Size = FMath::Lerp(StompSmall, StompLarge, FMath::Clamp(Power, 0.f, 1.f));
		float Depth = 0.f;
		for (int32 Index = 0; Index < StompSamples; ++Index)
		{
			// Evenly spread over the circle that is swept clean.
			const float Angle = Index * 2.39996f;
			const float Away = StompSwept * Size * FMath::Sqrt((Index + 0.5f) / StompSamples);
			Depth += GetDepth(Location + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f) * Away) / StompSamples;
		}
		Size = FMath::Min(Size, Depth / StompDepth);
		UE_LOG(LogChase, Verbose, TEXT("Stomp: %.1f cm of water around him, wave %.2f times the simulated one."), Depth, Size);
		UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, TEXT("Blast"), FLinearColor(Location.X, Location.Y, GetWorld()->GetTimeSeconds(), Size / StompLarge));
		if (!StompWater.IsEmpty())
		{
			PlayWater(NextStomp, Location, FMath::FRandRange(0.f, 360.f), Size);
			NextStomp = (NextStomp + 1) % StompSlots;
		}
		if (Power >= StrikePower)
		{
			NextFlash = FMath::Min(NextFlash, 0.12f);
		}
	}
}

void AChaseWeather::Splash(const FVector& Location, const FVector& Way, float Power)
{
	Disturb(Location, FMath::Min(Power, 1.f));
	if (StepWater.IsEmpty() || Power <= 0.f)
	{
		return;
	}
	const float Size = FMath::Min(FMath::Lerp(SplashSmall, SplashFull, Power) * FMath::FRandRange(0.88f, 1.f), GetDepth(Location) / StepDepth);
	PlayWater(StompSlots + NextSplash, Location, Way.IsNearlyZero() ? FMath::FRandRange(0.f, 360.f) : Way.Rotation().Yaw + FMath::FRandRange(-8.f, 8.f), Size);
	NextSplash = (NextSplash + 1) % SplashSlots;
}

void AChaseWeather::PlayWater(int32 Slot, const FVector& Location, float Yaw, float Size)
{
	const float Side = FMath::RandBool() ? 1.f : -1.f;		// mirrored half of the time, so two never look the same
	WaterAges[Slot] = 0.f;
	Waters[Slot]->SetWorldTransform(FTransform(FRotator(0.f, Yaw, 0.f), Location, FVector(Size, Size * Side, Size)));
	Waters[Slot]->SetStaticMesh(Slot < StompSlots ? StompWater[0] : StepWater[0]);
	Waters[Slot]->SetVisibility(true);
}

void AChaseWeather::UpdateWater(float DeltaSeconds)
{
	for (int32 Index = 0; Index < Waters.Num(); ++Index)
	{
		if (WaterAges[Index] < 0.f)
		{
			continue;
		}
		UStaticMeshComponent* Water = Waters[Index];
		const TArray<TObjectPtr<UStaticMesh>>& Frames = Index < StompSlots ? StompWater : StepWater;
		// Froude scaling: water twice as big takes 1.4 times as long, so gravity still looks right.
		const float Step = DeltaSeconds / FMath::Sqrt(Water->GetComponentScale().X);
		WaterAges[Index] += Step;
		const float At = WaterAges[Index] * SplashRate;
		const int32 Frame = FMath::FloorToInt32(At);
		if (!Frames.IsValidIndex(Frame))
		{
			WaterAges[Index] = -1.f;
			Water->SetVisibility(false);
			continue;
		}
		Water->SetStaticMesh(Frames[Frame]);
		// The material moves the water on from the simulated frame to this very moment, and knows where it was one game frame ago.
		const float Left = (Frames.Num() - At) / SplashRate;
		Water->SetCustomPrimitiveDataVector3(0, FVector((At - Frame) / SplashRate, Step, 1.f - FMath::Clamp(Left / SplashThin, 0.f, 1.f)));
	}
}

void AChaseWeather::Disturb(const FVector& Location, float Power)
{
	if (Shared)
	{
		UKismetMaterialLibrary::SetVectorParameterValue(this, Shared, *FString::Printf(TEXT("Step%d"), NextStep), FLinearColor(Location.X, Location.Y, GetWorld()->GetTimeSeconds(), Power));
		NextStep = (NextStep + 1) % StepSlots;
	}
}
