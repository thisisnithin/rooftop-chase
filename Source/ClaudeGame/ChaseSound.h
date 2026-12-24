#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseRoute.h"
#include "ChaseSound.generated.h"

class AChaseHelicopter;
class AChaseHero;
class AChaseWeather;
class UAudioComponent;
class USceneComponent;
class USoundWave;

/**
 * Everything that is heard. It watches the hero, the helicopter, the storm and the route, and never changes them.
 * Loops are always there and only their loudness and pitch move; single sounds are played when it sees something happen.
 * Tools/make_sound.py brings in the files and fills in Sounds.
 */
UCLASS()
class CLAUDEGAME_API AChaseSound : public AActor
{
	GENERATED_BODY()

public:
	AChaseSound();
	virtual void Tick(float DeltaSeconds) override;

	/** The recordings by name, without the S_ of the file. Several of one kind end in _1, _2 and so on, and are taken in turn at random. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sound")
	TMap<FName, TObjectPtr<USoundWave>> Sounds;

	// --- Loudness: 1 is the file as it is, 0.5 is 6 dB softer ---
	/** Everything together. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness", meta = (ClampMin = "0", ClampMax = "2"))
	float Master = 0.8f;
	/** Rain bursting on the roof around the camera. Falls away by itself high in the air. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Storm", meta = (ClampMin = "0", ClampMax = "2"))
	float RainVolume = 0.6f;
	/** The wind at the top of a gust. Between gusts it is about half of this. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Storm", meta = (ClampMin = "0", ClampMax = "2"))
	float WindVolume = 0.75f;
	/** Traffic on the wet streets, from the street. Softer from high up. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Storm", meta = (ClampMin = "0", ClampMax = "2"))
	float CityVolume = 0.35f;
	/** The nearest thunder. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Storm", meta = (ClampMin = "0", ClampMax = "2"))
	float ThunderVolume = 1.f;
	/** The deep beat of the main rotor, heard from beside the helicopter. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Helicopter", meta = (ClampMin = "0", ClampMax = "2"))
	float RotorVolume = 1.f;
	/** The hard slap of the blades on top of it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Helicopter", meta = (ClampMin = "0", ClampMax = "2"))
	float RotorSlapVolume = 0.6f;
	/** The whine of the engine, only heard near it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Helicopter", meta = (ClampMin = "0", ClampMax = "2"))
	float TurbineVolume = 0.35f;
	/** A step at full sprint in a full puddle. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float StepVolume = 0.65f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float WallStepVolume = 0.8f;
	/** The hardest landing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float LandVolume = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float SlideVolume = 0.8f;
	/** A fully charged stomp. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float StompVolume = 1.f;
	/** The roof trembling under him at a full charge. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float ChargeVolume = 0.9f;
	/** Air rushing past at his fastest. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float RushVolume = 1.f;
	/** His coat beating in the fastest air. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float CoatVolume = 0.7f;
	/** One crack of the coat, and the air he pushes aside as he leaps. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float SnapVolume = 0.6f;
	/** Throwing the rope, and the rope catching hold. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float RopeVolume = 0.9f;
	/** The rope creaking under his full weight at the bottom of a swing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float StrainVolume = 0.7f;
	/** His hand closing on the helicopter. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float GrabVolume = 1.f;
	/** Falling into the river or the sea. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Hero", meta = (ClampMin = "0", ClampMax = "2"))
	float PlungeVolume = 1.f;
	/** The chase music when he is right behind them. It sinks to about two thirds as they pull away. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Music", meta = (ClampMin = "0", ClampMax = "2"))
	float MusicVolume = 0.55f;
	/** The last chord, when he has caught them. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loudness|Music", meta = (ClampMin = "0", ClampMax = "2"))
	float EndingVolume = 0.9f;

	// --- Behaviour ---
	/** How much the storm and the music step back for a stomp or a near strike of lightning, 0 to 1. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sound", meta = (ClampMin = "0", ClampMax = "1"))
	float DuckDepth = 0.5f;
	/** Share of the true change of pitch as the helicopter comes or goes. 1 is real. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sound", meta = (ClampMin = "0", ClampMax = "2"))
	float Doppler = 1.f;
	/** Lightning nearer than this cracks, further away it only rolls. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sound", meta = (ClampMin = "0", Units = "cm"))
	float CrackDistance = 105000.f;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	/** Every loop. The names of their files are in the same order in LoopNames. */
	enum ELoop : int32 { Rain, Wind, City, Rush, Music, Rotor, RotorSlap, Turbine, Coat, Strain, Charge, LoopCount };

