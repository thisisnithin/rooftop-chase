#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseRoute.generated.h"

class AChaseHelicopter;
class AChaseHero;
class USplineComponent;

UENUM(BlueprintType)
enum class EChaseState : uint8
{
	/** He is kneeling and the helicopter hangs in the air ahead of him. */
	Waiting,
	Chasing,
	/** Fell or lost them: the screen goes dark and he is put back at the last checkpoint. */
	Failed,
	/** They got away. He can run on as long as he likes, or try again. */
	Lost,
	Caught
};

/** A short line of help shown on one stretch of the route. */
USTRUCT(BlueprintType)
struct FChaseHint
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase", meta = (Units = "cm"))
	float From = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase", meta = (Units = "cm"))
	float To = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase")
	FString Text;
};

/** A stretch where the helicopter climbs and slows down, so a good leap can catch it early. Measured by where he is. */
USTRUCT(BlueprintType)
struct FChaseChance
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase", meta = (Units = "cm"))
	float From = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase", meta = (Units = "cm"))
	float To = 0.f;
};

/** The chase itself: the line over the roofs, how the helicopter flies along it, checkpoints, losing and catching. */
UCLASS()
class CLAUDEGAME_API AChaseRoute : public AActor
{
	GENERATED_BODY()

public:
	AChaseRoute();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void Tick(float DeltaSeconds) override;

	UFUNCTION(BlueprintPure, Category = "Chase")
	EChaseState GetState() const { return State; }
	/** How far ahead the helicopter is along the route, cm. */
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetGap() const { return FlownDistance - HeroDistance; }
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetHeroDistance() const { return HeroDistance; }
	/** 1 is right behind them, 0 is about to lose them. */
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetCloseness() const { return FMath::Clamp(1.f - GetGap() / LoseGap, 0.f, 1.f); }
	/** Seconds until they get away, or -1 while he is keeping up. */
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetSecondsToLose() const;
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetRunTime() const { return RunTime; }
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetBestTime() const { return BestTime; }
	UFUNCTION(BlueprintPure, Category = "Chase")
	int32 GetCheckpoint() const { return Checkpoint; }
	UFUNCTION(BlueprintPure, Category = "Chase")
	int32 GetFails() const { return Fails; }
	/** The helicopter is moving to cross the path of his leap. */
	UFUNCTION(BlueprintPure, Category = "Chase")
	bool IsMeeting() const { return bMeeting; }
	/** Seconds until his hand and the bar come together. */
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetMeetTime() const { return MeetTime; }
	/** 0 clear, 1 black. */
	float GetDarkness() const;
	/** Seconds since they got away. */
	float GetLostTime() const { return FailAge; }
	const FString& GetHint() const;
	const FString& GetFailText() const { return FailText; }
	const AChaseHelicopter* GetHelicopter() const { return Helicopter; }

protected:
	virtual void BeginPlay() override;

