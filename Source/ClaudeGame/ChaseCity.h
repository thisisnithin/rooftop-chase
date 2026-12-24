#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Tasks/Task.h"
#include "ChaseCity.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

/** One building: the plain model seen from afar, and what is needed to put its real front together. */
USTRUCT()
struct FChaseHouse
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Plain;
	UPROPERTY()
	FTransform Place;
	/** Which of the five kinds of front. */
	UPROPERTY()
	int32 Style = 0;
	/** 0 to 1; decides which rooms are lit and what is in them. */
	UPROPERTY()
	float Seed = 0.f;
	/** People live here, instead of working. */
	UPROPERTY()
	bool bHome = false;
	/** M: bottom of the lowest floor, and height of one. */
	UPROPERTY()
	float Base = 0.f;
	UPROPERTY()
	float Floor = 3.6f;
	UPROPERTY()
	int32 Floors = 1;
	/** How deep the front is, against the pieces as they were made. */
	UPROPERTY()
	float Thin = 1.f;
	/** For every side: from x, y, to x, y in m, windows, and the number of its first window. */
	UPROPERTY()
	TArray<float> Sides;
};

/**
 * Every building of the city. The ones near the camera get real window frames, glass and furnished rooms with their lights on or off,
 * put together from repeated pieces while he runs; the rest show a flat copy of the same rooms. Filled by build_city.py.
 */
UCLASS()
class AChaseCity : public AActor
{
	GENERATED_BODY()

public:
	AChaseCity();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Why) override;

	UFUNCTION(BlueprintCallable, Category = "City")
	void AddHouse(UStaticMeshComponent* Plain, const FTransform& Place, int32 Style, float Seed, bool bHome, float Base, float Floor, int32 Floors, float Thin, const TArray<float>& Sides);
	/** For the test: how many buildings have their real front on now, and how many pieces that takes. */
	UFUNCTION(BlueprintCallable, Category = "City")
	FVector CountFronts() const;

	/** One window bay for each kind of front. */
	UPROPERTY(EditAnywhere, Category = "City")
	TArray<TObjectPtr<UStaticMesh>> Bays;
	/** Offices are 0 to 4, homes 5 to 7. */
	UPROPERTY(EditAnywhere, Category = "City")
	TArray<TObjectPtr<UStaticMesh>> Rooms;
	UPROPERTY(EditAnywhere, Category = "City")
	TObjectPtr<UStaticMesh> Blind;
	UPROPERTY(EditAnywhere, Category = "City")
	TObjectPtr<UStaticMesh> Pane;
	/** Draws nothing. Put on the flat front while the real one is there. */
	UPROPERTY(EditAnywhere, Category = "City")
	TObjectPtr<UMaterialInterface> Nothing;
	/** Cm from the camera within which a building gets its real front. */
	UPROPERTY(EditAnywhere, Category = "City", meta = (ClampMin = "1000"))
	float FrontReach = 40000.f;

private:
	struct FPiece
	{
		TArray<FTransform> Places;
		TArray<float> Look;
	};
	/** Bays, Rooms in order, Blind, Pane. */
	using FFront = TArray<FPiece>;
	struct FLive
	{
		int32 House = 0;
		UE::Tasks::TTask<FFront> Work;
		TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Parts;
		int32 Pieces = 0;
		int32 Next = 0;			// kinds of piece already put up
		bool bShown = false;
	};
	static FFront Plan(const FChaseHouse& House, int32 RoomKinds, double Inward);
	void Show(FLive& Live, bool bAll);
	void Hide(FLive& Live);
	float GetAway(int32 House, const FVector& Eye) const;

	UPROPERTY()
	TArray<FChaseHouse> Houses;
	TArray<FBox> Bounds;
	TArray<FLive> Lives;
};
