#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseTraffic.generated.h"

class UBoxComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;
class USpotLightComponent;
class UStaticMesh;
class UTextureLightProfile;

/** One lane between two junctions, or one way across a junction. */
USTRUCT()
struct FChaseLane
{
	GENERATED_BODY()

	/** Middle of the lane, cm, in driving order. */
	UPROPERTY()
	TArray<FVector> Points;
	/** Usual speed, cm/s. */
	UPROPERTY()
	float Speed = 1100.f;
	/** Lanes that a car can go on to, and how likely each one is. */
	UPROPERTY()
	TArray<int32> Next;
	UPROPERTY()
	TArray<float> Odds;
	/** The traffic light at its end, or INDEX_NONE. */
	UPROPERTY()
	int32 Light = INDEX_NONE;

	TArray<float> Along;		// cm from the start of the lane to each point
	TArray<int32> Queue;		// the cars in it, the furthest on first
	TArray<int32> Before;		// lanes that lead into it
	float Turn = 0.f;			// degrees it bends to the right from end to end
	float Long = 0.f;
};

/** When one approach to a junction has green. Every light of a junction has the same Cycle, so they never clash. */
USTRUCT()
struct FChaseLight
{
	GENERATED_BODY()

	UPROPERTY()
	float Cycle = 60.f;			// s
	UPROPERTY()
	float Start = 0.f;
	UPROPERTY()
	float Green = 12.f;
};

USTRUCT()
struct FChaseCar
{
	GENERATED_BODY()

	UPROPERTY()
	int32 Model = 0;
	UPROPERTY()
	int32 Lane = 0;
	/** Cm along the lane, at the middle of the car. */
	UPROPERTY()
	float At = 0.f;
	/** Which paint, counted in M_CarPaint. */
	UPROPERTY()
	float Paint = 0.f;

	float Speed = 0.f;			// cm/s
	float Haste = 1.f;			// how fast this driver likes to go, against the others
	float Braking = 0.f;		// 0 to 1, eased, for the lamps
	float Rolled = 0.f;			// cm driven, for the wheels
	int32 Last = INDEX_NONE;	// the lane it came from
	int32 Choice = 0;			// which of Next it will take
	int32 Copy = 0;				// its number among the copies of its model
	bool bTeleported = false;
	FTransform Place;
};

USTRUCT()
struct FChaseCarModel
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UStaticMesh> Mesh;
	/** Windows and lamp covers: what you see through. Only drawn near the camera. */
	UPROPERTY()
	TObjectPtr<UStaticMesh> Glass;
	/** The left lamps, cm from the middle of the car. The right ones are the same with Y turned round. */
	UPROPERTY()
	FVector HeadLamp = FVector::ZeroVector;
	UPROPERTY()
	FVector TailLamp = FVector::ZeroVector;
	/** Half of its length and width, and its height. */
	UPROPERTY()
	FVector Size = FVector(230.0, 91.0, 145.0);
	/** Cm from the middle to the axles. */
	UPROPERTY()
	float Axle = 135.f;
	/** Height of the bonnet, or 0 for a vehicle that is one tall box. */
	UPROPERTY()
	float Bonnet = 0.f;

	TArray<FTransform> Places;
	TArray<float> Data;
};

/**
 * The cars on the streets. Every driver keeps a distance to the car ahead, stops at red, does not block a junction and brakes for the hero.
 * Every lamp glows; the cars nearest the camera also throw real light from theirs, and the ones nearest the hero are solid. Filled by build_city.py.
 */
UCLASS()
class AChaseTraffic : public AActor
{
	GENERATED_BODY()

public:
	AChaseTraffic();
	virtual void Tick(float DeltaSeconds) override;

	UFUNCTION(BlueprintCallable, Category = "Traffic")
	int32 AddModel(UStaticMesh* Mesh, UStaticMesh* Glass, FVector HeadLamp, FVector TailLamp, FVector Size, float Axle, float Bonnet);
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	int32 AddLane(const TArray<FVector>& Points, float Speed, const TArray<int32>& Next, const TArray<float>& Odds, int32 Light);
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	int32 AddLight(float Cycle, float Start, float Green);
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	void AddCar(int32 Model, int32 Lane, float At, float Paint);
	/** For the test: how many cars overlap another one, how many stand still, and how many there are. */
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	FVector CountTrouble() const;

protected:
	virtual void BeginPlay() override;

private:
	void Drive(float DeltaSeconds);
	/** How fast this car may speed up now, cm/s2. */
	float GetPush(const FChaseCar& Car, int32 Index, const FVector& HeroFeet, bool bHero) const;
	void ChooseNext(FChaseCar& Car);
	void EnterLane(int32 Index, int32 Lane, float At);
	void PlaceCars();
	void PlaceLights();
	void PlaceSolids();
	bool IsGreen(int32 Light, float& SecondsSinceRed) const;
	FVector PointAt(const FChaseCar& Car, float At) const;
	static FVector PointOn(const FChaseLane& Lane, float Distance);

	UPROPERTY()
	TArray<FChaseCarModel> Models;
	UPROPERTY()
	TArray<FChaseLane> Lanes;
	UPROPERTY()
	TArray<FChaseLight> Lights;
	UPROPERTY()
	TArray<FChaseCar> Cars;
	/** One dipped headlight where its beam is brightest, candela. Real ones reach about 18000; every light of this night is set a few times below its real strength. */
	UPROPERTY(EditAnywhere, Category = "Traffic")
	float HeadBrightness = 3400.f;
	/** Brightness of the pair of tail lights, candela. */
	UPROPERTY(EditAnywhere, Category = "Traffic")
	float TailBrightness = 45.f;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Copies;		// bodies, one for each model
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Windows;		// their glass, in the same order
	UPROPERTY(Transient)
	TArray<TObjectPtr<USpotLightComponent>> HeadLights;		// two for each lit car
	/** How a dipped headlight spreads its light: the sharp cut-off, the rise towards the kerb. All headlights share it. */
	UPROPERTY(Transient)
	TObjectPtr<UTextureLightProfile> Beam;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UPointLightComponent>> TailLights;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UBoxComponent>> Solids;				// body and cabin for each car near the hero
	TArray<int32> Lit;			// the car each set of lights is on, or INDEX_NONE
	TArray<int32> Hard;			// the car each pair of boxes is on
	TArray<int32> Entries;		// lanes that no other lane leads to: cars come in here
	TArray<float> Pushes;
};
