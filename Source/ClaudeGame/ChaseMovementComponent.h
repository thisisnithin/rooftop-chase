#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "ChaseMovementComponent.generated.h"

class UChaseMoveTuning;

UENUM(BlueprintType)
enum class EChaseMove : uint8
{
	None,
	WallRun,
	WallClimb,
	Grapple
};

DECLARE_MULTICAST_DELEGATE_OneParam(FOnStompLaunch, float /*Charge 0-1*/);

/** The hero's moves: sprint build-up, jump, stomp launch, wall-run, wall-climb and grapple. */
UCLASS()
class CLAUDEGAME_API UChaseMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()

public:
	UChaseMovementComponent();

	void ApplyTuning(const UChaseMoveTuning* InTuning);

	// Requests from the player
	void PressJump();
	void ReleaseJump();
	void SetSprinting(bool bSprint) { bSprintHeld = bSprint; }
	void PressLaunch();
	/** LaunchDirection is flat and normalised. */
	void ReleaseLaunch(const FVector& LaunchDirection);
	void StompLaunch(float Charge, const FVector& LaunchDirection);
	void StartGrapple(const FVector& InAnchor);
	void StopGrapple();
	void ResetMoves();

	// State for the camera, animation and HUD
	EChaseMove GetChaseMove() const { return MovementMode == MOVE_Custom ? static_cast<EChaseMove>(CustomMovementMode) : EChaseMove::None; }
	bool IsGrappling() const { return GetChaseMove() == EChaseMove::Grapple; }
	bool IsCharging() const { return bLaunchHeld && IsMovingOnGround(); }
	float GetCharge() const { return Charge; }
	const FVector& GetAnchor() const { return Anchor; }
	const FVector& GetWallNormal() const { return WallNormal; }
	bool IsWallRunning() const { return GetChaseMove() == EChaseMove::WallRun; }
	/** Share of the wall-run still left, 1 to 0. */
	float GetWallGripLeft() const;
	/** He landed fast with no direction held and is sliding to a stop. */
	bool IsLandSliding() const { return SlideBrake > 0.f; }
	/** Where he is on the swing: -1 far behind the hook, 0 under it, 1 far in front. */
	float GetSwingPhase() const;

	FOnStompLaunch OnStompLaunch;

	// UCharacterMovementComponent
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual float GetMaxSpeed() const override;
	virtual float GetMaxAcceleration() const override;
	virtual float GetGravityZ() const override;
	virtual bool IsFalling() const override;
	virtual FVector NewFallVelocity(const FVector& InitialVelocity, const FVector& Gravity, float DeltaTime) const override;
	virtual void UpdateCharacterStateBeforeMovement(float DeltaSeconds) override;
	virtual void PhysCustom(float DeltaTime, int32 Iterations) override;
	virtual void ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations) override;
	virtual void ApplyVelocityBraking(float DeltaTime, float Friction, float BrakingDeceleration) override;
	virtual bool CanWalkOffLedges() const override;
	virtual FRotator ComputeOrientToMovementRotation(const FRotator& CurrentRotation, float DeltaTime, FRotator& DeltaRotation) const override;

private:
	void BeginJump();
	void TryStartWallMove(float DeltaSeconds);
	void UpdateRunSpeed(float DeltaTime);
	bool IsSpentWall(const FVector& Normal) const { return bWallSpent && FVector::DotProduct(Normal, SpentWallNormal) > 0.9f; }
	void SpendWall();
	bool FindWall(const FVector& Direction, float Reach, FHitResult& OutHit) const;
	bool IsClearOfGround() const;
	void LeaveWall(const FVector& NewVelocity);
	void StepWallRun(float DeltaTime);
	void StepWallClimb(float DeltaTime);
	void StepGrapple(float DeltaTime);
	void MoveAndSlide(float DeltaTime, bool bLandOnFloor);

	UPROPERTY(Transient)
	TObjectPtr<const UChaseMoveTuning> Tuning;

	float RunSpeed = 0.f;
	float Charge = 0.f;
	float CoyoteLeft = 0.f;
	float JumpBufferLeft = 0.f;
	float WallTimeLeft = 0.f;
	float ClimbStartSpeed = 0.f;
	float WallCooldown = 0.f;
	float WallLetGo = 0.f;
	float RopeLength = 0.f;
	float ShortestRope = 0.f;
	FVector SwingForward = FVector::ForwardVector;
	FVector SpentWallNormal = FVector::ZeroVector;
	FVector Anchor = FVector::ZeroVector;
	FVector WallNormal = FVector::ZeroVector;
	bool bLaunchHeld = false;
	bool bJumpRising = false;
	bool bWallSpent = false;
	bool bSprintHeld = false;
	bool bStompRising = false;

	/** How hard to brake so a landing slide ends in good time, and short of any edge. */
	float GetSlideBrake() const;
	/** Slows the last stretch of a fall when he is about to run on. Speeds are cm/s downwards. */
	float EaseIntoRun(float Fall, float DeltaTime) const;
	float SlideBrake = 0.f;			// cm/s per second; above 0 he is sliding out of a landing with no direction held
};
