#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseWeather.generated.h"

class ADirectionalLight;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UMaterialParameterCollection;
class UStaticMesh;
class UStaticMeshComponent;
class UTexture2D;

/**
 * The storm. Keeps the rain around the camera, knows what the rain lands on, remembers his last footsteps so
 * the puddles can ripple under them, and throws lightning. The materials read all of it from one parameter collection.
 */
UCLASS()
class AChaseWeather : public AActor
{
	GENERATED_BODY()

public:
	AChaseWeather();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** A foot, or all of him, meets the wet roof. Power 1 is one running step. */
	void Disturb(const FVector& Location, float Power);
	/** A foot comes down in the water: plays the simulated splash there, pointing along Way. Power 1 is a full-speed running step. */
	void Splash(const FVector& Location, const FVector& Way, float Power);
	/** One foot slides through the water with its toes ahead, from From to Toes. Call it every frame of the slide. Power 1 is fast. */
	void Slide(int32 Foot, const FVector& From, const FVector& Toes, float Power);
	/** The stomp: clears the water from the roof around Location and sends it out as a wave. Power 1 is a full charge. */
	void Blast(const FVector& Location, float Power);
	/** Two boots and a man's weight coming down: pushes a low ring of water out from them. Power 1 is the hardest landing he runs out of. */
	void Land(const FVector& Location, float Power);
	UMaterialInterface* GetSprayMaterial() const { return SprayMaterial; }
	/** Lightning now, seen or felt from this side, in degrees round the compass. */
	void Strike(float Yaw) { NextFlash = 0.f; AskedYaw = Yaw; }
	/** The gust blowing now: 0 is the steady wind, 1 is the strongest. Rain, leaves and umbrellas all read this. */
	float GetGust() const { return Gust; }
	/** The wind blowing now, cm/s. */
	FVector GetWind() const { return Wind * (1.f + (GustForce - 1.f) * Gust); }
	/** How deep the water stands here, cm. Whatever splashes up is taken from this. */
	static float GetDepth(const FVector& Location);
	/** How much water stands here: 0 is only damp, 1 is a full puddle. The same sum as in M_WetRoof, so what he splashes is what you see. */
	static float GetWater(const FVector& Location);

	/** Shared numbers for the materials. Made by make_city_materials.py. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UMaterialParameterCollection> Shared;
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UStaticMesh> RainMesh;
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UMaterialInterface> RainMaterial;
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UMaterialInterface> FarRainMaterial;
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UStaticMesh> SplashMesh;
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UMaterialInterface> SplashMaterial;
	/** The water that flies up from his feet. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UMaterialInterface> SprayMaterial;
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<ADirectionalLight> Lightning;
	/** The bolt seen in the sky, modelled at full size with its foot at 0. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UStaticMesh> BoltMesh;
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UMaterialInterface> BoltMaterial;
	/** The water around one running step, simulated by Tools/splash_sim.py: one mesh for each 1/60 s from the moment the foot lands. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	TArray<TObjectPtr<UStaticMesh>> StepWater;
	/** The same for the wave that a stomp drives outwards. Simulated at a third of its size in the game. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	TArray<TObjectPtr<UStaticMesh>> StompWater;
	/** Broken concrete that his stomp knocks loose, 1 m across. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	TObjectPtr<UStaticMesh> ChunkMesh;
	/** Brightness of a full flash, lux. */
	UPROPERTY(EditAnywhere, Category = "Weather", meta = (ClampMin = "0"))
	float FlashBrightness = 6.f;
	/** Shortest and longest wait between flashes, seconds. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	FVector2D FlashWait = FVector2D(9.0, 24.0);
	/** Shortest and longest calm between two gusts, s. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	FVector2D GustWait = FVector2D(5.0, 13.0);
	/** How long a gust holds, s. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	FVector2D GustHold = FVector2D(1.4, 3.6);
	/** Steady wind, cm/s. A full gust is GustForce times as strong. */
	UPROPERTY(EditAnywhere, Category = "Weather")
	FVector Wind = FVector(430.0, -280.0, 0.0);
	UPROPERTY(EditAnywhere, Category = "Weather", meta = (ClampMin = "1"))
	float GustForce = 4.5f;

private:
	void StartCover();
	/** Keeps a map of how high the topmost surface is around the camera, so rain stops at roofs and bursts on whatever it meets. */
	void UpdateCover();
	/** A ring of water driven outwards, Size times the simulated one, or smaller where there is too little water for that. */
	void Wave(const FVector& Location, float Size);
	void PlayWater(int32 Slot, const FVector& Location, float Yaw, float Size);
	void UpdateWater(float DeltaSeconds);
	void UpdateLightning(float DeltaSeconds);
	void UpdateWind(float DeltaSeconds);

	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UStaticMeshComponent> Rain;
	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UStaticMeshComponent> FarRain;
	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UStaticMeshComponent> Splashes;
	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TObjectPtr<UStaticMeshComponent> Bolt;
	/** Simulated water in flight. The first two are for stomps, the rest for steps. Each shows the simulated frame for its age. */
	UPROPERTY(VisibleAnywhere, Category = "Weather")
	TArray<TObjectPtr<UStaticMeshComponent>> Waters;
	TArray<float> WaterAges;
	int32 NextSplash = 0;
	int32 NextStomp = 0;
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Cover;
	TArray<float> CoverHeights;			// cm
	TArray<FIntPoint> CoverOwners;		// which cell of the world each point of the map shows now
	TArray<FIntPoint> CoverOrder;		// steps from the middle, the nearest first
	bool bCoverReady = false;

	FVector Eye = FVector::ZeroVector;
	FVector EyeSpeed = FVector::ZeroVector;
	bool bHasEye = false;
	int32 NextStep = 0;
	float FlashAge = 100.f;
	TOptional<float> AskedYaw;
	float FlashPower = 0.f;
	float NextFlash = 6.f;
	float Gust = 0.f;
	float GustGoal = 0.f;
	float GustLeft = 4.f;
	FVector RainGone = FVector::ZeroVector;
};
