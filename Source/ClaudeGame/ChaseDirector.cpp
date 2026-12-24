#include "ChaseDirector.h"
#include "Camera/CameraComponent.h"
#include "ChaseHelicopter.h"
#include "ChaseHero.h"
#include "ChaseRoute.h"
#include "ChaseWeather.h"
#include "Components/SkeletalMeshComponent.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	TAutoConsoleVariable<int32> OpeningTest(TEXT("chase.Opening"), 1, TEXT("0 skips the opening film, for tests."));
	// The opening: over the wet roof towards him, close by his mask, then past his shoulder at what he is after. Seconds at which each ends.
	constexpr float OpenEnds[] = { 5.2f, 9.6f, 13.8f };
	constexpr float HeadUp = 58.f;				// degrees
	constexpr float StrikeAt[] = { 2.6f, 7.3f, 8.5f, 11.4f };
	constexpr float StrikeYaw[] = { -14.f, 104.f, 82.f, 10.f };		// degrees from the way he faces
	constexpr float OpenHandOver = 1.6f;		// s of drifting back behind him
	constexpr float SkipBlend = 0.35f;
	// The ending: his own camera, round him as he hangs, then the helicopter leaving over the city.
	constexpr float EndEnds[] = { 1.6f, 8.6f };
	constexpr float EndBlend = 1.1f;
	constexpr float FadeFrom = 17.f;
	constexpr float FadeTime = 4.f;
	constexpr float FadeMost = 0.72f;			// the result stays readable over it
	constexpr float BarSpeed = 1.8f;			// 1/s

	float Soft(float From, float To, float Now) { return FMath::SmoothStep(0.f, 1.f, FMath::Clamp((Now - From) / FMath::Max(To - From, 0.01f), 0.f, 1.f)); }
}

AChaseDirector::AChaseDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	RootComponent = Camera;
	Camera->SetConstraintAspectRatio(false);
}

void AChaseDirector::BeginPlay()
{
	Super::BeginPlay();
	const TActorIterator<AChaseWeather> Storm(GetWorld());
	Weather = Storm ? *Storm : nullptr;
	const TActorIterator<AChaseRoute> Found(GetWorld());
	Route = Found ? *Found : nullptr;
	if (!Route.IsValid())
	{
		SetActorTickEnabled(false);		// the grey room has no story
	}
}

void AChaseDirector::Cut(bool bToMe, float Blend)
{
	APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Hero.IsValid())
	{
		Player->SetViewTargetWithBlend(bToMe ? static_cast<AActor*>(this) : Hero.Get(), Blend, VTBlend_EaseInOut, 2.f);
	}
}

void AChaseDirector::Look(const FVector& Place, const FVector& Aim, float View, float Unrest)
{
	const float Now = GetWorld()->GetTimeSeconds();
	FRotator Turn = (Aim - Place).Rotation();
	Turn.Pitch += FMath::PerlinNoise1D(Now * 0.7f) * Unrest;
	Turn.Yaw += FMath::PerlinNoise1D(Now * 0.6f + 40.f) * Unrest;
	Turn.Roll = FMath::PerlinNoise1D(Now * 0.4f + 80.f) * Unrest * 0.5f;
	SetActorLocationAndRotation(Place, Turn);
	Camera->SetFieldOfView(View);
}

void AChaseDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Hero.IsValid())
	{
		Hero = Cast<AChaseHero>(UGameplayStatics::GetPlayerPawn(this, 0));
		if (!Hero.IsValid())
		{
			return;
		}
	}
	if (!Route.IsValid() || !Route->GetHelicopter())
	{
		return;
	}
	const EChaseState State = Route->GetState();
	if (State == EChaseState::Waiting && !bOpened && OpeningTest.GetValueOnGameThread() != 0)
	{
		bOpened = bOpening = true;
		Age = 0.f;
		Shot = INDEX_NONE;
		Bars = Dark = 1.f;
	}
	if (bOpening && !Hero->IsWaitingToStomp())
	{
		bOpening = false;
		Cut(false, SkipBlend);
	}
	if (State == EChaseState::Caught && !bEnding)
	{
		bEnding = true;
		bOpening = false;
		Age = 0.f;
		Shot = INDEX_NONE;
	}
	else if (State != EChaseState::Caught && bEnding)
	{
		bEnding = false;
		Cut(false, 0.f);
	}
	Age += DeltaSeconds;
	if (bOpening)
	{
		FilmOpening(DeltaSeconds);
	}
	else if (bEnding)
	{
		FilmEnding(DeltaSeconds);
	}
	Bars = FMath::FInterpConstantTo(Bars, bOpening || (bEnding && Age > EndEnds[0]) ? 1.f : 0.f, DeltaSeconds, BarSpeed);
	Dark = bOpening ? 1.f - Soft(0.2f, 2.f, Age) : bEnding ? FadeMost * Soft(FadeFrom, FadeFrom + FadeTime, Age) : FMath::FInterpConstantTo(Dark, 0.f, DeltaSeconds, 4.f);
}

