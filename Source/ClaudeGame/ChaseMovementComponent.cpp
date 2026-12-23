#include "ChaseMovementComponent.h"
#include "ChaseMoveTuning.h"
#include "ClaudeGame.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"

namespace
{
	constexpr float WallKeepExtra = 80.f;		// cm past the catch distance before he loses the wall
	constexpr float WallMaxTilt = 0.2f;			// walls may lean this much (normal Z)
	constexpr float HeadOnDot = 0.72f;			// steeper than this into a wall means climb, not run
	constexpr float WallStick = 900.f;			// cm/s pull that brings him to the wall and keeps him there
	constexpr float StompRiseWallSpeed = 900.f;	// a stomp launch is not caught by side walls until it slows to this
	constexpr float WallRegrabDelay = 0.3f;
	constexpr float MinWallRunEntry = 250.f;
	constexpr float WallClearance = 35.f;		// no wall moves this close to the ground
	constexpr float MaxStep = 1.f / 120.f;		// fixed upper step keeps custom moves the same at any frame rate
	constexpr float MinRope = 350.f;
	constexpr float LandSlideTime = 0.4f;		// seconds to slide to a stop when he lands fast with no direction held
	constexpr float LandSlideMinSpeed = 300.f;	// cm/s
	constexpr float LandEdgeGap = 60.f;			// cm; he stops at least this far from an edge, so both wide feet are on the roof
	constexpr float WallLetGoGrace = 0.2f;		// forward may be let go this long without dropping off the wall
}

UChaseMovementComponent::UChaseMovementComponent()
{
	bOrientRotationToMovement = true;
	RotationRate = FRotator(0.f, 900.f, 0.f);
	GroundFriction = 6.f;
	BrakingDecelerationWalking = 5000.f;
	BrakingDecelerationFalling = 0.f;
	FallingLateralFriction = 0.f;
	AirControlBoostMultiplier = 0.f;
	MaxStepHeight = 60.f;
	SetWalkableFloorAngle(50.f);
	bUseFlatBaseForFloorChecks = true;
	MaxSimulationTimeStep = 1.f / 60.f;
	MaxSimulationIterations = 12;
}

void UChaseMovementComponent::ApplyTuning(const UChaseMoveTuning* InTuning)
{
	Tuning = InTuning;
	if (!ensureMsgf(Tuning, TEXT("The hero has no move tuning.")))
	{
		return;
	}
	const UWorld* World = GetWorld();
	const float WorldGravity = World ? FMath::Abs(World->GetGravityZ()) : 980.f;
	GravityScale = Tuning->GetRiseGravity() / FMath::Max(WorldGravity, 1.f);
	AirControl = Tuning->AirSteering;
	RunSpeed = Tuning->JogSpeed;
}

void UChaseMovementComponent::ResetMoves()
{
	bLaunchHeld = false;
	bJumpRising = false;
	bWallSpent = false;
	bStompRising = false;
	Charge = CoyoteLeft = JumpBufferLeft = WallCooldown = SlideBrake = 0.f;
	RunSpeed = Tuning ? Tuning->JogSpeed : 0.f;
	StopMovementImmediately();
	SetMovementMode(MOVE_Falling);
}

// --- Player requests ---------------------------------------------------------

void UChaseMovementComponent::PressJump()
{
	if (!Tuning)
	{
		return;
	}
	const EChaseMove Move = GetChaseMove();
	if (Move == EChaseMove::WallRun || Move == EChaseMove::WallClimb)
	{
		FVector Off = WallNormal * Tuning->WallJumpAway;
		Off += FVector(Velocity.X, Velocity.Y, 0.f);
		Off.Z = Tuning->GetSpeedForHeight(Tuning->JumpHeight);
		SpendWall();
		LeaveWall(Off);
		return;
	}
	if (Move == EChaseMove::Grapple)
	{
		StopGrapple();
		Velocity.Z += Tuning->GrappleJumpLift;
		return;
	}
	JumpBufferLeft = Tuning->JumpBuffer;
}

