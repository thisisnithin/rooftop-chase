#include "ChaseRoute.h"
#include "ChaseHelicopter.h"
#include "ChaseHero.h"
#include "ChaseMovementComponent.h"
#include "ClaudeGame.h"
#include "Components/SplineComponent.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	constexpr float DarkenTime = 0.25f;			// seconds to black before he goes back
	constexpr float LightenTime = 0.35f;
	constexpr float SpeedEase = 2.f;			// 1/s; how quickly the helicopter changes speed
	constexpr float ArriveTime = 1.5f;			// seconds over which it slows into the hover
	constexpr float ExitForward = 1600.f;		// cm/s; carrying him away at the end
	constexpr float ExitUp = 900.f;
	constexpr float ExitHeight = 5200.f;		// cm above the street, under the haze, for that first part
	constexpr float OpenAirDistance = 6000.f;	// cm from the end of the route: no tower stands ahead from there
	constexpr float ExitLevel = 13.f;			// s it stays under the cloud first, low over the city, when the way is clear
	constexpr float ExitEase = 0.6f;
	constexpr float HoverDistance = 300.f;		// cm from the end of the route that counts as hovering
	constexpr float CatchDip = 700.f;			// cm/s it is pulled down when he catches hold
	constexpr float RiseEase = 0.9f;			// 1/s
	constexpr float MeetLookAhead = 3.2f;		// seconds of his leap that are looked at
	constexpr float MeetStep = 0.04f;
	constexpr float MeetFallCost = 0.3f;		// seconds; prefers meeting him near the top of his leap over catching him in a dive
	constexpr float MeetHold = 1.15f;			// once it has started it follows him this much further before giving up
	constexpr float MeetFinish = 0.2f;			// seconds; the last moment, where it only holds its place
	constexpr float MaxShiftPull = 4500.f;		// cm/s per second
	constexpr float ReturnPull = 1.6f;			// 1/s; how softly it goes back on course after a miss
	constexpr float Bob = 60.f;					// cm it drifts up and down while hovering
	const FString NoText;
}

AChaseRoute::AChaseRoute()
{
	PrimaryActorTick.bCanEverTick = true;
	Path = CreateDefaultSubobject<USplineComponent>(TEXT("Path"));
	RootComponent = Path;
}

void AChaseRoute::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	if (Points.Num() >= 2)
	{
		Path->SetSplinePoints(Points, ESplineCoordinateSpace::World);
	}
}

void AChaseRoute::BeginPlay()
{
	Super::BeginPlay();
	if (Points.Num() < 2 || !Helicopter)
	{
		UE_LOG(LogChase, Error, TEXT("%s needs at least two Points and a Helicopter. There is no chase."), *GetName());
		SetActorTickEnabled(false);
		return;
	}
	Path->SetSplinePoints(Points, ESplineCoordinateSpace::World);
	RouteLength = Path->GetSplineLength();
	for (const FTransform& Place : Checkpoints)
	{
		CheckpointDistances.Add(Path->GetDistanceAlongSplineAtLocation(Place.GetLocation(), ESplineCoordinateSpace::World));
	}
}

