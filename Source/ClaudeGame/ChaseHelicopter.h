#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseHelicopter.generated.h"

class UMaterialInterface;
class UPointLightComponent;
class USpotLightComponent;

/** The helicopter. Without a HullMesh it shows a stand-in made of plain shapes. A searchlight follows the player. The route tells it where to be; it banks, tips its nose and spins its rotors by itself. */
UCLASS()
class CLAUDEGAME_API AChaseHelicopter : public AActor
{
	GENERATED_BODY()

public:
	AChaseHelicopter();

	virtual void OnConstruction(const FTransform& Transform) override;

	/** Moves it to Location at Velocity (cm/s), nose turning towards Heading. bSnap skips the easing, for restarts. */
	void Fly(const FVector& Location, const FVector& Velocity, const FVector& Heading, float DeltaSeconds, bool bSnap);
	/** The landing bar on the side of From. */
	USceneComponent* GetGrabBar(const FVector& From) const;
	/** Someone has just caught hold of Bar: it rolls towards them and steadies. */
	void TakeWeight(const USceneComponent* Bar);

protected:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase")
	TObjectPtr<UMaterialInterface> BodyMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase")
	TObjectPtr<UMaterialInterface> DarkMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase")
	TObjectPtr<UStaticMesh> HullMesh;
	/** Windows and lamp glass, apart from the hull because see-through surfaces cannot be Nanite. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase")
	TObjectPtr<UStaticMesh> GlazingMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase")
	TObjectPtr<UStaticMesh> RotorMesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase")
	TObjectPtr<UStaticMesh> TailRotorMesh;

private:
	UStaticMeshComponent* AddPart(const TCHAR* Name, UStaticMesh* Mesh, USceneComponent* Parent, const FVector& Place, const FRotator& Turn, const FVector& Metres);

	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<USceneComponent> Hull;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<USceneComponent> MainRotor;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<USceneComponent> TailRotor;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<USceneComponent> GrabBarRight;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<USceneComponent> GrabBarLeft;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TArray<TObjectPtr<UStaticMeshComponent>> BodyParts;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TArray<TObjectPtr<UStaticMeshComponent>> DarkParts;

	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> Model;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> GlazingModel;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> RotorModel;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> TailRotorModel;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<USpotLightComponent> Beam;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UPointLightComponent> Tail;
	/** The lit instruments, and the small lamp in the cabin roof. */
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UPointLightComponent> Dash;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UPointLightComponent> Cabin;

	FRotator Lean = FRotator::ZeroRotator;
	float Sway = 0.f;			// degrees of roll from his weight
	float SwaySpeed = 0.f;
	float WeightSide = 0.f;		// which side he hangs from: 1 right, -1 left, 0 nobody
};