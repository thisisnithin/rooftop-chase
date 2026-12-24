#include "ChaseSound.h"
#include "Camera/PlayerCameraManager.h"
#include "ChaseHelicopter.h"
#include "ChaseHero.h"
#include "ChaseMovementComponent.h"
#include "ChaseWeather.h"
#include "ClaudeGame.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"

// Named, not anonymous: the engine joins several files into one before compiling, and ChaseHero.cpp uses some of the same words.
namespace ChaseHear
{
	const FName LoopNames[] = { TEXT("RainRoof_Loop"), TEXT("WindHigh_Loop"), TEXT("City_Loop"), TEXT("FallWind_Loop"), TEXT("MusicChase_Loop"),
		TEXT("Rotor_Loop"), TEXT("RotorSlap_Loop"), TEXT("Turbine_Loop"), TEXT("Coat_Loop"), TEXT("RopeStrain_Loop"), TEXT("StompCharge_Loop") };
	const FName SoleBones[] = { TEXT("foot_l"), TEXT("foot_r") };

	constexpr int32 VoiceCount = 14;			// single sounds at once; with the loops that leaves room in Unreal's usual 32
	constexpr int32 MostAlike = 3;				// of one kind at once
	constexpr float QuietEnd = 0.001f;			// a loop softer than this stops
	constexpr float CutFade = 0.12f;			// s
	constexpr float RestartFade = 0.35f;
	constexpr float PitchSpread = 0.06f;		// share up or down, so that no two sound the same
	constexpr float LoudSpread = 0.12f;
	constexpr float PitchEase = 8.f;			// 1/s
	constexpr float SpeedOfSound = 34300.f;		// cm/s
	constexpr float DuckFade = 1.5f;			// 1/s
	constexpr float LookEvery = 0.15f;			// s
	constexpr float LookDown = 6000.f;			// cm
	constexpr float LookUp = 3000.f;
	constexpr float RainFar = 0.3f;				// share of the rain still heard far above any roof
	constexpr float RainUnder = 0.45f;			// and with a roof over the camera
	constexpr float CityHigh = 14000.f;			// cm up, where the streets are at their softest
	constexpr float JumpedFar = 600.f;			// cm in one frame, on top of what the fastest move covers, means he was put there
	constexpr float FastestMove = 7000.f;		// cm/s
	constexpr float CutSpeed = 15000.f;			// cm/s; a camera or helicopter faster than this was put there

	constexpr float FootHeight = 17.f;			// cm; the same as StepHeight and StepSpeed in ChaseHero.cpp, so a step is heard when its splash is seen
	constexpr float FootSpeed = 250.f;			// cm/s
	constexpr float FootGap = 0.16f;			// s before the same foot can be heard again
	constexpr float FullRun = 2300.f;			// cm/s, his sprint
	constexpr float WallStep = 0.305f;			// s between two steps on a wall: half of his run clip, which is what plays there
	constexpr float WallClipSpeed = 900.f;		// cm/s at which that clip runs at its own speed
	constexpr float SoftFall = 900.f;			// cm/s; slower is a step down, not a landing
	constexpr float HardFall = 5000.f;
	constexpr float EasedShare = 0.6f;			// he brakes just before he runs on, but a deep fall still has to be heard
	constexpr float LeapSpeed = 600.f;			// cm/s upwards that counts as a jump
	constexpr float SlideFull = 2000.f;			// cm/s
	constexpr float RushFrom = 1100.f;			// cm/s where he starts to hear the air
	constexpr float RushFull = 5500.f;
	constexpr float RushOnRoof = 0.45f;			// share of it while he runs
	constexpr float CoatWind = 0.42f;			// share of the storm that reaches his coat; CoatWindShare in ChaseHero.h
	constexpr float CoatFrom = 500.f;			// cm/s of air
	constexpr float CoatFull = 4500.f;
	constexpr float CoatOnRoof = 0.6f;
	constexpr float RopeFull = 2600.f;			// cm/s2 of pull on the rope that makes it creak the most, about three times his weight
	constexpr float RopeBite = 0.09f;			// s from the throw to the catch
	constexpr float RiverLevel = -160.f;		// cm; WaterLevel in ChaseHero.cpp
	constexpr float SlapNear = 2500.f;			// cm; closer than this the blades slap at their hardest
	constexpr float SlapFar = 14000.f;
	constexpr float HangSoft = 0.7f;			// right under the rotor, so that it does not drown the ending
	constexpr float DullMusic = 450.f;			// Hz left of the music after they got away
	constexpr float OpenMusic = 20000.f;
	constexpr float FarMusic = 0.65f;			// share of the music when they are about to get away
	constexpr float LostMusic = 0.35f;

	float Glide(float Now, float Goal, float Speed, float DeltaSeconds)
	{
		return FMath::Lerp(Now, Goal, 1.f - FMath::Exp(-Speed * DeltaSeconds));
	}