void AChaseRoute::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Hero.IsValid())
	{
		Hero = Cast<AChaseHero>(UGameplayStatics::GetPlayerPawn(this, 0));
		if (!Hero.IsValid())
		{
			return;
		}
		Hero->OnRestart.AddUObject(this, &AChaseRoute::StartOver);
		Hero->RestartInstead.BindUObject(this, &AChaseRoute::TryAgain);
		Hero->AddTickPrerequisiteActor(this);		// so he hangs from where the helicopter is now, not where it was
		StartOver();
	}

	LightAge += DeltaSeconds;
	TrackHero();
	switch (State)
	{
	case EChaseState::Waiting:
		if (!Hero->IsWaitingToStomp())
		{
			State = EChaseState::Chasing;
		}
		break;

	case EChaseState::Chasing:
		RunTime += DeltaSeconds;
		TooFarTime = GetGap() > LoseGap ? TooFarTime + DeltaSeconds : 0.f;
		if (IsHovering() && !CheckpointDistances.IsEmpty() && Checkpoint == CheckpointDistances.Num() - 1)
		{
			HoverLeft -= DeltaSeconds;
		}
		if (Hero->IsHanging())
		{
			State = EChaseState::Caught;
			Helicopter->TakeWeight(MeetBar.Get());
			ExitVelocity = LastVelocity - FVector(0.f, 0.f, CatchDip);
			CaughtAge = 0.f;
			bOpenAir = FlownDistance >= RouteLength - OpenAirDistance;
			bMeeting = false;
			BestTime = BestTime > 0.f ? FMath::Min(BestTime, RunTime) : RunTime;
			UE_LOG(LogChase, Display, TEXT("Caught the helicopter in %.1f s with %d falls."), RunTime, Fails);
		}
		else if (TooFarTime > LoseTime || HoverLeft <= 0.f)
		{
			LoseThem();
		}
		break;

	case EChaseState::Lost:
		FailAge += DeltaSeconds;
		break;

	case EChaseState::Failed:
		RunTime += DeltaSeconds;
		FailAge += DeltaSeconds;
		if (FailAge >= DarkenTime)
		{
			ReturnToCheckpoint();
		}
		break;

	case EChaseState::Caught:
		break;
	}
	PlanMeeting();
	FlyHelicopter(DeltaSeconds, false);
	OfferGrab();
}

void AChaseRoute::TrackHero()
{
	if (State == EChaseState::Caught)
	{
		return;
	}
	HeroDistance = Path->GetDistanceAlongSplineAtLocation(Hero->GetActorLocation(), ESplineCoordinateSpace::World);
	if (State != EChaseState::Chasing || !Hero->GetChaseMovement()->IsMovingOnGround() || Hero->GetActorLocation().Z < StreetHeight)
	{
		return;
	}
	while (CheckpointDistances.IsValidIndex(Checkpoint + 1) && HeroDistance >= CheckpointDistances[Checkpoint + 1])
	{
		++Checkpoint;
	}
}

void AChaseRoute::FlyHelicopter(float DeltaSeconds, bool bSnap)
{
	if (State == EChaseState::Caught)
	{
		CaughtAge += DeltaSeconds;
		const FVector Away = Helicopter->GetActorForwardVector().GetSafeNormal2D() * ExitForward + FVector(0.f, 0.f, bOpenAir && CaughtAge < ExitLevel ? FMath::Clamp((ExitHeight - Helicopter->GetActorLocation().Z) * 0.6f, -1100.f, 300.f) : ExitUp);
		ExitVelocity = FMath::Lerp(ExitVelocity, Away, 1.f - FMath::Exp(-ExitEase * DeltaSeconds));
		Helicopter->Fly(Helicopter->GetActorLocation() + ExitVelocity * DeltaSeconds, ExitVelocity, Away, DeltaSeconds, false);
		return;
	}
	float Wanted = 0.f;
	if (State != EChaseState::Waiting)
	{
		const bool bSlow = IsChance();
		Wanted = FMath::Clamp((bSlow ? ChanceCruise : CruiseSpeed) + (GetWantedGap() - GetGap()) * RubberBand, bSlow ? ChanceSlowest : SlowestSpeed, bSlow ? ChanceFastest : FastestSpeed);
	}
	if (!bMeeting)		// while it goes to meet him it holds its speed, or the meeting place would keep moving
	{
		FlySpeed = bSnap ? Wanted : FMath::Lerp(FlySpeed, Wanted, 1.f - FMath::Exp(-SpeedEase * DeltaSeconds));
		Rise = FMath::Lerp(Rise, IsChance() ? ChanceRise : 0.f, bSnap ? 1.f : 1.f - FMath::Exp(-RiseEase * DeltaSeconds));
	}
	FlownDistance = GetDistanceAfter(DeltaSeconds);

	if (bSnap)
	{
		Shift = ShiftSpeed = FVector::ZeroVector;
		bMeeting = false;
	}
	MoveToMeet(DeltaSeconds);

	const FVector Along = Path->GetDirectionAtDistanceAlongSpline(FlownDistance, ESplineCoordinateSpace::World);
	const FVector Before = Helicopter->GetActorLocation();
	const FVector Place = GetFlightPlace(0.f) + Shift;
	LastVelocity = bSnap || DeltaSeconds <= 0.f ? FVector::ZeroVector : (Place - Before) / DeltaSeconds;
	Helicopter->Fly(Place, LastVelocity, Along, DeltaSeconds, bSnap);
}

