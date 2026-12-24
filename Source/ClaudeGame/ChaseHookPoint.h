#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseHookPoint.generated.h"

class UPointLightComponent;

/** A place the hero can throw his rope: a crane's lifting beam or a rail under a sky garden. Nothing else in the city can be hooked. */
UCLASS()
class CLAUDEGAME_API AChaseHookPoint : public AActor
{
	GENERATED_BODY()

public:
	AChaseHookPoint();

	virtual void OnConstruction(const FTransform& Transform) override;
	FVector GetAnchor() const { return GetActorLocation(); }
	/** Lit while the hero can grab it. */
	void SetLit(bool bLit);
	/** In the city the catch hangs from a building: only its lamp is drawn here, bulb Size metres wide and Up cm above the catch. */
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void MakeLamp(float Size, float Up, UMaterialInterface* Glow);

protected:
	/** Length of the cable drawn from the hook up to whatever holds it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase", meta = (ClampMin = "0", Units = "cm"))
	float CableLength = 600.f;

private:
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> Block;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> Cable;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UPointLightComponent> Lamp;
	UPROPERTY()
	float BulbSize = 1.1f;		// metres
};