void AChaseDirector::FilmOpening(float DeltaSeconds)
{
	const FVector Feet = Hero->GetActorLocation() - FVector(0.f, 0.f, Hero->GetSimpleCollisionHalfHeight());
	const FVector Ahead = Hero->GetActorForwardVector();
	const FVector Right = Hero->GetActorRightVector();
	auto At = [&](float Forward, float Side, float Up) { return Feet + Ahead * Forward + Right * Side + FVector(0.f, 0.f, Up); };
	const FVector Head = Hero->GetMesh()->GetSocketLocation(TEXT("head"));
	const int32 Was = Shot;
	Shot = Age < OpenEnds[0] ? 0 : Age < OpenEnds[1] ? 1 : Age < OpenEnds[2] ? 2 : 3;
	if (Shot != Was)
	{
		if (Shot < 3)
		{
			Cut(true, 0.f);
		}
		else
		{
			bOpening = false;
			Cut(false, OpenHandOver);
			return;
		}
	}
	// Lightning does the lighting: once behind the towers, once full in his face.
	const float Facing = Ahead.Rotation().Yaw;
	if (Weather.IsValid() && Strikes < UE_ARRAY_COUNT(StrikeAt) && Age >= StrikeAt[Strikes])
	{
		Weather->Strike(Facing + StrikeYaw[Strikes]);
		++Strikes;
	}
	if (Shot == 0)
	{
		const float T = Soft(0.f, OpenEnds[0] + 1.f, Age);
		Look(At(FMath::Lerp(-620.f, -330.f, T), FMath::Lerp(210.f, 95.f, T), FMath::Lerp(20.f, 74.f, T)), Head + Ahead * 200.f + FVector(0.f, 0.f, FMath::Lerp(130.f, 40.f, T)), 50.f, 0.5f);
	}
	else if (Shot == 1)
	{
		const float T = (Age - OpenEnds[0]) / (OpenEnds[1] - OpenEnds[0]);
		// He raises his head, and the lightning shows who he is.
		Hero->LiftHead(HeadUp * Soft(OpenEnds[0] + 0.5f, OpenEnds[0] + 2.6f, Age));
		Look(At(FMath::Lerp(215.f, 165.f, T), FMath::Lerp(74.f, 50.f, T), FMath::Lerp(34.f, 58.f, T)), Head + Ahead * 6.f + FVector(0.f, 0.f, FMath::Lerp(-6.f, 2.f, T)), 36.f, 0.35f);
	}
	else
	{
		const float T = Soft(OpenEnds[1], OpenEnds[2] + 1.f, Age);
		const FVector Place = Head - Ahead * FMath::Lerp(150.f, 260.f, T) + Right * FMath::Lerp(62.f, 46.f, T) + FVector(0.f, 0.f, FMath::Lerp(18.f, 60.f, T));
		Look(Place, Route->GetHelicopter()->GetActorLocation(), FMath::Lerp(34.f, 58.f, T), 0.6f);
	}
}

void AChaseDirector::FilmEnding(float DeltaSeconds)
{
	const AChaseHelicopter* Helicopter = Route->GetHelicopter();
	const FVector Body = Helicopter->GetActorLocation();
	const FVector Ahead = Helicopter->GetActorForwardVector().GetSafeNormal2D();
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Ahead);
	const FVector Chest = Hero->GetMesh()->GetSocketLocation(TEXT("spine_03"));
	const float Side = (Chest - Body).Dot(Right) < 0.f ? -1.f : 1.f;
	const int32 Was = Shot;
	Shot = Age < EndEnds[0] ? 0 : Age < EndEnds[1] ? 1 : 2;
	if (Shot == 1)
	{
		if (Shot != Was)
		{
			Cut(true, EndBlend);
		}
		const float T = (Age - EndEnds[0]) / (EndEnds[1] - EndEnds[0]);
		const float Turn = FMath::Lerp(150.f, 25.f, FMath::SmoothStep(0.f, 1.f, T));		// degrees round him, from behind to in front
		const FVector Way = (Ahead * FMath::Cos(FMath::DegreesToRadians(Turn)) + Right * Side * FMath::Sin(FMath::DegreesToRadians(Turn))).GetSafeNormal();
		Look(Chest + Way * FMath::Lerp(640.f, 760.f, T) + FVector(0.f, 0.f, FMath::Lerp(260.f, 90.f, T)), FMath::Lerp(Chest, Body, 0.22f), 62.f, 0.9f);
	}
	else if (Shot == 2)
	{
		if (Shot != Was)
		{
			Stand = Body - Ahead * 1300.f + Right * Side * 800.f - FVector(0.f, 0.f, 120.f);
			Cut(true, 0.f);
		}
		Look(Stand, FMath::Lerp(Body, Chest, 0.4f), FMath::Lerp(50.f, 34.f, Soft(EndEnds[1], FadeFrom, Age)), 0.5f);
	}
}