void UChaseMovementComponent::ReleaseJump()
{
	if (bJumpRising && Velocity.Z > 0.f && Tuning)
	{
		Velocity.Z *= Tuning->ShortJumpCut;
	}
	bJumpRising = false;
}

void UChaseMovementComponent::BeginJump()
{
	JumpBufferLeft = 0.f;
	CoyoteLeft = 0.f;
	bLaunchHeld = false;
	Charge = 0.f;
	Velocity.Z = Tuning->GetSpeedForHeight(Tuning->JumpHeight);
	bJumpRising = true;
	bStompRising = false;
	SetMovementMode(MOVE_Falling);
}

void UChaseMovementComponent::PressLaunch()
{
	bLaunchHeld = true;
	Charge = 0.f;
}

void UChaseMovementComponent::ReleaseLaunch(const FVector& LaunchDirection)
{
	const bool bCanLaunch = bLaunchHeld && (IsMovingOnGround() || CoyoteLeft > 0.f);
	const float Strength = Charge;
	bLaunchHeld = false;
	Charge = 0.f;
	if (bCanLaunch)
	{
		StompLaunch(Strength, LaunchDirection);
	}
}

void UChaseMovementComponent::StompLaunch(float InCharge, const FVector& LaunchDirection)
{
	if (!Tuning)
	{
		return;
	}
	const float Strength = FMath::Clamp(InCharge, 0.f, 1.f);
	const float Height = FMath::Lerp(Tuning->LaunchHeightMin, Tuning->LaunchHeightMax, Strength);
	const float Forward = FMath::Max(FMath::Lerp(Tuning->LaunchForwardMin, Tuning->LaunchForwardMax, Strength), Velocity.Size2D());
	Velocity = LaunchDirection.GetSafeNormal2D() * Forward;
	Velocity.Z = Tuning->GetSpeedForHeight(Height);
	CoyoteLeft = 0.f;
	bJumpRising = false;
	bStompRising = true;
	SetMovementMode(MOVE_Falling);
	OnStompLaunch.Broadcast(Strength);
}

void UChaseMovementComponent::StartGrapple(const FVector& InAnchor)
{
	if (!Tuning)
	{
		return;
	}
	const FVector ToAnchor = InAnchor - UpdatedComponent->GetComponentLocation();
	const float Distance = ToAnchor.Size();
	if (Distance < MinRope)
	{
		return;
	}
	Anchor = InAnchor;
	RopeLength = Distance;
	ShortestRope = FMath::Max(MinRope, Distance * Tuning->GrappleShortest);
	SwingForward = ToAnchor.SizeSquared2D() > FMath::Square(150.f) ? ToAnchor.GetSafeNormal2D() : UpdatedComponent->GetForwardVector();
	Velocity += ToAnchor / Distance * Tuning->GrappleKick;
	if (IsMovingOnGround())
	{
		Velocity.Z = FMath::Max(Velocity.Z, Tuning->GetSpeedForHeight(Tuning->JumpHeight) * 0.6f);
	}
	bLaunchHeld = false;
	bJumpRising = false;
	bStompRising = false;
	bWallSpent = false;
	SetMovementMode(MOVE_Custom, static_cast<uint8>(EChaseMove::Grapple));
}

void UChaseMovementComponent::StopGrapple()
{
	if (!IsGrappling())
	{
		return;
	}
	Velocity *= Tuning->GrappleReleaseBoost;
	if (Velocity.Z > 0.f)
	{
		Velocity.Z += Tuning->GrappleReleaseLift;
	}
	WallCooldown = 0.1f;
	SetMovementMode(MOVE_Falling);
}

// --- Every frame -------------------------------------------------------------

void UChaseMovementComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	if (Tuning)
	{
		WallCooldown = FMath::Max(0.f, WallCooldown - DeltaTime);
		JumpBufferLeft = FMath::Max(0.f, JumpBufferLeft - DeltaTime);
		if (!IsMovingOnGround() || Acceleration.SizeSquared2D() > 1.f || Velocity.SizeSquared2D() < 1.f)
		{
			SlideBrake = 0.f;
		}
		if (IsMovingOnGround())
		{
			CoyoteLeft = Tuning->CoyoteTime;
			bWallSpent = false;
			bStompRising = false;
			if (bLaunchHeld)
			{
				Charge = FMath::Min(1.f, Charge + DeltaTime / Tuning->ChargeTime);
			}
			UpdateRunSpeed(DeltaTime);
		}
		else
		{
			CoyoteLeft = FMath::Max(0.f, CoyoteLeft - DeltaTime);
		}
		if (JumpBufferLeft > 0.f && (IsMovingOnGround() || (CoyoteLeft > 0.f && MovementMode == MOVE_Falling)))
		{
			BeginJump();
		}
	}
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
}

void UChaseMovementComponent::UpdateRunSpeed(float DeltaTime)
{
	const bool bMoving = Acceleration.SizeSquared2D() > 1.f;
	const float Wanted = bSprintHeld && bMoving ? Tuning->SprintSpeed : Tuning->JogSpeed;
	if (RunSpeed < Wanted)
	{
		RunSpeed = FMath::Min(Wanted, RunSpeed + (Tuning->SprintSpeed - Tuning->JogSpeed) / Tuning->SprintBuildTime * DeltaTime);
	}
	else
	{
		// Speed from a launch bleeds away slowly while he keeps sprinting, and quickly when he does not.
		RunSpeed = FMath::Max(Wanted, RunSpeed - (bSprintHeld && bMoving ? Tuning->OverspeedLoss : Tuning->SprintSlowdown) * DeltaTime);
	}
}

float UChaseMovementComponent::GetWallGripLeft() const
{
	if (!Tuning)
	{
		return 0.f;
	}
	switch (GetChaseMove())
	{
	case EChaseMove::WallRun:	return FMath::Clamp(WallTimeLeft / Tuning->WallRunTime, 0.f, 1.f);
	case EChaseMove::WallClimb:	return FMath::Clamp(Velocity.Z / FMath::Max(ClimbStartSpeed, 1.f), 0.f, 1.f);	// a climb ends when his upward speed runs out
	default:					return 0.f;
	}
}

float UChaseMovementComponent::GetSwingPhase() const
{
	if (!Tuning || !IsGrappling())
	{
		return 0.f;
	}
	const FVector Rope = UpdatedComponent->GetComponentLocation() - Anchor;
	const float Angle = FMath::RadiansToDegrees(FMath::Atan2(FVector::DotProduct(Rope, SwingForward), FMath::Max(-Rope.Z, 1.f)));
	return FMath::Clamp(Angle / Tuning->GrappleAutoRelease, -1.f, 1.f);
}

float UChaseMovementComponent::GetMaxSpeed() const
{
	if (!Tuning)
	{
		return Super::GetMaxSpeed();
	}
	switch (MovementMode)
	{
	case MOVE_Walking:
	case MOVE_NavWalking:
		return RunSpeed;
	case MOVE_Falling:
		return bSprintHeld ? Tuning->SprintSpeed : Tuning->JogSpeed;	// faster launches keep their speed; this only limits steering
	case MOVE_Custom:
		return Tuning->GrappleMaxSpeed;
	default:
		return Super::GetMaxSpeed();
	}
}

float UChaseMovementComponent::GetMaxAcceleration() const
{
	return Tuning ? Tuning->GroundAcceleration : Super::GetMaxAcceleration();
}

float UChaseMovementComponent::GetGravityZ() const
{
	const float Gravity = Super::GetGravityZ();
	return (Tuning && MovementMode == MOVE_Falling && Velocity.Z < 0.f) ? Gravity * Tuning->FallGravity : Gravity;
}