float AChaseRoute::GetDistanceAfter(float Seconds) const
{
	const float Left = RouteLength - FlownDistance;
	if (FlySpeed * ArriveTime <= Left)
	{
		const float Free = Left / FMath::Max(FlySpeed, 1.f) - ArriveTime;		// seconds before it has to start braking
		if (Seconds <= Free)
		{
			return FlownDistance + FlySpeed * Seconds;
		}
		return RouteLength - FlySpeed * ArriveTime * FMath::Exp(-(Seconds - Free) / ArriveTime);
	}
	return RouteLength - Left * FMath::Exp(-Seconds / ArriveTime);
}

FVector AChaseRoute::GetFlightPlace(float Seconds) const
{
	const float Drift = Bob * FMath::Sin((GetWorld()->GetTimeSeconds() + Seconds) * 1.3f);
	const float Distance = GetDistanceAfter(Seconds);
	return Path->GetLocationAtDistanceAlongSpline(Distance, ESplineCoordinateSpace::World) + FVector(0.f, 0.f, FlyHeight + Rise + Drift);
}

bool AChaseRoute::IsHovering() const
{
	return FlownDistance >= RouteLength - HoverDistance;
}

bool AChaseRoute::IsChance() const
{
	return Chances.ContainsByPredicate([this](const FChaseChance& Chance) { return HeroDistance >= Chance.From && HeroDistance < Chance.To; });
}

// --- Meeting his leap --------------------------------------------------------

void AChaseRoute::PlanMeeting()
{
	const bool bWas = bMeeting;
	bMeeting = false;
	// Not before the first roof, or the opening stomp would already bring it to him.
	if (State != EChaseState::Chasing || Checkpoint == INDEX_NONE || Hero->GetChaseMovement()->MovementMode != MOVE_Falling)
	{
		return;
	}
	if (!bWas || !MeetBar.IsValid())
	{
		MeetBar = Helicopter->GetGrabBar(Hero->GetActorLocation());
	}
	// Walk along his leap and the helicopter's own course together, and find where the least help is needed.
	const FVector BarOffset = MeetBar->GetComponentLocation() - Helicopter->GetActorLocation();
	FVector Hand = Hero->GetReachPoint();
	FVector Speed = Hero->GetVelocity();
	float Best = UE_BIG_NUMBER;
	for (float Time = MeetStep; Time < MeetLookAhead; Time += MeetStep)
	{
		Hero->StepFlight(Hand, Speed, MeetStep);
		const FVector Off = Hand - GetFlightPlace(Time) - BarOffset;
		const float Cost = Off.Size() + MeetFallCost * FMath::Max(0.f, -Speed.Z);
		if (Off.SizeSquared() < FMath::Square(MeetShift * (bWas ? MeetHold : 1.f)) && Cost < Best)
		{
			Best = Cost;
			MeetGoal = Off;
			MeetTime = Time;
			bMeeting = true;
		}
	}
}