	/** 0 at From, 1 at To. */
	float Share(float Value, float From, float To)
	{
		return FMath::Clamp((Value - From) / (To - From), 0.f, 1.f);
	}

	float Vary(float Spread)
	{
		return 1.f + FMath::FRandRange(-Spread, Spread);
	}
}

AChaseSound::AChaseSound()
{
	PrimaryActorTick.bCanEverTick = true;		// it listens for changes every frame
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;		// after his pose is final, so a step is heard as the foot lands
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void AChaseSound::BeginPlay()
{
	Super::BeginPlay();
	static_assert(int32(UE_ARRAY_COUNT(ChaseHear::LoopNames)) == int32(LoopCount), "Every loop needs a name.");
	for (int32 Index = 0; Index < LoopCount; ++Index)
	{
		UAudioComponent* Player = AddPlayer(ChaseHear::LoopNames[Index].ToString());
		Player->SetSound(Pick(ChaseHear::LoopNames[Index]));
		SetReach(Player, Index == Rotor || Index == RotorSlap ? EReach::Blades : Index == Turbine ? EReach::Engine
			: Index == Coat || Index == Strain || Index == Charge ? EReach::Body : EReach::Flat);
		LoopPlayers.Add(Player);
	}
	LoopPlayers[Music]->bEnableLowPassFilter = true;
	LoopPlayers[Music]->LowPassFilterFrequency = ChaseHear::OpenMusic;
	Loops[Rain].Rise = Loops[Rain].Fall = 4.f;
	Loops[Wind].Rise = 3.f;
	Loops[Wind].Fall = 1.2f;
	Loops[City].Rise = Loops[City].Fall = 1.f;
	Loops[Rush].Rise = 5.f;
	Loops[Rush].Fall = 7.f;
	Loops[Music].Rise = 9.f;
	Loops[Music].Fall = 1.6f;
	Loops[Charge].Rise = 14.f;
	Loops[Charge].Fall = 18.f;
	Loops[Strain].Rise = 9.f;
	Loops[Strain].Fall = 14.f;
	for (int32 Index = 0; Index < ChaseHear::VoiceCount; ++Index)
	{
		VoicePlayers.Add(AddPlayer(FString::Printf(TEXT("Voice%d"), Index)));
	}
	Voices.SetNum(ChaseHear::VoiceCount);
}

void AChaseSound::EndPlay(const EEndPlayReason::Type Reason)
{
	if (AChaseHero* Him = Hero.Get())
	{
		Him->OnRestart.RemoveAll(this);
		if (UChaseMovementComponent* Moves = Cast<UChaseMovementComponent>(Him->GetCharacterMovement()))
		{
			Moves->OnStompLaunch.RemoveAll(this);
		}
	}
	for (UAudioComponent* Player : LoopPlayers)
	{
		Player->Stop();
	}
	for (UAudioComponent* Player : VoicePlayers)
	{
		Player->Stop();
	}
	Super::EndPlay(Reason);
}

UAudioComponent* AChaseSound::AddPlayer(const FString& Name)
{
	UAudioComponent* Player = NewObject<UAudioComponent>(this, *Name);
	Player->bAutoActivate = false;
	Player->bAutoDestroy = false;
	Player->bStopWhenOwnerDestroyed = true;
	Player->SetupAttachment(RootComponent);
	Player->SetUsingAbsoluteLocation(true);
	Player->RegisterComponent();
	return Player;
}

bool AChaseSound::FindOthers()
{
	if (Hero.IsValid())
	{
		return true;
	}
	Hero = Cast<AChaseHero>(UGameplayStatics::GetPlayerPawn(this, 0));
	AChaseHero* Him = Hero.Get();
	if (!Him)
	{
		return false;
	}
	bKnowsHero = false;
	AddTickPrerequisiteActor(Him);
	Him->OnRestart.AddUObject(this, &AChaseSound::OnHeroRestart);
	if (UChaseMovementComponent* Moves = Cast<UChaseMovementComponent>(Him->GetCharacterMovement()))
	{
		Moves->OnStompLaunch.AddUObject(this, &AChaseSound::OnStomp);
	}
	const TActorIterator<AChaseWeather> Storm(GetWorld());
	Weather = Storm ? *Storm : nullptr;
	const TActorIterator<AChaseHelicopter> Copter(GetWorld());
	Helicopter = Copter ? *Copter : nullptr;
	const TActorIterator<AChaseRoute> Chase(GetWorld());
	Route = Chase ? *Chase : nullptr;
	if (Weather.IsValid())
	{
		Bolt = Cast<USceneComponent>(Weather->GetDefaultSubobjectByName(TEXT("Bolt")));
		if (!Bolt.IsValid())
		{
			UE_LOG(LogChase, Warning, TEXT("%s cannot find the Bolt of %s, so there is no thunder."), *GetName(), *Weather->GetName());
		}
	}
	if (!Route.IsValid())
	{
		UE_LOG(LogChase, Display, TEXT("%s found no route, so there is no chase music."), *GetName());
	}
	return true;
}

void AChaseSound::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (DeltaSeconds <= 0.f || !FindOthers())
	{
		return;
	}
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	Ear = Player && Player->PlayerCameraManager ? Player->PlayerCameraManager->GetCameraLocation() : Hero->GetActorLocation();
	Hush = Route.IsValid() ? 1.f - 0.85f * Route->GetDarkness() : 1.f;
	Duck = FMath::Max(0.f, Duck - ChaseHear::DuckFade * DeltaSeconds);
	HearHelicopter(DeltaSeconds);
	HearHero(DeltaSeconds);
	HearStorm(DeltaSeconds);
	HearRoute();
	UpdateVoices(DeltaSeconds);
	UpdateLoops(DeltaSeconds);
	bStomped = false;
}

