#pragma once

#include "CoreMinimal.h"
#include "Components/DynamicMeshComponent.h"
#include "Engine/DataAsset.h"
#include "ChaseCoat.generated.h"

class UMaterialInterface;
class USkeletalMeshComponent;

/** The loose half of a coat as it was cut: a grid of points from the waist down, round the back from one front edge to the other. Made by Tools/make_hero.py. */
UCLASS(BlueprintType)
class UChaseCoatShape : public UDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat", meta = (ClampMin = "3"))
	int32 Columns = 0;
	/** Row after row, cm in the body's own space, as he stands in the reference pose. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat")
	TArray<FVector> Rest;
	/** Rows from the top that are sewn to the upper half. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat", meta = (ClampMin = "1"))
	int32 SewnRows = 2;
	/** Rows from the top whose front edges the zip holds together. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat")
	int32 ZippedRows = 11;
	/** kg for each square metre. Wet leather is about 1.2, dry cotton 0.3. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat", meta = (ClampMin = "0.05"))
	float Weight = 1.1f;
	/** cm */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat", meta = (ClampMin = "0.05"))
	float Thickness = 0.35f;
	/** How little it bends: 0 is silk, 1 is a board. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat", meta = (ClampMin = "0", ClampMax = "1"))
	float Stiffness = 0.12f;
	/** Share of the wind of his own running that reaches the coat. His body shelters it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat", meta = (ClampMin = "0", ClampMax = "1"))
	float Air = 0.10f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Coat")
	TObjectPtr<UMaterialInterface> Material;
};

/** Hangs from his waist and moves as cloth does: every point has weight, threads that hardly stretch, air that pushes it, and legs, hands and a floor that it cannot pass through. */
UCLASS()
class UChaseCoat : public UDynamicMeshComponent
{
	GENERATED_BODY()

public:
	UChaseCoat();

	/** Sews the coat to this body. */
	void Wear(USkeletalMeshComponent* InBody, UChaseCoatShape* InShape);
	/** Moves it on. Call it once a frame, after the pose is final. Wind is in cm/s. */
	void Follow(float DeltaSeconds, const FVector& Wind);
	/** The furthest any thread is stretched now, as a share of its length. For tests. */
	UFUNCTION(BlueprintCallable, Category = "Coat")
	float GetStretch() const;
	/** The deepest any point is inside him now, cm. For tests. */
	UFUNCTION(BlueprintCallable, Category = "Coat")
	float GetDepthInside() const;

private:
	struct FThread
	{
		int32 A;
		int32 B;
		float Length;
		float Give;			// m/N, 0 for a thread that does not stretch
		bool bShape = false;	// a long tie that keeps the skirt round
	};
	struct FLimb
	{
		int32 From;
		int32 To;
		float Wide;			// cm at From
		float Narrow;		// cm at To
		FVector A;
		FVector B;
		FVector WasA;
		FVector WasB;
	};
	void Reset();
	void PlacePins();
	void PlaceLimbs();
	/** Share: how much of this frame's move is done by the end of the step. Slice: how much this step does. */
	void Step(float Seconds, float Share, float Slice, const FVector& Wind);
	void Show();
	int32 Point(int32 Row, int32 Column) const { return Row * Columns + Column; }

	UPROPERTY(Transient)
	TObjectPtr<USkeletalMeshComponent> Body;
	UPROPERTY(Transient)
	TObjectPtr<UChaseCoatShape> Shape;

	int32 Columns = 0;
	int32 Rows = 0;
	int32 Hips = INDEX_NONE;
	int32 Waist = INDEX_NONE;
	FMatrix HipsBind = FMatrix::Identity;
	FMatrix WaistBind = FMatrix::Identity;
	TArray<FVector> Places;			// cm, in the world
	TArray<FVector> Before;
	TArray<FVector> Speeds;			// cm/s
	TArray<FVector> Pins;
	TArray<FVector> OldPins;
	TArray<FVector> Shell;			// where the upper skirt would hang if it moved with his hips, and which way is out
	TArray<FVector> OldShell;
	TArray<FVector> ShellOut;
	FMatrix ByHips = FMatrix::Identity;
	TArray<FVector> Normals;
	TArray<FThread> Threads;
	TArray<FLimb> Limbs;
	float PointWeight = 0.f;		// kg
	float Floor = -1.e9f;
	float Age = 0.f;
	bool bReady = false;
};