bool UChaseMovementComponent::IsFalling() const
{
	// The animation Blueprint asks this to choose the airborne pose.
	return Super::IsFalling() || IsGrappling();
}

FVector UChaseMovementComponent::NewFallVelocity(const FVector& InitialVelocity, const FVector& Gravity, float DeltaTime) const
{
	FVector Result = InitialVelocity + Gravity * DeltaTime;
	if (Tuning)
	{
		Result.Z = FMath::Max(Result.Z, -Tuning->MaxFallSpeed);
		if (-InitialVelocity.Z > Tuning->SoftLandingSpeed && Acceleration.SizeSquared2D() > 1.f)
		{
			Result.Z = FMath::Max(Result.Z, -EaseIntoRun(-InitialVelocity.Z, DeltaTime));
		}
	}
	return Result;
}

float UChaseMovementComponent::EaseIntoRun(float Fall, float DeltaTime) const
{
	const FVector From = UpdatedComponent->GetComponentLocation();
	const FVector Path = Velocity * (Tuning->SoftLandingHeight / Fall);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseSoftLanding), false, CharacterOwner);
	FHitResult Hit;
	const bool bGround = GetWorld()->SweepSingleByChannel(Hit, From, From + FVector(Path.X, Path.Y, -Tuning->SoftLandingHeight), FQuat::Identity, ECC_Pawn,
		CharacterOwner->GetCapsuleComponent()->GetCollisionShape(), Params);
	if (!bGround || !IsWalkable(Hit))
	{
		return UE_BIG_NUMBER;
	}
	// The steady braking that would bring him to the soft speed exactly at the ground, worked out afresh each step.
	const float Left = FMath::Max(Hit.Time * Tuning->SoftLandingHeight, 1.f);
	const float Brake = (FMath::Square(Fall) - FMath::Square(Tuning->SoftLandingSpeed)) / (2.f * Left);
	return FMath::Max(Tuning->SoftLandingSpeed, Fall - Brake * DeltaTime);
}
void UChaseMovementComponent::ProcessLanded(const FHitResult& Hit, float RemainingTime, int32 Iterations)
{
	if (Tuning)
	{
		RunSpeed = FMath::Clamp(Velocity.Size2D(), Tuning->JogSpeed, Tuning->LandingSpeedKept);
	}
	bJumpRising = false;
	const bool bSlide = Acceleration.SizeSquared2D() <= 1.f && Velocity.SizeSquared2D() > FMath::Square(LandSlideMinSpeed);
	SlideBrake = bSlide ? GetSlideBrake() : 0.f;
	Super::ProcessLanded(Hit, RemainingTime, Iterations);
}

float UChaseMovementComponent::GetSlideBrake() const
{
	const float Speed = Velocity.Size2D();
	const FVector Way = Velocity.GetSafeNormal2D();
	const FVector Feet = UpdatedComponent->GetComponentLocation() - FVector(0.f, 0.f, CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseSlide), false, CharacterOwner);
	float Room = Speed * LandSlideTime * 0.5f;
	for (float Ahead = 0.f; Ahead < Room + LandEdgeGap; Ahead += 25.f)
	{
		const FVector Point = Feet + Way * Ahead;
		FHitResult Floor;
		if (!GetWorld()->LineTraceSingleByChannel(Floor, Point + FVector(0.f, 0.f, 80.f), Point - FVector(0.f, 0.f, 80.f), ECC_Visibility, Params))
		{
			Room = FMath::Max(Ahead - 25.f - LandEdgeGap, 5.f);
			break;
		}
	}
	return FMath::Square(Speed) / (2.f * Room);
}

void UChaseMovementComponent::ApplyVelocityBraking(float DeltaTime, float Friction, float BrakingDeceleration)
{
	if (SlideBrake > 0.f && IsMovingOnGround())
	{
		Friction = 0.f;
		BrakingDeceleration = SlideBrake;
	}
	Super::ApplyVelocityBraking(DeltaTime, Friction, BrakingDeceleration);
}