// --- The hero ------------------------------------------------------------------

void AChaseSound::HearHero(float DeltaSeconds)
{
	AChaseHero* Him = Hero.Get();
	const UChaseMovementComponent* Moves = Him->GetChaseMovement();
	const FVector Place = Him->GetActorLocation();
	const FVector Feet = Place - FVector(0.f, 0.f, Him->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	const FVector Velocity = Moves->Velocity;
	const bool bOnGround = Moves->IsMovingOnGround();
	const bool bHanging = Him->IsHanging();
	const EChaseMove Move = Moves->GetChaseMove();
	const bool bOnRope = Move == EChaseMove::Grapple;
	const bool bOnWall = Move == EChaseMove::WallRun || Move == EChaseMove::WallClimb;
	const bool bSliding = Moves->IsLandSliding();
	const bool bWet = Feet.Z < ChaseHear::RiverLevel;
	const bool bRisingNow = !bOnGround && Velocity.Z > 0.f;
	USceneComponent* Body = Him->GetRootComponent();

	const bool bPutThere = bKnowsHero && FVector::Dist(Place, HeroPlace) > ChaseHear::JumpedFar + ChaseHear::FastestMove * DeltaSeconds;
	if (!bKnowsHero || bPutThere)
	{
		if (bPutThere)
		{
			ForgetHero();
		}
		// Start from how things are now, so nothing is mistaken for a change.
		bKnowsHero = true;
		bWasOnGround = bOnGround;
		bWasSliding = bSliding;
		bWasOnRope = bOnRope;
		bWasHanging = bHanging;
		bWasOnWall = bOnWall;
		bWasWet = bWet;
		bRising = bRisingNow;
		Impact = FallTop = 0.f;
	}
	HeroPlace = Place;

	if (bWet && !bWasWet)
	{
		PlayOnce(TEXT("Plunge"), PlungeVolume, ChaseHear::Vary(0.03f), Feet, EReach::Blast);
	}

	// --- leaving the ground and coming back to it
	if (!bOnGround)
	{
		Impact = FMath::Max(0.f, -Velocity.Z);
		FallTop = Impact > 0.f ? FMath::Max(FallTop, Impact) : 0.f;
		if (bWasOnGround && !bStomped && !bOnRope && Velocity.Z > ChaseHear::LeapSpeed)
		{
			PlayOnce(TEXT("Leap"), SnapVolume * 0.7f, 1.12f * ChaseHear::Vary(ChaseHear::PitchSpread), Place, EReach::Body, Body);
			PlayOnce(TEXT("Step"), StepVolume, 0.9f * ChaseHear::Vary(ChaseHear::PitchSpread), Feet, EReach::Body);
		}
		if (bRising && !bRisingNow && !bOnRope && !bHanging)
		{
			PlayOnce(TEXT("CoatSnap"), SnapVolume * 0.8f, ChaseHear::Vary(ChaseHear::PitchSpread), Place, EReach::Body, Body);		// at the top the air turns his coat over
		}
	}
	else if (!bWasOnGround)
	{
		if (FallTop > ChaseHear::SoftFall && !bWet)
		{
			const float Hard = FMath::Max(ChaseHear::Share(Impact, ChaseHear::SoftFall, ChaseHear::HardFall), ChaseHear::EasedShare * ChaseHear::Share(FallTop, ChaseHear::SoftFall, ChaseHear::HardFall));
			PlayOnce(TEXT("Land"), LandVolume * FMath::Lerp(0.4f, 1.f, FMath::Sqrt(Hard)), FMath::Lerp(1.12f, 0.88f, Hard) * ChaseHear::Vary(0.03f), Feet, EReach::Body);
			PlayOnce(TEXT("CoatSnap"), SnapVolume * FMath::Lerp(0.4f, 1.f, Hard), 0.9f * ChaseHear::Vary(ChaseHear::PitchSpread), Place, EReach::Body, Body);
			Duck = FMath::Max(Duck, 0.6f * Hard);
			FootAge[0] = FootAge[1] = 0.f;		// both feet are in this one already
		}
		Impact = FallTop = 0.f;
	}

	// --- sliding to a stop through the water
	if (bSliding && !bWasSliding)
	{
		const float Force = ChaseHear::Share(Velocity.Size2D(), 0.f, ChaseHear::SlideFull);
		SlidePlayer = PlayOnce(TEXT("WaterSlide"), SlideVolume * FMath::Lerp(0.4f, 1.f, Force) * FMath::Lerp(0.6f, 1.f, AChaseWeather::GetWater(Feet)), ChaseHear::Vary(ChaseHear::PitchSpread), Feet, EReach::Body, Body);
	}
	else if (bWasSliding && !bSliding && SlidePlayer.IsValid())
	{
		SlidePlayer->FadeOut(0.3f, 0.f);
		SlidePlayer = nullptr;
	}

	// --- the rope
	if (bOnRope && !bWasOnRope)
	{
		PlayOnce(TEXT("RopeThrow"), RopeVolume, ChaseHear::Vary(ChaseHear::PitchSpread), Him->GetReachPoint(), EReach::Body, Body);
		// The hook may be 65 m off, so the bite is heard where he holds the rope.
		PlayLater(TEXT("RopeCatch"), RopeVolume, ChaseHear::Vary(0.03f), Place, EReach::Body, ChaseHear::RopeBite);
	}
	else if (bWasOnRope && !bOnRope && !bOnGround)
	{
		PlayOnce(TEXT("Leap"), SnapVolume, ChaseHear::Vary(ChaseHear::PitchSpread), Place, EReach::Body, Body);
		PlayOnce(TEXT("CoatSnap"), SnapVolume, ChaseHear::Vary(ChaseHear::PitchSpread), Place, EReach::Body, Body);
	}
	float Pull = 0.f;
	if (bOnRope)
	{
		// What the rope has to hold: him, and the turn he is swung round in.
		const float Length = FMath::Max(100.f, float(FVector::Dist(Moves->GetAnchor(), Place)));
		Pull = ChaseHear::Share(FMath::Square(Velocity.Size()) / Length + 980.f * (1.f - 0.5f * FMath::Abs(Moves->GetSwingPhase())), 400.f, ChaseHear::RopeFull);
	}
	SetLoop(Strain, bOnRope ? StrainVolume * FMath::Lerp(0.25f, 1.f, Pull) : 0.f, FMath::Lerp(0.85f, 1.2f, Pull));
	LoopPlayers[Strain]->SetWorldLocation(Him->GetReachPoint());

	// --- his hand on the helicopter
	if (bHanging && !bWasHanging)
	{
		PlayOnce(TEXT("Grab"), GrabVolume, 1.f, Him->GetReachPoint(), EReach::Body, Body);
		PlayLater(TEXT("CoatSnap"), SnapVolume, 0.92f, Place, EReach::Body, 0.18f);
		Duck = 1.f;
	}

	HearSteps(DeltaSeconds, Feet);

	// --- walls: the run clip goes on there, so its rhythm is kept
	if (bOnWall)
	{
		WallStride = bWasOnWall ? WallStride - DeltaSeconds * FMath::Clamp(float(Velocity.Size()) / ChaseHear::WallClipSpeed, 0.75f, 1.f) : 0.f;
		if (WallStride <= 0.f)
		{
			WallStride += ChaseHear::WallStep;
			const FVector Sole = Feet - Moves->GetWallNormal() * 40.f;
			PlayOnce(TEXT("WallStep"), WallStepVolume * ChaseHear::Vary(ChaseHear::LoudSpread), ChaseHear::Vary(ChaseHear::PitchSpread), Sole, EReach::Body);
		}
	}

	// --- charging: the roof trembles higher and harder
	const float Held = Moves->IsCharging() ? Moves->GetCharge() : 0.f;
	SetLoop(Charge, Moves->IsCharging() ? ChargeVolume * FMath::Lerp(0.2f, 1.f, Held) : 0.f, FMath::Lerp(0.8f, 1.35f, Held));
	LoopPlayers[Charge]->SetWorldLocation(Feet);

	// --- the air. Hanging, he moves as fast as the helicopter does
	const FVector Gale = Weather.IsValid() ? Weather->GetWind() : FVector::ZeroVector;
	const float Speed = bHanging ? CopterSpeed : float(Velocity.Size());
	const float Air = bHanging ? CopterSpeed + float(Gale.Size()) * ChaseHear::CoatWind : float((Velocity - Gale * ChaseHear::CoatWind).Size());
	const float Fast = ChaseHear::Share(Speed, ChaseHear::RushFrom, ChaseHear::RushFull);
	SetLoop(Rush, RushVolume * FMath::Pow(Fast, 1.3f) * (bOnGround ? ChaseHear::RushOnRoof : 1.f), FMath::Lerp(0.85f, 1.25f, Fast));
	const float Beat = ChaseHear::Share(Air, ChaseHear::CoatFrom, ChaseHear::CoatFull);
	SetLoop(Coat, CoatVolume * FMath::Pow(Beat, 0.8f) * (bOnGround ? ChaseHear::CoatOnRoof : 1.f), FMath::Lerp(0.8f, 1.2f, Beat));
	LoopPlayers[Coat]->SetWorldLocation(Place);
	SnapLeft -= DeltaSeconds * Beat;			// the harder it blows, the sooner
	if (SnapLeft <= 0.f)
	{
		SnapLeft = FMath::FRandRange(0.35f, 1.1f);
		PlayOnce(TEXT("CoatSnap"), SnapVolume * FMath::Lerp(0.25f, 0.6f, Beat) * ChaseHear::Vary(ChaseHear::LoudSpread), ChaseHear::Vary(2.f * ChaseHear::PitchSpread), Place, EReach::Body, Body);
	}

	bWasOnGround = bOnGround;
	bWasSliding = bSliding;
	bWasOnRope = bOnRope;
	bWasHanging = bHanging;
	bWasOnWall = bOnWall;
	bWasWet = bWet;
	bRising = bRisingNow;
}

void AChaseSound::HearSteps(float DeltaSeconds, const FVector& Feet)
{
	const UChaseMovementComponent* Moves = Hero->GetChaseMovement();
	const float Speed = Moves->Velocity.Size2D();
	for (int32 Foot = 0; Foot < UE_ARRAY_COUNT(ChaseHear::SoleBones); ++Foot)
	{
		FootAge[Foot] += DeltaSeconds;
		if (!Moves->IsMovingOnGround())
		{
			continue;
		}
		// The same test as AChaseHero::UpdateFootsteps, which throws up the water.
		const FVector Place = Hero->GetMesh()->GetSocketLocation(ChaseHear::SoleBones[Foot]);
		const bool bDown = Place.Z - Feet.Z < ChaseHear::FootHeight;
		if (bDown && !bFootDown[Foot] && Speed > ChaseHear::FootSpeed && FootAge[Foot] > ChaseHear::FootGap && !Moves->IsLandSliding())
		{
			FootAge[Foot] = 0.f;
			const float Water = AChaseWeather::GetWater(Place);
			const float Force = FMath::Lerp(0.4f, 1.f, ChaseHear::Share(Speed, ChaseHear::FootSpeed, ChaseHear::FullRun));
			PlayOnce(TEXT("Step"), StepVolume * Force * FMath::Lerp(0.7f, 1.f, Water) * ChaseHear::Vary(ChaseHear::LoudSpread),
				FMath::Lerp(1.1f, 0.96f, Water) * ChaseHear::Vary(ChaseHear::PitchSpread), FVector(Place.X, Place.Y, Feet.Z), EReach::Body);
		}
		bFootDown[Foot] = bDown;
	}
}

void AChaseSound::OnStomp(float Power)
{
	AChaseHero* Him = Hero.Get();
	if (!Him)
	{
		return;
	}
	bStomped = true;
	const FVector Place = Him->GetActorLocation();
	const FVector Feet = Place - FVector(0.f, 0.f, Him->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	PlayOnce(TEXT("StompLaunch"), StompVolume * FMath::Lerp(0.5f, 1.f, Power), FMath::Lerp(1.15f, 0.92f, Power), Feet, EReach::Blast);
	PlayOnce(TEXT("Leap"), SnapVolume * 1.4f, FMath::Lerp(1.f, 0.85f, Power), Place, EReach::Body, Him->GetRootComponent());
	PlayLater(TEXT("CoatSnap"), SnapVolume * 1.3f, 0.95f, Place, EReach::Blast, 0.1f);
	Duck = FMath::Max(Duck, FMath::Lerp(0.6f, 1.f, Power));
}

void AChaseSound::OnHeroRestart()
{
	ForgetHero();
	bKnowsHero = false;
	bStomped = false;
	// The music begins again with his next stomp, from its first beat.
	LoopPlayers[Music]->FadeOut(ChaseHear::RestartFade, 0.f);
	Loops[Music].Level = Loops[Music].Goal = 0.f;
}

void AChaseSound::ForgetHero()
{
	for (int32 Index = 0; Index < VoicePlayers.Num(); ++Index)
	{
		if (!Voices[Index].Kind.ToString().StartsWith(TEXT("Thunder")) && VoicePlayers[Index]->IsPlaying())
		{
			VoicePlayers[Index]->FadeOut(ChaseHear::CutFade, 0.f);
		}
	}
	Later.RemoveAll([](const FLater& Next) { return Next.Reach != EReach::Sky; });
	for (const ELoop Loop : { Rush, Coat, Strain, Charge })
	{
		Loops[Loop].Goal = 0.f;
	}
	SlidePlayer = nullptr;
	Impact = FallTop = WallStride = 0.f;
	bFootDown[0] = bFootDown[1] = true;
}

// --- The storm -----------------------------------------------------------------

void AChaseSound::HearStorm(float DeltaSeconds)
{
	LookLeft -= DeltaSeconds;
	if (LookLeft <= 0.f)
	{
		LookLeft = ChaseHear::LookEvery;
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseHearing), false, Hero.Get());
		FHitResult Hit;
		OpenAir = GetWorld()->LineTraceSingleByChannel(Hit, Ear, Ear - FVector(0.f, 0.f, ChaseHear::LookDown), ECC_Visibility, Params) ? Hit.Distance : ChaseHear::LookDown;
		bSheltered = GetWorld()->LineTraceTestByChannel(Ear, Ear + FVector(0.f, 0.f, ChaseHear::LookUp), ECC_Visibility, Params);
	}
	const float Gust = Weather.IsValid() ? FMath::Clamp(Weather->GetGust(), 0.f, 1.3f) : 0.f;
	const float Back = 1.f - DuckDepth * Duck;
	// The rain itself is silent; it is the roof it bursts on that is heard.
	const float Near = FMath::Lerp(1.f, ChaseHear::RainFar, FMath::Sqrt(ChaseHear::Share(OpenAir, 500.f, ChaseHear::LookDown)));
	SetLoop(Rain, Weather.IsValid() ? RainVolume * Near * (bSheltered ? ChaseHear::RainUnder : 1.f) * (1.f + 0.2f * Gust) * Back : 0.f);
	SetLoop(Wind, WindVolume * FMath::Lerp(0.45f, 1.f, Gust) * (bSheltered ? 0.6f : 1.f) * Back, FMath::Lerp(0.94f, 1.1f, Gust));
	SetLoop(City, CityVolume * FMath::Lerp(1.f, 0.45f, ChaseHear::Share(Ear.Z, 0.f, ChaseHear::CityHigh)) * Back);

	// The storm moves its bolt to a new place for every strike. Light is there at once; the sound takes 3 seconds for each kilometre.
	if (const USceneComponent* Now = Bolt.Get())
	{
		const FVector Place = Now->GetComponentLocation();
		if (bKnowsBolt && !Place.Equals(BoltPlace, 1.f))
		{
			const float Distance = FVector::Dist2D(Place, Ear);
			const bool bCrack = Distance < CrackDistance;
			const float Loud = FMath::Lerp(1.f, 0.55f, ChaseHear::Share(Distance, 60000.f, 180000.f));
			PlayLater(bCrack ? TEXT("ThunderNear") : TEXT("ThunderFar"), ThunderVolume * Loud * ChaseHear::Vary(ChaseHear::LoudSpread), ChaseHear::Vary(ChaseHear::PitchSpread),
				Place + FVector(0.f, 0.f, 30000.f), EReach::Sky, Distance / ChaseHear::SpeedOfSound, bCrack ? 0.8f : 0.f);
		}
		BoltPlace = Place;
		bKnowsBolt = true;
	}
}