	// --- Layout ---
	/** World points along the middle of the roofs, in order. The last one is where the helicopter hovers. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Route")
	TArray<FVector> Points;
	/** Where he is put back after a fall. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Route")
	TArray<FTransform> Checkpoints;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Route")
	TArray<FChaseHint> Hints;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Route")
	TArray<FChaseChance> Chances;
	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Route")
	TObjectPtr<AChaseHelicopter> Helicopter;
	/** Standing lower than this is the street: the chase is lost and he goes back. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Route", meta = (Units = "cm"))
	float StreetHeight = 400.f;

	// --- How it flies ---
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm"))
	float FlyHeight = 2200.f;
	/** How far ahead it likes to be at the start and at the end of the route. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm"))
	float GapAtStart = 11000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm"))
	float GapAtEnd = 6500.f;
	/** Its speed when it is exactly as far ahead as it likes. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm/s"))
	float CruiseSpeed = 2300.f;
	/** Rubber-banding: how many cm/s it speeds up for each cm he is too close, and slows down for each cm he is too far. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", ClampMax = "2"))
	float RubberBand = 0.35f;
	/** It never flies slower than this, so standing still always loses them. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm/s"))
	float SlowestSpeed = 1400.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm/s"))
	float FastestSpeed = 4600.f;

	/** On a chance it climbs this much higher, slows into this range and lets him this close. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm"))
	float ChanceRise = 2800.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm/s"))
	float ChanceSlowest = 500.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm/s"))
	float ChanceFastest = 2800.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm/s"))
	float ChanceCruise = 1200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm"))
	float ChanceGap = 7000.f;
	/** Aim assist: how far it moves out of its way, in any direction, to cross the path of his leap. A leap further off than this misses. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Helicopter", meta = (ClampMin = "0", Units = "cm"))
	float MeetShift = 2500.f;

	// --- Losing and catching ---
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rules", meta = (ClampMin = "100", Units = "cm"))
	float LoseGap = 22000.f;
	/** How long they may be further off than that. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rules", meta = (ClampMin = "0", Units = "s"))
	float LoseTime = 3.f;
	/** How long it hovers past the last roof once he is on that roof. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rules", meta = (ClampMin = "1", Units = "s"))
	float HoverTime = 20.f;
	/** How near his hand must come to the bar. Keep it small: his own leap has to bring him there. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rules", meta = (ClampMin = "50", Units = "cm"))
	float GrabReach = 300.f;
	/** The grab button counts from this long before they come together. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rules", meta = (ClampMin = "0", Units = "s"))
	float GrabWindow = 1.2f;

private:
	void StartOver();
	/** The restart button after they got away: back to the last checkpoint. False if there is nothing to go back to. */
	bool TryAgain();
	void ReturnToCheckpoint();
	void LoseThem();
	void TrackHero();
	void FlyHelicopter(float DeltaSeconds, bool bSnap);
	/** Works out where his leap comes closest to the helicopter, and when. */
	void PlanMeeting();
	void MoveToMeet(float DeltaSeconds);
	void OfferGrab();
	/** How far along the route it gets in Seconds, braking into the hover at the end. */
	float GetDistanceAfter(float Seconds) const;
	/** Where it would be after Seconds if it did not go out of its way. */
	FVector GetFlightPlace(float Seconds) const;
	bool IsChance() const;
	float GetWantedGap() const;
	bool IsHovering() const;

	UPROPERTY(VisibleAnywhere, Category = "Route")
	TObjectPtr<USplineComponent> Path;
	TWeakObjectPtr<AChaseHero> Hero;
	TArray<float> CheckpointDistances;
	EChaseState State = EChaseState::Waiting;
	FString FailText;
	float RouteLength = 0.f;
	float FlownDistance = 0.f;		// helicopter's place along the route, cm
	float FlySpeed = 0.f;
	float HeroDistance = 0.f;		// his place along the route, cm
	float TooFarTime = 0.f;
	float HoverLeft = 0.f;
	float CaughtAge = 0.f;			// s since he caught hold
	bool bOpenAir = false;			// caught past the last roof, where nothing stands in the way
	float FailAge = 0.f;
	float LightAge = 1000.f;		// seconds since he was put back
	float RunTime = 0.f;
	float BestTime = 0.f;
	FVector ExitVelocity = FVector::ZeroVector;
	FVector LastVelocity = FVector::ZeroVector;		// what it really did last frame, cm/s
	FVector Shift = FVector::ZeroVector;			// how far it is out of its way, to meet him
	FVector ShiftSpeed = FVector::ZeroVector;
	FVector MeetGoal = FVector::ZeroVector;
	TWeakObjectPtr<USceneComponent> MeetBar;
	float MeetTime = 0.f;
	float Rise = 0.f;				// extra height on a chance, cm
	bool bMeeting = false;
	int32 Checkpoint = INDEX_NONE;
	int32 Fails = 0;
};
