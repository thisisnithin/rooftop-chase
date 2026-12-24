#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "ChaseMoveTuning.generated.h"

/** Every number that decides how the hero moves. Change these, not the code. */
UCLASS(BlueprintType)
class CLAUDEGAME_API UChaseMoveTuning : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	// Running
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "100", Units = "cm/s"))
	float JogSpeed = 650.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "100", Units = "cm/s"))
	float SprintSpeed = 2300.f;
	/** How long he takes to reach full sprint after the sprint button is held. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "0.05", Units = "s"))
	float SprintBuildTime = 0.45f;
	/** How quickly he slows to a normal run when sprint is let go, cm/s per second. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "0"))
	float SprintSlowdown = 3500.f;
	/** Fastest speed kept when landing from a launch or swing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "100", Units = "cm/s"))
	float LandingSpeedKept = 3400.f;
	/** How quickly speed above sprint bleeds away on the ground, cm/s per second. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "0"))
	float OverspeedLoss = 700.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "0"))
	float GroundAcceleration = 7000.f;
	/** Share of ground acceleration available for steering in the air. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Run", meta = (ClampMin = "0", ClampMax = "1"))
	float AirSteering = 0.45f;

	// Jump. Gravity and launch speed are worked out from these two.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "10", Units = "cm"))
	float JumpHeight = 550.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "0.1", Units = "s"))
	float JumpTimeToTop = 0.52f;
	/** Gravity multiplier while coming down. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "1", ClampMax = "3"))
	float FallGravity = 1.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "500", Units = "cm/s"))
	float MaxFallSpeed = 6500.f;
	/** When he keeps running out of a landing, his fall is eased down to this speed just before his feet touch. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "300", Units = "cm/s"))
	float SoftLandingSpeed = 1400.f;
	/** How far above the ground that easing starts. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "50", Units = "cm"))
	float SoftLandingHeight = 500.f;
	/** Upward speed kept when jump is let go early. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "0", ClampMax = "1"))
	float ShortJumpCut = 0.5f;
	/** Jump still works this long after leaving a ledge. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "0", Units = "s"))
	float CoyoteTime = 0.12f;
	/** Jump pressed this long before landing still counts. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Jump", meta = (ClampMin = "0", Units = "s"))
	float JumpBuffer = 0.15f;

	// Stomp launch
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Launch", meta = (ClampMin = "0.05", Units = "s"))
	float ChargeTime = 0.8f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Launch", meta = (ClampMin = "100", Units = "cm"))
	float LaunchHeightMin = 1500.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Launch", meta = (ClampMin = "100", Units = "cm"))
	float LaunchHeightMax = 7000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Launch", meta = (ClampMin = "0", Units = "cm/s"))
	float LaunchForwardMin = 2200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Launch", meta = (ClampMin = "0", Units = "cm/s"))
	float LaunchForwardMax = 4000.f;

	// Walls
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", Units = "cm/s"))
	float WallRunSpeed = 1500.f;
	/** How far away a wall may be and still pull him in. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "20", ClampMax = "400", Units = "cm"))
	float WallCatchDistance = 190.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", Units = "s"))
	float WallRunTime = 2.0f;
	/** Share of gravity felt while running along a wall. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", ClampMax = "1"))
	float WallRunGravity = 0.16f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", Units = "cm/s"))
	float WallJumpAway = 1300.f;
	/** Slowest and fastest start speed when running straight up a wall. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", Units = "cm/s"))
	float ClimbSpeedMin = 1500.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", Units = "cm/s"))
	float ClimbSpeedMax = 3200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", ClampMax = "1"))
	float ClimbGravity = 0.3f;

	// Grapple
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "100", Units = "cm"))
	float GrappleRange = 6500.f;
	/** How far from the middle of the view a hook may be, in degrees. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0", ClampMax = "90", Units = "deg"))
	float GrappleViewAngle = 50.f;
	/** The rope shortens to this share of its first length, then holds. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0.2", ClampMax = "1"))
	float GrappleShortest = 0.6f;
	/** Speed at which the rope shortens. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0", Units = "cm/s"))
	float GrappleReel = 1400.f;
	/** Kick towards the hook when it bites. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0", Units = "cm/s"))
	float GrappleKick = 900.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0", ClampMax = "2"))
	float GrappleGravity = 0.75f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0"))
	float GrappleSteering = 2600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0", Units = "cm/s"))
	float GrappleMaxSpeed = 4500.f;
	/** On the far side of the swing the hook lets go by itself at this rope angle, so he flies forward and not straight up. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "20", ClampMax = "90", Units = "deg"))
	float GrappleAutoRelease = 48.f;
	/** Camera distance while swinging, close enough to see him. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "200", ClampMax = "1500", Units = "cm"))
	float SwingCameraDistance = 400.f;
	/** How far the camera moves to his side while swinging. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "-400", ClampMax = "400", Units = "cm"))
	float SwingCameraSide = 130.f;
	/** How far out from the wall the camera moves while he runs along it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", ClampMax = "500", Units = "cm"))
	float WallCameraSide = 240.f;
	/** How long it stays out there after he leaves the wall. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wall", meta = (ClampMin = "0", ClampMax = "2", Units = "s"))
	float WallCameraHold = 0.5f;
	/** Extra upward speed when he jumps off the rope. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0", Units = "cm/s"))
	float GrappleJumpLift = 900.f;
	/** Speed multiplier when letting go. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "1", ClampMax = "2"))
	float GrappleReleaseBoost = 1.08f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Grapple", meta = (ClampMin = "0", Units = "cm/s"))
	float GrappleReleaseLift = 300.f;

	// Camera
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "50", Units = "cm"))
	float CameraDistance = 480.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "50", Units = "cm"))
	float CameraDistanceFast = 820.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "40", ClampMax = "120", Units = "deg"))
	float FieldOfView = 84.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "40", ClampMax = "130", Units = "deg"))
	float FieldOfViewFast = 106.f;
	/** Speed at which the camera is fully pulled back. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "100", Units = "cm/s"))
	float CameraFastSpeed = 5000.f;
	/** How far behind the camera may fall for a moment after a stomp, so the ground burst is seen. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "0", Units = "cm"))
	float StompCameraLag = 3500.f;
	/** 0 turns camera shake off. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Camera", meta = (ClampMin = "0", ClampMax = "1"))
	float ShakeAmount = 0.8f;

	/** Upward gravity in cm/s², from jump height and time. */
	float GetRiseGravity() const { return 2.f * JumpHeight / FMath::Square(JumpTimeToTop); }
	float GetSpeedForHeight(float Height) const { return FMath::Sqrt(2.f * GetRiseGravity() * Height); }
};