// --- The helicopter ------------------------------------------------------------

void AChaseSound::HearHelicopter(float DeltaSeconds)
{
	const AChaseHelicopter* Copter = Helicopter.Get();
	if (!Copter)
	{
		SetLoop(Rotor, 0.f);
		SetLoop(RotorSlap, 0.f);
		SetLoop(Turbine, 0.f);
		return;
	}
	const FVector Place = Copter->GetActorLocation();
	const float Distance = FVector::Dist(Place, Ear);
	if (bKnowsCopter)
	{
		const float Speed = FVector::Dist(Place, CopterPlace) / DeltaSeconds;
		const float Away = (Distance - CopterDistance) / DeltaSeconds;
		if (Speed < ChaseHear::CutSpeed && FMath::Abs(Away) < ChaseHear::CutSpeed)
		{
			CopterSpeed = ChaseHear::Glide(CopterSpeed, Speed, 5.f, DeltaSeconds);
			CopterAway = ChaseHear::Glide(CopterAway, Away, 4.f, DeltaSeconds);
		}
		else
		{
			CopterSpeed = CopterAway = 0.f;		// it was put there, it did not fly
		}
	}
	CopterPlace = Place;
	CopterDistance = Distance;
	bKnowsCopter = true;

	const float Shift = ChaseHear::SpeedOfSound / (ChaseHear::SpeedOfSound + FMath::Clamp(CopterAway, -6000.f, 6000.f) * Doppler);
	const float Soft = Hero->IsHanging() ? ChaseHear::HangSoft : 1.f;
	// Leaning on its blades to turn or to climb makes them slap.
	const float Work = FMath::Lerp(0.8f, 1.f, ChaseHear::Share(CopterSpeed, 500.f, 3500.f));
	const float Near = 1.f - ChaseHear::Share(Distance, ChaseHear::SlapNear, ChaseHear::SlapFar);
	SetLoop(Rotor, RotorVolume * Soft * Work, Shift);
	SetLoop(RotorSlap, RotorSlapVolume * Soft * Work * FMath::Lerp(0.4f, 1.f, Near), Shift);
	SetLoop(Turbine, TurbineVolume * Soft, Shift * FMath::Lerp(0.97f, 1.04f, ChaseHear::Share(CopterSpeed, 0.f, 4000.f)));
	for (const ELoop Loop : { Rotor, RotorSlap, Turbine })
	{
		LoopPlayers[Loop]->SetWorldLocation(Place);
	}
}