void AChaseRoute::MoveToMeet(float DeltaSeconds)
{
	if (bMeeting)
	{
		// The gentlest push that puts it there on time and at rest: speeds up for the first half, slows for the second.
		const float Left = FMath::Max(MeetTime, MeetFinish);
		const FVector Push = (MeetGoal - Shift) * (6.f / FMath::Square(Left)) - ShiftSpeed * (4.f / Left);
		ShiftSpeed += Push.GetClampedToMaxSize(MaxShiftPull) * DeltaSeconds;
	}
	else
	{
		ShiftSpeed += (-Shift * FMath::Square(ReturnPull) - ShiftSpeed * 2.f * ReturnPull) * DeltaSeconds;
	}
	Shift += ShiftSpeed * DeltaSeconds;
}

void AChaseRoute::OfferGrab()
{
	Hero->SetGrabBar(bMeeting && MeetTime < GrabWindow ? MeetBar.Get() : nullptr, GrabReach);
}
float AChaseRoute::GetWantedGap() const
{
	if (IsChance())
	{
		return ChanceGap;
	}
	return FMath::Lerp(GapAtStart, GapAtEnd, FMath::Clamp(HeroDistance / FMath::Max(RouteLength, 1.f), 0.f, 1.f));
}

void AChaseRoute::LoseThem()
{
	State = EChaseState::Lost;
	FailText = TEXT("THEY GOT AWAY");
	FailAge = 0.f;
	++Fails;
	UE_LOG(LogChase, Display, TEXT("Chase failed at %.0f m: too far behind. The city is his until he tries again from checkpoint %d."), HeroDistance / 100.f, Checkpoint);
}

bool AChaseRoute::TryAgain()
{
	if (State != EChaseState::Lost)
	{
		return false;
	}
	State = EChaseState::Failed;
	FailAge = 0.f;
	FailText.Reset();
	return true;
}

void AChaseRoute::ReturnToCheckpoint()
{
	const float Time = RunTime;
	const int32 Falls = Fails;
	State = EChaseState::Chasing;
	if (!Checkpoints.IsValidIndex(Checkpoint))
	{
		Hero->Restart();		// he never reached a roof, so back to the kneel; this also calls StartOver
		Fails = Falls;
		LightAge = 0.f;
		return;
	}
	Hero->RestartAt(Checkpoints[Checkpoint]);
	State = EChaseState::Chasing;
	RunTime = Time;
	TooFarTime = 0.f;
	HoverLeft = HoverTime;
	LightAge = 0.f;
	TrackHero();
	FlownDistance = FMath::Min(RouteLength, HeroDistance + GetWantedGap());
	FlyHelicopter(0.f, true);
}

void AChaseRoute::StartOver()
{
	State = EChaseState::Waiting;
	Checkpoint = INDEX_NONE;
	Fails = 0;
	RunTime = TooFarTime = FlySpeed = 0.f;
	HoverLeft = HoverTime;
	ExitVelocity = FVector::ZeroVector;
	TrackHero();
	FlownDistance = FMath::Min(RouteLength, HeroDistance + GapAtStart);
	FlyHelicopter(0.f, true);
}

float AChaseRoute::GetSecondsToLose() const
{
	if (State != EChaseState::Chasing)
	{
		return -1.f;
	}
	if (TooFarTime > 0.f)
	{
		return LoseTime - TooFarTime;
	}
	return HoverLeft < HoverTime * 0.5f ? HoverLeft : -1.f;
}

float AChaseRoute::GetDarkness() const
{
	if (State == EChaseState::Failed)
	{
		return FMath::Clamp(FailAge / DarkenTime, 0.f, 1.f);
	}
	return 1.f - FMath::Clamp(LightAge / LightenTime, 0.f, 1.f);
}

const FString& AChaseRoute::GetHint() const
{
	if (State == EChaseState::Chasing)
	{
		for (const FChaseHint& Hint : Hints)
		{
			if (HeroDistance >= Hint.From && HeroDistance < Hint.To)
			{
				return Hint.Text;
			}
		}
	}
	return NoText;
}