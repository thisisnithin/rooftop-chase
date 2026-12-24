#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SpringArmComponent.h"
#include "ChaseCameraArm.generated.h"

/** The boom the camera hangs on. A wall behind him still pushes the camera in at once, so it never looks through a wall, but it drifts back out instead of jumping. */
UCLASS()
class UChaseCameraArm : public USpringArmComponent
{
	GENERATED_BODY()

public:
	/** How fast the camera goes back to its full distance, as a share of what is left each second. */
	UPROPERTY(EditAnywhere, Category = "Camera", meta = (ClampMin = "0.1"))
	float ReturnSpeed = 4.f;

protected:
	virtual FVector BlendLocations(const FVector& DesiredArmLocation, const FVector& TraceHitLocation, bool bHitSomething, float DeltaTime) override;

private:
	/** How much of the boom is in use, from 0 to 1. */
	float Share = 1.f;
};
