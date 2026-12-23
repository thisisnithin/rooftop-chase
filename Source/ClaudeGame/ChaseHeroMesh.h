#pragma once

#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "ChaseHeroMesh.generated.h"

/** The hero's body. After the animation it bends his knees for a landing and turns his head, so his eyes stay ahead while his body tips. */
UCLASS()
class UChaseHeroMesh : public USkeletalMeshComponent
{
	GENERATED_BODY()

public:
	/** Extra head turn in the mesh's own space, shared over the neck and head. */
	void SetHeadTurn(const FQuat& Turn) { HeadTurn = Turn; }

	/** Sinks the hips by this many cm. The foot on the ground stays put and the knee bends to match. */
	void SetLandingDip(float Centimetres) { LandingDip = Centimetres; }

	virtual void FinalizeBoneTransform() override;

private:
	void Turn(TArray<FTransform>& Bones, const FName& Name, const FQuat& By) const;
	void ApplyDip(TArray<FTransform>& Bones) const;
	void BendLeg(TArray<FTransform>& Bones, const FName& Thigh, const FName& Calf, const FName& Foot) const;

	float LandingDip = 0.f;
	FQuat HeadTurn = FQuat::Identity;
};