	/** How far a sound carries. */
	enum class EReach : uint8
	{
		Flat,		// in both ears, from nowhere
		Body,		// what he does
		Blast,		// heard over several roofs
		Engine,		// the helicopter's engine
		Blades,		// its rotor, over half the route
		Sky			// thunder: only its direction matters
	};

	struct FLoop
	{
		float Level = 0.f;		// loudness now, before Master
		float Goal = 0.f;
		float Pitch = 1.f;
		float PitchGoal = 1.f;
		float Rise = 6.f;		// 1/s
		float Fall = 4.f;		// 1/s
	};

	struct FVoice
	{
		FName Kind;
		double Started = 0.0;
		TWeakObjectPtr<USceneComponent> Follow;
		FVector Offset = FVector::ZeroVector;
	};

	struct FLater
	{
		FName Kind;
		float Volume = 1.f;
		float Pitch = 1.f;
		FVector Place = FVector::ZeroVector;
		EReach Reach = EReach::Body;
		float Left = 0.f;		// s until it is heard
		float Duck = 0.f;
	};

	bool FindOthers();
	void HearHero(float DeltaSeconds);
	void HearSteps(float DeltaSeconds, const FVector& Feet);
	void HearStorm(float DeltaSeconds);
	void HearHelicopter(float DeltaSeconds);
	void HearRoute();
	void UpdateLoops(float DeltaSeconds);
	void UpdateVoices(float DeltaSeconds);
	void OnStomp(float Power);
	void OnHeroRestart();
	/** He was put somewhere else: whatever he was doing goes quiet, and nothing is made of the jump. */
	void ForgetHero();

	UAudioComponent* AddPlayer(const FString& Name);
	void SetLoop(ELoop Loop, float Volume, float Pitch = 1.f);
	/** Plays one of this kind, or nothing if there is no such file. Follow keeps it with something that moves. */
	UAudioComponent* PlayOnce(FName Kind, float Volume, float Pitch, const FVector& Place, EReach Reach, USceneComponent* Follow = nullptr);
	void PlayLater(FName Kind, float Volume, float Pitch, const FVector& Place, EReach Reach, float Delay, float InDuck = 0.f);
	/** Any one of this kind, but never the last one again while there are others. */
	USoundWave* Pick(FName Kind);
	static void SetReach(UAudioComponent* Player, EReach Reach);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAudioComponent>> LoopPlayers;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UAudioComponent>> VoicePlayers;
	FLoop Loops[LoopCount];
	TArray<FVoice> Voices;				// in the same order as VoicePlayers
	TArray<FLater> Later;
	TMap<FName, int32> LastPick;
	TSet<FName> Missing;				// already told in the log

	TWeakObjectPtr<AChaseHero> Hero;
	TWeakObjectPtr<AChaseWeather> Weather;
	TWeakObjectPtr<AChaseHelicopter> Helicopter;
	TWeakObjectPtr<AChaseRoute> Route;
	TWeakObjectPtr<USceneComponent> Bolt;		// the lightning in the sky; it is moved for every strike
	FVector BoltPlace = FVector::ZeroVector;
	bool bKnowsBolt = false;

	FVector Ear = FVector::ZeroVector;			// the camera
	float OpenAir = 0.f;						// cm of air under the camera
	bool bSheltered = false;					// something is over the camera
	float LookLeft = 0.f;						// s until the next look at both
	float Duck = 0.f;							// 1 right after a blast, then back to 0
	float Hush = 1.f;							// 0 while the screen is black

	bool bKnowsHero = false;					// the values below are from the last frame
	FVector HeroPlace = FVector::ZeroVector;
	bool bWasOnGround = true;
	bool bWasSliding = false;
	bool bWasOnRope = false;
	bool bWasHanging = false;
	bool bWasOnWall = false;
	bool bWasWet = false;						// in the river or the sea
	bool bStomped = false;						// this frame
	bool bRising = false;
	float Impact = 0.f;							// cm/s downwards just before he landed
	float FallTop = 0.f;						// the fastest of this fall
	bool bFootDown[2] = {true, true};
	float FootAge[2] = {0.f, 0.f};				// s since it last came down
	float WallStride = 0.f;						// s until the next step on a wall
	float SnapLeft = 1.f;						// s until his coat cracks again
	TWeakObjectPtr<UAudioComponent> SlidePlayer;

	FVector CopterPlace = FVector::ZeroVector;
	bool bKnowsCopter = false;
	float CopterSpeed = 0.f;					// cm/s
	float CopterAway = 0.f;						// cm/s, how fast it draws away from the camera
	float CopterDistance = 0.f;
	EChaseState LastState = EChaseState::Waiting;
	float MusicOpen = 1.f;						// 1 is clear, 0 is dull, as if from another room
};