bool UChaseMovementComponent::CanWalkOffLedges() const
{
	// Nobody is steering during a landing slide, so it must not carry him off a roof.
	return SlideBrake <= 0.f && Super::CanWalkOffLedges();
}

FRotator UChaseMovementComponent::ComputeOrientToMovementRotation(const FRotator& CurrentRotation, float DeltaTime, FRotator& DeltaRotation) const
{
	if (GetChaseMove() == EChaseMove::WallClimb)
	{
		return (-WallNormal).Rotation();
	}
	if (GetChaseMove() == EChaseMove::Grapple)
	{
		return SwingForward.Rotation();
	}
	if (!IsMovingOnGround() && Velocity.SizeSquared2D() > FMath::Square(300.f))
	{
		return FVector(Velocity.X, Velocity.Y, 0.f).Rotation();
	}
	return Super::ComputeOrientToMovementRotation(CurrentRotation, DeltaTime, DeltaRotation);
}

// --- Walls -------------------------------------------------------------------

void UChaseMovementComponent::UpdateCharacterStateBeforeMovement(float DeltaSeconds)
{
	Super::UpdateCharacterStateBeforeMovement(DeltaSeconds);
	if (Tuning && MovementMode == MOVE_Falling && WallCooldown <= 0.f)
	{
		TryStartWallMove(DeltaSeconds);
	}
}

bool UChaseMovementComponent::FindWall(const FVector& Direction, float Reach, FHitResult& OutHit) const
{
	const FVector Start = UpdatedComponent->GetComponentLocation();
	const float Radius = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseWall), false, CharacterOwner);
	return GetWorld()->LineTraceSingleByChannel(OutHit, Start, Start + Direction * (Radius + Reach), ECC_Visibility, Params)
		&& FMath::Abs(OutHit.ImpactNormal.Z) < WallMaxTilt;
}

bool UChaseMovementComponent::IsClearOfGround() const
{
	const FVector Start = UpdatedComponent->GetComponentLocation();
	const float Half = CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseGround), false, CharacterOwner);
	return !GetWorld()->LineTraceTestByChannel(Start, Start - FVector(0.f, 0.f, Half + WallClearance), ECC_Visibility, Params);
}

void UChaseMovementComponent::TryStartWallMove(float DeltaSeconds)
{
	const FVector Flat(Velocity.X, Velocity.Y, 0.f);
	const float Speed = Flat.Size();
	const FVector Wish = Acceleration.GetSafeNormal2D();
	if (Speed < MinWallRunEntry || Wish.IsNearlyZero())
	{
		return;
	}
	const FVector Ahead = Flat / Speed;
	const FVector Side(-Ahead.Y, Ahead.X, 0.f);
	const float SideReach = Tuning->WallCatchDistance;
	const float LookAhead = 60.f + Speed * DeltaSeconds * 1.5f;
	if (Velocity.Z <= StompRiseWallSpeed)
	{
		bStompRising = false;
	}

	FHitResult Hit;
	const bool bFound = FindWall(Ahead, LookAhead, Hit)
		|| FindWall(Wish, SideReach, Hit) || FindWall(Side, SideReach, Hit) || FindWall(-Side, SideReach, Hit)
		|| FindWall((Ahead + Side).GetSafeNormal(), LookAhead, Hit) || FindWall((Ahead - Side).GetSafeNormal(), LookAhead, Hit);
	if (!bFound || !IsClearOfGround())
	{
		return;
	}

	const FVector Normal = Hit.ImpactNormal.GetSafeNormal2D();
	if (IsSpentWall(Normal) || FVector::DotProduct(Wish, Normal) > 0.6f)
	{
		return;		// already used this wall in this jump, or the player is steering away from it
	}
	const float Into = -FVector::DotProduct(Ahead, Normal);
	if (Into > HeadOnDot)
	{
		if (Hit.Distance > CharacterOwner->GetCapsuleComponent()->GetScaledCapsuleRadius() + LookAhead)
		{
			return;		// not there yet
		}
		WallNormal = Normal;
		Velocity = FVector(0.f, 0.f, FMath::Clamp(FMath::Max(Velocity.Z, Speed * 0.75f), Tuning->ClimbSpeedMin, Tuning->ClimbSpeedMax));
		ClimbStartSpeed = Velocity.Z;
		SetMovementMode(MOVE_Custom, static_cast<uint8>(EChaseMove::WallClimb));
		return;
	}

	const FVector Along = (Ahead - Normal * FVector::DotProduct(Ahead, Normal)).GetSafeNormal();
	if (bStompRising || FVector::DotProduct(Wish, Along) < 0.05f)
	{
		return;
	}
	WallNormal = Normal;
	WallTimeLeft = Tuning->WallRunTime;
	WallLetGo = 0.f;
	const float Rise = FMath::Clamp(Velocity.Z, -250.f, 650.f);
	Velocity = Along * FMath::Clamp(Speed, Tuning->WallRunSpeed, Tuning->LaunchForwardMax);
	Velocity.Z = Rise;
	bJumpRising = false;
	SetMovementMode(MOVE_Custom, static_cast<uint8>(EChaseMove::WallRun));
}

