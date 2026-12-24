#include "ChaseCameraArm.h"

FVector UChaseCameraArm::BlendLocations(const FVector& DesiredArmLocation, const FVector& TraceHitLocation, bool bHitSomething, float DeltaTime)
{
	const FVector Root = PreviousArmOrigin;
	const double Full = FVector::Dist(Root, DesiredArmLocation);
	const float Clear = bHitSomething && Full > 1. ? static_cast<float>(FVector::Dist(Root, TraceHitLocation) / Full) : 1.f;
	Share = FMath::Min(Clear, FMath::FInterpTo(Share, 1.f, DeltaTime, ReturnSpeed));
	return Share > 0.999f ? DesiredArmLocation : FMath::Lerp(Root, DesiredArmLocation, Share);
}