// --- The chase -----------------------------------------------------------------

void AChaseSound::HearRoute()
{
	const AChaseRoute* Chase = Route.Get();
	if (!Chase)
	{
		SetLoop(Music, 0.f);
		return;
	}
	const EChaseState State = Chase->GetState();
	const float Back = 1.f - 0.6f * DuckDepth * Duck;
	switch (State)
	{
	case EChaseState::Chasing:
	case EChaseState::Failed:
		SetLoop(Music, MusicVolume * FMath::Lerp(ChaseHear::FarMusic, 1.f, Chase->GetCloseness()) * Back);
		break;
	case EChaseState::Lost:
		SetLoop(Music, MusicVolume * ChaseHear::LostMusic);
		break;
	default:
		SetLoop(Music, 0.f);
		break;
	}
	if (State == EChaseState::Caught && LastState != EChaseState::Caught)
	{
		LoopPlayers[Music]->FadeOut(0.25f, 0.f);
		Loops[Music].Level = 0.f;
		PlayLater(TEXT("MusicEnd"), EndingVolume, 1.f, Ear, EReach::Flat, 0.15f);
	}
	LastState = State;
}

// --- Playing -------------------------------------------------------------------

void AChaseSound::SetReach(UAudioComponent* Player, EReach Reach)
{
	Player->bAllowSpatialization = Reach != EReach::Flat;
	Player->bOverrideAttenuation = Reach != EReach::Flat;
	if (Reach == EReach::Flat)
	{
		return;
	}
	float Full = 0.f;			// cm around it where it is as loud as it gets
	float Gone = 0.f;			// cm beyond that where nothing is left
	float Dull = 20000.f;		// Hz that are left out there; air swallows the high ones first
	switch (Reach)
	{
	case EReach::Body:		Full = 1500.f;		Gone = 9000.f;		Dull = 6000.f; break;
	case EReach::Blast:		Full = 5000.f;		Gone = 40000.f;		Dull = 2500.f; break;
	case EReach::Engine:	Full = 1200.f;		Gone = 16000.f;		Dull = 4000.f; break;
	case EReach::Blades:	Full = 1500.f;		Gone = 45000.f;		Dull = 900.f; break;
	default:				Full = 1000000.f;	Gone = 1000000.f; break;		// thunder is made softer by its distance before it is played
	}
	FSoundAttenuationSettings& Air = Player->AttenuationOverrides;
	Air = FSoundAttenuationSettings();
	Air.bAttenuate = true;
	Air.bSpatialize = true;
	Air.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
	Air.AttenuationShape = EAttenuationShape::Sphere;
	Air.AttenuationShapeExtents = FVector(Full, 0.f, 0.f);
	Air.FalloffDistance = Gone;
	Air.bAttenuateWithLPF = Dull < 20000.f;
	Air.LPFRadiusMin = Full;
	Air.LPFRadiusMax = Full + Gone;
	Air.LPFFrequencyAtMin = 20000.f;
	Air.LPFFrequencyAtMax = Dull;
}