void UChaseMovementComponent::SpendWall()
{
	bWallSpent = true;
	SpentWallNormal = WallNormal;
}

void UChaseMovementComponent::LeaveWall(const FVector& NewVelocity)
{
	Velocity = NewVelocity;
	WallCooldown = WallRegrabDelay;
	SetMovementMode(MOVE_Falling);
}

// --- Custom physics ----------------------------------------------------------

void UChaseMovementComponent::PhysCustom(float DeltaTime, int32 Iterations)
{
	if (!Tuning || !CharacterOwner)
	{
		return;
	}
	float Remaining = DeltaTime;
	while (Remaining > UE_KINDA_SMALL_NUMBER && MovementMode == MOVE_Custom)
	{
		const float Step = FMath::Min(Remaining, MaxStep);
		Remaining -= Step;
		switch (GetChaseMove())
		{
		case EChaseMove::WallRun:	StepWallRun(Step); break;
		case EChaseMove::WallClimb:	StepWallClimb(Step); break;
		case EChaseMove::Grapple:	StepGrapple(Step); break;
		default:					SetMovementMode(MOVE_Falling); break;
		}
	}
	if (Remaining > UE_KINDA_SMALL_NUMBER)
	{
		StartNewPhysics(Remaining, Iterations + 1);
	}
}

void UChaseMovementComponent::MoveAndSlide(float DeltaTime, bool bLandOnFloor)
{
	const FVector Delta = Velocity * DeltaTime;
	FHitResult Hit(1.f);
	SafeMoveUpdatedComponent(Delta, UpdatedComponent->GetComponentQuat(), true, Hit);
	if (!Hit.IsValidBlockingHit())
	{
		return;
	}
	if (bLandOnFloor && IsWalkable(Hit))
	{
		SetMovementMode(MOVE_Falling);	// the falling code finishes the landing properly
		return;
	}
	Velocity = FVector::VectorPlaneProject(Velocity, Hit.Normal);
	SlideAlongSurface(Delta, 1.f - Hit.Time, Hit.Normal, Hit, true);
}

