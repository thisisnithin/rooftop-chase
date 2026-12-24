#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseTraffic.generated.h"

class UInstancedStaticMeshComponent;
class UPointLightComponent;
class USpotLightComponent;
class UStaticMesh;

/** One lane of road. All its cars go at the same pace and slow down together, so they never meet. */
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
	/** Where this lane is in its slowing down and speeding up, radians. */
	UPROPERTY()
	float Phase = 0.f;

	/** How much it slows down and speeds up, as a share of the usual speed. */
	UPROPERTY()
	float Sway = 0.7f;

	TArray<float> Along;		// cm from the start of the lane to each point
};

USTRUCT()
struct FChaseCar
{
	GENERATED_BODY()

	UPROPERTY()
	int32 Model = 0;
	UPROPERTY()
	int32 Lane = 0;
	/** Cm along the lane when the game starts. */
	UPROPERTY()
	float Start = 0.f;
	/** Which paint, counted in M_CarPaint. */
	UPROPERTY()
	float Paint = 0.f;
	/** 0 none, 1 left, 2 right. */
	UPROPERTY()
	float Signal = 0.f;

	int32 Point = 0;			// the lane point it passed last
	int32 Copy = 0;				// its number among the copies of its model
	FTransform Place;
};

USTRUCT()
struct FChaseCarModel
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UStaticMesh> Mesh;
	/** The left lamps, cm from the middle of the car. The right ones are the same with Y turned round. */
	UPROPERTY()
	FVector HeadLamp = FVector::ZeroVector;
	UPROPERTY()
	FVector TailLamp = FVector::ZeroVector;

	TArray<FTransform> Places;
};

/** The cars on the streets. Every lamp glows; the cars nearest the camera also throw real light from theirs. Filled by build_city.py. */
UCLASS()
class AChaseTraffic : public AActor
{
	GENERATED_BODY()

public:
	AChaseTraffic();
	virtual void Tick(float DeltaSeconds) override;

	/** A model with no head lamp gives no light: a person on the pavement. */
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	int32 AddModel(UStaticMesh* Mesh, FVector HeadLamp, FVector TailLamp);
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	int32 AddLane(const TArray<FVector>& Points, float Speed, float Phase, float Sway = 0.7f);
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	void AddCar(int32 Model, int32 Lane, float Start, float Paint, float Signal);

protected:
	virtual void BeginPlay() override;

private:
	void PlaceCars();
	void PlaceLights();
	static FVector PointOn(const FChaseLane& Lane, float Distance, int32& Point);

	UPROPERTY()
	TArray<FChaseCarModel> Models;
	UPROPERTY()
	TArray<FChaseLane> Lanes;
	UPROPERTY()
	TArray<FChaseCar> Cars;
	/** Brightness of one headlight, candela. */
	UPROPERTY(EditAnywhere, Category = "Traffic")
	float HeadBrightness = 1500.f;
	/** Brightness of the pair of tail lights, candela. */
	UPROPERTY(EditAnywhere, Category = "Traffic")
	float TailBrightness = 45.f;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Copies;
	UPROPERTY(Transient)
	TArray<TObjectPtr<USpotLightComponent>> HeadLights;		// two for each lit car
	UPROPERTY(Transient)
	TArray<TObjectPtr<UPointLightComponent>> TailLights;
	TArray<int32> Lit;			// the car each set of lights is on, or INDEX_NONE
};