USoundWave* AChaseSound::Pick(FName Kind)
{
	if (const TObjectPtr<USoundWave>* Only = Sounds.Find(Kind); Only && *Only)
	{
		return *Only;
	}
	TArray<int32, TInlineAllocator<16>> Choices;
	const int32 Last = LastPick.FindRef(Kind);			// 0 when there was none
	int32 Count = 0;
	for (int32 Number = 1; ; ++Number)
	{
		const TObjectPtr<USoundWave>* Wave = Sounds.Find(FName(*FString::Printf(TEXT("%s_%d"), *Kind.ToString(), Number)));
		if (!Wave || !*Wave)
		{
			break;
		}
		++Count;
		if (Number != Last)
		{
			Choices.Add(Number);
		}
	}
	if (Count == 0)
	{
		if (!Missing.Contains(Kind))
		{
			Missing.Add(Kind);
			UE_LOG(LogChase, Warning, TEXT("%s has no sound called %s, so that stays silent. Run Tools/make_sound.py."), *GetName(), *Kind.ToString());
		}
		return nullptr;
	}
	const int32 Number = Choices.IsEmpty() ? 1 : Choices[FMath::RandHelper(Choices.Num())];
	LastPick.Add(Kind, Number);
	return Sounds.FindRef(FName(*FString::Printf(TEXT("%s_%d"), *Kind.ToString(), Number)));
}