void UChaseMovementComponent::StepWallRun(float DeltaTime)
{
	WallTimeLeft -= DeltaTime;
	FHitResult Hit;
	const FVector Wish = Acceleration.GetSafeNormal2D();
	const FVector Along = FVector(Velocity.X, Velocity.Y, 0.f).GetSafeNormal();
	WallLetGo = FVector::DotProduct(Wish, Along) < 0.05f ? WallLetGo + DeltaTime : 0.f;
	if (WallTimeLeft <= 0.f || !FindWall(-WallNormal, Tuning->WallCatchDistance + WallKeepExtra, Hit) || WallLetGo > WallLetGoGrace || !IsClearOfGround())
	{
		SpendWall();
		LeaveWall(Velocity);
		return;
	}
	WallNormal = Hit.ImpactNormal.GetSafeNormal2D();
	const float Speed = Velocity.Size2D();
	FVector NewDirection = FVector::VectorPlaneProject(Along, WallNormal).GetSafeNormal();
	const float Rise = Velocity.Z - Tuning->GetRiseGravity() * Tuning->WallRunGravity * DeltaTime;
	Velocity = NewDirection * Speed - WallNormal * WallStick;
	Velocity.Z = Rise;
	MoveAndSlide(DeltaTime, true);
	Velocity = FVector::VectorPlaneProject(Velocity, WallNormal);
}

void UChaseMovementComponent::StepWallClimb(float DeltaTime)
{
	const float Rise = Velocity.Z - Tuning->GetRiseGravity() * Tuning->ClimbGravity * DeltaTime;
	const FVector Wish = Acceleration.GetSafeNormal2D();
	if (Rise <= 0.f || FVector::DotProduct(Wish, WallNormal) > 0.3f)
	{
		SpendWall();
		LeaveWall(WallNormal * 200.f);
		return;
	}
	FHitResult Hit;
	if (!FindWall(-WallNormal, 215.f, Hit))
	{
		// Past the top edge: pop over it and keep running.
		FVector Over = -WallNormal * FMath::Max(Tuning->JogSpeed, Rise * 0.7f);
		Over.Z = FMath::Clamp(Rise, 700.f, 1400.f);
		LeaveWall(Over);
		return;
	}
	Velocity = -WallNormal * WallStick;
	Velocity.Z = Rise;
	MoveAndSlide(DeltaTime, false);
	Velocity = FVector(0.f, 0.f, FMath::Min(Velocity.Z, Rise));
}

void UChaseMovementComponent::StepGrapple(float DeltaTime)
{
	const FVector Location = UpdatedComponent->GetComponentLocation();
	RopeLength = FMath::Max(ShortestRope, RopeLength - Tuning->GrappleReel * DeltaTime);

	Velocity.Z -= Tuning->GetRiseGravity() * Tuning->GrappleGravity * DeltaTime;
	Velocity += Acceleration.GetSafeNormal2D() * Tuning->GrappleSteering * DeltaTime;

	// The rope can pull but never push: outside its length, outward speed is removed.
	const FVector Next = Location + Velocity * DeltaTime;
	const FVector FromAnchor = Next - Anchor;
	if (FromAnchor.SizeSquared() > FMath::Square(RopeLength))
	{
		const FVector OnRope = Anchor + FromAnchor.GetSafeNormal() * RopeLength;
		Velocity = (OnRope - Location) / DeltaTime;
	}
	Velocity = Velocity.GetClampedToMaxSize(Tuning->GrappleMaxSpeed);
	MoveAndSlide(DeltaTime, RopeLength <= ShortestRope);	// while the rope still pulls him in, a brush with a roof does not end the swing

	const FVector Now = UpdatedComponent->GetComponentLocation();
	const FVector Rope = Now - Anchor;
	const float RopeAngle = FMath::RadiansToDegrees(FMath::Atan2(Rope.Size2D(), -Rope.Z));
	const bool bFarSide = FVector::DotProduct(FVector(Velocity.X, Velocity.Y, 0.f), Rope) > 0.f;
	const bool bSwungThrough = bFarSide && Velocity.Z > 0.f && RopeAngle > Tuning->GrappleAutoRelease;
	if (IsGrappling() && (bSwungThrough || Now.Z > Anchor.Z - 50.f || Rope.SizeSquared() < FMath::Square(MinRope * 1.2f)))
	{
		StopGrapple();
	}
}
