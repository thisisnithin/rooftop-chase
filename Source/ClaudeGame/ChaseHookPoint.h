#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ChaseHookPoint.generated.h"

/** A place the hero can throw his rope: a crane hook or a roof beam. Nothing else in the city can be hooked. */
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

protected:
	/** Length of the cable drawn from the hook up to whatever holds it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chase", meta = (ClampMin = "0", Units = "cm"))
	float CableLength = 600.f;

private:
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> Block;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> Cable;
};
