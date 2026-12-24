#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseDirector.generated.h"

class AChaseHelicopter;
class AChaseHero;
class AChaseRoute;
class AChaseWeather;
class UCameraComponent;

/** Films the opening, while he kneels in the rain, and the ending, once he hangs from the helicopter. The game itself never waits for it: any stomp cuts straight to the chase. */
UCLASS()
class CLAUDEGAME_API AChaseDirector : public AActor
{
	GENERATED_BODY()

public:
	AChaseDirector();

	virtual void Tick(float DeltaSeconds) override;

	/** 0 to 1: how far the black bars of a film are in. The display hides everything else while they are. */
	UFUNCTION(BlueprintPure, Category = "Chase")
	float GetBars() const { return Bars; }
	/** Black over the whole picture, 0 to 1. */
	float GetDarkness() const { return Dark; }
	/** Seconds since he caught the helicopter, or below 0. */
	float GetEndingTime() const { return bEnding ? Age : -1.f; }
	/** Seconds into the opening, or below 0. */
	float GetOpeningTime() const { return bOpening ? Age : -1.f; }

protected:
	virtual void BeginPlay() override;

private:
	void FilmOpening(float DeltaSeconds);
	void FilmEnding(float DeltaSeconds);
	/** Puts the camera at Place looking at Aim, with a little of a hand's unrest. */
	void Look(const FVector& Place, const FVector& Aim, float View, float Unrest);
	void Cut(bool bToMe, float Blend);

	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UCameraComponent> Camera;
	TWeakObjectPtr<AChaseHero> Hero;
	TWeakObjectPtr<AChaseRoute> Route;
	TWeakObjectPtr<AChaseWeather> Weather;
	float Age = 0.f;
	float Bars = 0.f;
	float Dark = 0.f;
	int32 Shot = INDEX_NONE;
	int32 Strikes = 0;							// flashes of the opening already called for
	FVector Stand = FVector::ZeroVector;		// where the camera of the last shot stays
	bool bOpening = false;
	bool bEnding = false;
	bool bOpened = false;
};
