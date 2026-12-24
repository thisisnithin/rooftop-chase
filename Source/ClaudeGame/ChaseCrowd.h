#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseCrowd.generated.h"

class AChaseWeather;
class UAnimSequence;
class UInstancedStaticMeshComponent;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMesh;

/** Somebody who can be on the pavement, and the walk made for them. */
USTRUCT()
struct FChaseWalkerModel
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<USkeletalMesh> Mesh;
	UPROPERTY()
	TObjectPtr<UAnimSequence> Walk;
	/** Cm the walk covers in one loop, so feet do not slide. */
	UPROPERTY()
	float Stride = 150.f;
};

USTRUCT()
struct FChaseWalker
{
	GENERATED_BODY()

	UPROPERTY()
	int32 Model = 0;
	UPROPERTY()
	FVector From = FVector::ZeroVector;
	UPROPERTY()
	FVector To = FVector::ZeroVector;
	/** Cm along the way there and back when the game starts. */
	UPROPERTY()
	float Start = 0.f;
	/** How fast, against the walk as it was made. */
	UPROPERTY()
	float Pace = 1.f;
	/** Which umbrella, counted in M_Umbrella. Below 0 for none. */
	UPROPERTY()
	float Umbrella = 0.f;

	int32 Copy = INDEX_NONE;
};

/** People walking up and down the pavements under umbrellas. Filled by build_city.py. */
UCLASS()
class AChaseCrowd : public AActor
{
	GENERATED_BODY()

public:
	AChaseCrowd();
	virtual void Tick(float DeltaSeconds) override;

	UFUNCTION(BlueprintCallable, Category = "Crowd")
	int32 AddModel(USkeletalMesh* Mesh, UAnimSequence* Walk, float Stride);
	UFUNCTION(BlueprintCallable, Category = "Crowd")
	void AddWalker(int32 Model, FVector From, FVector To, float Start, float Pace, float Umbrella);

	UPROPERTY(EditAnywhere, Category = "Crowd")
	TObjectPtr<UStaticMesh> UmbrellaMesh;
	/** Where the handle runs through the fist, seen from the hand bone, cm. */
	UPROPERTY(EditAnywhere, Category = "Crowd")
	FVector Grip = FVector::ZeroVector;

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY()
	TArray<FChaseWalkerModel> Models;
	UPROPERTY()
	TArray<FChaseWalker> Walkers;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USkeletalMeshComponent>> Bodies;
	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> Umbrellas;
	UPROPERTY(Transient)
	TObjectPtr<AChaseWeather> Weather;
	TArray<FTransform> Held;
};