UAudioComponent* AChaseSound::PlayOnce(FName Kind, float Volume, float Pitch, const FVector& Place, EReach Reach, USceneComponent* Follow)
{
	USoundWave* Wave = Volume > ChaseHear::QuietEnd ? Pick(Kind) : nullptr;
	if (!Wave)
	{
		return nullptr;
	}
	// A free player if there is one, but never more than a few of one kind: then the oldest of them makes room.
	int32 Free = INDEX_NONE;
	int32 Oldest = 0;
	int32 OldestAlike = INDEX_NONE;
	int32 Alike = 0;
	for (int32 Index = 0; Index < VoicePlayers.Num(); ++Index)
	{
		if (!VoicePlayers[Index]->IsPlaying())
		{
			Free = Index;
			continue;
		}
		if (Voices[Index].Started < Voices[Oldest].Started)
		{
			Oldest = Index;
		}
		if (Voices[Index].Kind == Kind)
		{
			++Alike;
			if (OldestAlike == INDEX_NONE || Voices[Index].Started < Voices[OldestAlike].Started)
			{
				OldestAlike = Index;
			}
		}
	}
	const int32 Slot = Alike >= ChaseHear::MostAlike ? OldestAlike : Free != INDEX_NONE ? Free : Oldest;
	UAudioComponent* Player = VoicePlayers[Slot];
	Player->Stop();
	Player->SetSound(Wave);
	SetReach(Player, Reach);
	Player->SetWorldLocation(Place);
	Player->SetVolumeMultiplier(Volume * Master);
	Player->SetPitchMultiplier(Pitch);
	FVoice& Voice = Voices[Slot];
	Voice.Kind = Kind;
	Voice.Started = GetWorld()->GetTimeSeconds();
	Voice.Follow = Follow;
	Voice.Offset = Follow ? Place - Follow->GetComponentLocation() : FVector::ZeroVector;
	Player->Play();
	return Player;
}

void AChaseSound::PlayLater(FName Kind, float Volume, float Pitch, const FVector& Place, EReach Reach, float Delay, float InDuck)
{
	FLater Next;
	Next.Kind = Kind;
	Next.Volume = Volume;
	Next.Pitch = Pitch;
	Next.Place = Place;
	Next.Reach = Reach;
	Next.Left = Delay;
	Next.Duck = InDuck;
	Later.Add(Next);
}

void AChaseSound::UpdateVoices(float DeltaSeconds)
{
	for (int32 Index = Later.Num() - 1; Index >= 0; --Index)
	{
		Later[Index].Left -= DeltaSeconds;
		if (Later[Index].Left <= 0.f)
		{
			const FLater Now = Later[Index];
			Later.RemoveAt(Index);
			// What he does a moment later happens where he is by then.
			const bool bHis = Now.Reach == EReach::Body || Now.Reach == EReach::Blast;
			PlayOnce(Now.Kind, Now.Volume, Now.Pitch, bHis ? Hero->GetActorLocation() : Now.Place, Now.Reach, bHis ? Hero->GetRootComponent() : nullptr);
			Duck = FMath::Max(Duck, Now.Duck);
		}
	}
	for (int32 Index = 0; Index < VoicePlayers.Num(); ++Index)
	{
		if (const USceneComponent* Follow = Voices[Index].Follow.Get(); Follow && VoicePlayers[Index]->IsPlaying())
		{
			VoicePlayers[Index]->SetWorldLocation(Follow->GetComponentLocation() + Voices[Index].Offset);
		}
	}
}

void AChaseSound::SetLoop(ELoop Loop, float Volume, float Pitch)
{
	Loops[Loop].Goal = Volume;
	Loops[Loop].PitchGoal = Pitch;
}

void AChaseSound::UpdateLoops(float DeltaSeconds)
{
	const bool bLost = Route.IsValid() && Route->GetState() == EChaseState::Lost;
	MusicOpen = ChaseHear::Glide(MusicOpen, bLost ? 0.f : 1.f, bLost ? 1.2f : 4.f, DeltaSeconds);
	LoopPlayers[Music]->SetLowPassFilterFrequency(ChaseHear::DullMusic * FMath::Pow(ChaseHear::OpenMusic / ChaseHear::DullMusic, MusicOpen));
	for (int32 Index = 0; Index < LoopCount; ++Index)
	{
		FLoop& Loop = Loops[Index];
		UAudioComponent* Player = LoopPlayers[Index];
		if (!Player->Sound || Player->GetPlayState() == EAudioComponentPlayState::FadingOut)
		{
			continue;
		}
		const float Goal = Loop.Goal * Hush;
		Loop.Level = ChaseHear::Glide(Loop.Level, Goal, Goal > Loop.Level ? Loop.Rise : Loop.Fall, DeltaSeconds);
		if (Loop.Level < ChaseHear::QuietEnd && Goal < ChaseHear::QuietEnd)
		{
			Loop.Level = 0.f;
			Player->Stop();
			continue;
		}
		const bool bStart = !Player->IsPlaying();
		Loop.Pitch = bStart ? Loop.PitchGoal : ChaseHear::Glide(Loop.Pitch, Loop.PitchGoal, ChaseHear::PitchEase, DeltaSeconds);
		Player->SetVolumeMultiplier(Loop.Level * Master);
		Player->SetPitchMultiplier(Loop.Pitch);
		if (bStart)
		{
			// The music always begins on its first beat, the others somewhere in the middle, so they never start alike.
			Player->Play(Index == Music ? 0.f : FMath::FRand() * 0.9f * Player->Sound->Duration);
		}
	}
}
