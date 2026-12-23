#include "ChaseHero.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "ChaseHeroMesh.h"
#include "ChaseHookPoint.h"
#include "ChaseMovementComponent.h"
#include "ChaseMoveTuning.h"
#include "ClaudeGame.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FName PoseSlot(TEXT("DefaultSlot"));
	constexpr float PoseBlend = 0.14f;
	constexpr float KneelStart = 2.6f;			// seconds into the clip where he is fully down on one knee
	constexpr float KneelViewPitch = 9.f;		// degrees, looking up from behind him
	constexpr float CameraLagNormal = 260.f;	// cm
	constexpr float CameraLagSwing = 110.f;		// cm
	constexpr float SprintAnimSpeed = 900.f;	// ground speed at which the sprint clip looks right at rate 1
	constexpr float MaxRunRate = 1.f;			// the clip is his real stride, 0.61 s, so never faster than the film
	constexpr float JumpLeanStart = 10.f;		// degrees tipped back at take-off
	constexpr float JumpLeanEnd = -5.f;			// degrees; negative is forward, reached as he lands
	constexpr float JumpRiseMin = 600.f;		// cm/s; stops tiny hops and falls from snapping through the lean
	constexpr float RunPoseSpeed = 350.f;		// cm/s; above this he runs in his own style
	constexpr float StandSpeed = 60.f;			// cm/s; below this he takes his stance
	constexpr float StandBlend = 0.3f;
	constexpr float RestAfter = 3.5f;			// seconds of standing before his hands go behind his back
	constexpr float RestBlend = 0.3f;
	constexpr float HandsBackTail = 0.25f;		// seconds of still pose at the end of that clip, used to blend into the resting loop
	constexpr float CameraFollow = 14.f;		// how tightly the camera follows him, 1/s
	constexpr float CameraSettle = 6.f;			// how softly it comes to rest after a landing, 1/s; lower is softer
	constexpr float CameraSinkFall = 4000.f;	// cm/s; harder landings do not sink the camera any further
	constexpr float LandTouch = 0.12f;			// seconds into the landing clips where his foot meets the ground (LAND_TOUCH in make_krrish_moves.py)
	constexpr float LandReach = 0.12f;			// seconds before the ground that a foot starts reaching for it
	constexpr float LandMinFall = 900.f;		// cm/s; softer than this is a step down, not a landing
	constexpr float LandLightFall = 2000.f;		// cm/s; up to here he takes the light landing. A normal jump comes down at about 2450
	constexpr float LandDeepFall = 5000.f;		// cm/s; from here on he takes the deepest one
	constexpr float LandClipTail = 0.2f;		// seconds of plain standing at the end of the clips
	constexpr float RunTouch = 0.21f;			// share of the run clip where his right foot comes down; the left is half a clip later
	constexpr float DipLight = 9.f;				// cm his hips sink on the lightest and the hardest running landing
	constexpr float DipDeep = 32.f;
	constexpr float DipDown = 0.17f;			// seconds to sink, then to come back up
	constexpr float DipUp = 0.5f;
	constexpr float DustDrag = 5.f;
	constexpr float StickTurnRate = 170.f;		// degrees per second
	constexpr int32 ChunkCount = 60;
	constexpr float ChunkSeconds = 1.1f;
	constexpr float RopeRadius = 2.5f;
	constexpr float RopeTail = 170.f;			// cm of rope hanging below his hand
	constexpr float SwingPoseGain = 1.25f;		// reaches the full kick a little before he lets go
	constexpr float SwingClipEnd = 1.f;			// seconds; the clip has a short tail after this so it never blends out
	constexpr float HookRegrabDelay = 0.8f;		// seconds before the same hook can be used again
	constexpr float HookMinHeight = 300.f;
	constexpr float HookMinDistance = 500.f;

	/** Smoothing that behaves the same at any frame rate. */
	float Ease(float Current, float Target, float Speed, float DeltaSeconds)
	{
		return FMath::Lerp(Current, Target, 1.f - FMath::Exp(-Speed * DeltaSeconds));
	}
}

AChaseHero::AChaseHero(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UChaseMovementComponent>(ACharacter::CharacterMovementComponentName)
		.SetDefaultSubobjectClass<UChaseHeroMesh>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;	// camera, poses, rope and debris change every frame
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	ChaseMovement = CastChecked<UChaseMovementComponent>(GetCharacterMovement());

	GetCapsuleComponent()->InitCapsuleSize(38.f, 92.f);
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -92.f), FRotator(0.f, -90.f, 0.f));
	bUseControllerRotationYaw = false;

	CameraArm = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm"));
	CameraArm->SetupAttachment(RootComponent);
	CameraArm->bUsePawnControlRotation = true;
	CameraArm->bEnableCameraLag = true;
	CameraArm->CameraLagSpeed = CameraFollow;
	CameraArm->CameraLagMaxDistance = CameraLagNormal;
	CameraArm->bUseCameraLagSubstepping = true;
	CameraArm->SocketOffset = FVector(0.f, 0.f, 70.f);
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(CameraArm, USpringArmComponent::SocketName);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	Rope = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Rope"));
	Rope->SetupAttachment(RootComponent);
	Rope->SetUsingAbsoluteLocation(true);
	Rope->SetUsingAbsoluteRotation(true);
	Rope->SetUsingAbsoluteScale(true);
	Rope->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Rope->SetStaticMesh(Cylinder.Object);
	Rope->SetVisibility(false);

	Debris = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Debris"));
	Debris->SetupAttachment(RootComponent);
	Debris->SetUsingAbsoluteLocation(true);
	Debris->SetUsingAbsoluteRotation(true);
	Debris->SetUsingAbsoluteScale(true);
	Debris->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Debris->SetStaticMesh(Cube.Object);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	Dust = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Dust"));
	Dust->SetupAttachment(RootComponent);
	Dust->SetUsingAbsoluteLocation(true);
	Dust->SetUsingAbsoluteRotation(true);
	Dust->SetUsingAbsoluteScale(true);
	Dust->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Dust->SetCastShadow(false);
	Dust->SetNumCustomDataFloats(2);			// how solid, and which cloud shape
	Dust->SetStaticMesh(Plane.Object);
}

void AChaseHero::BeginPlay()
{
	Super::BeginPlay();
	StartTransform = GetActorTransform();
	if (!Tuning)
	{
		UE_LOG(LogChase, Error, TEXT("%s has no Tuning asset. Using the built-in defaults."), *GetName());
		Tuning = NewObject<UChaseMoveTuning>(this);
	}
	ChaseMovement->ApplyTuning(Tuning);
	ChaseMovement->OnStompLaunch.AddUObject(this, &AChaseHero::HandleStomp);
	Camera->SetFieldOfView(Tuning->FieldOfView);
	if (DustMaterial)
	{
		Dust->SetMaterial(0, DustMaterial);
	}
	else
	{
		UE_LOG(LogChase, Warning, TEXT("%s has no DustMaterial, so landings show no dust."), *GetName());
	}
	if (LandPoses.IsEmpty())
	{
		UE_LOG(LogChase, Warning, TEXT("%s has no LandPoses, so he lands straight into his stance."), *GetName());
	}
	bWaitingToStomp = bStartKneeling;
	bSetStartView = true;
}

// --- Input -------------------------------------------------------------------

void AChaseHero::BuildInput()
{
	const auto MakeAction = [this](const TCHAR* Name, EInputActionValueType Type)
	{
		UInputAction* Action = NewObject<UInputAction>(this, Name);
		Action->ValueType = Type;
		return Action;
	};
	MoveAction = MakeAction(TEXT("IA_ChaseMove"), EInputActionValueType::Axis2D);
	LookMouseAction = MakeAction(TEXT("IA_ChaseLookMouse"), EInputActionValueType::Axis2D);
	LookStickAction = MakeAction(TEXT("IA_ChaseLookStick"), EInputActionValueType::Axis2D);
	JumpAction = MakeAction(TEXT("IA_ChaseJump"), EInputActionValueType::Boolean);
	LaunchAction = MakeAction(TEXT("IA_ChaseLaunch"), EInputActionValueType::Boolean);
	GrappleAction = MakeAction(TEXT("IA_ChaseGrapple"), EInputActionValueType::Boolean);
	SprintAction = MakeAction(TEXT("IA_ChaseSprint"), EInputActionValueType::Boolean);
	RestartAction = MakeAction(TEXT("IA_ChaseRestart"), EInputActionValueType::Boolean);

	InputMap = NewObject<UInputMappingContext>(this, TEXT("IMC_Chase"));
	const auto MapMoveKey = [this](const FKey& Key, bool bVertical, bool bNegative)
	{
		FEnhancedActionKeyMapping& Mapping = InputMap->MapKey(MoveAction, Key);
		if (bVertical)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(InputMap));
		}
		if (bNegative)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierNegate>(InputMap));
		}
	};
	MapMoveKey(EKeys::W, true, false);
	MapMoveKey(EKeys::S, true, true);
	MapMoveKey(EKeys::D, false, false);
	MapMoveKey(EKeys::A, false, true);
	InputMap->MapKey(MoveAction, EKeys::Gamepad_Left2D).Modifiers.Add(NewObject<UInputModifierDeadZone>(InputMap));
	InputMap->MapKey(LookMouseAction, EKeys::Mouse2D);
	InputMap->MapKey(LookStickAction, EKeys::Gamepad_Right2D).Modifiers.Add(NewObject<UInputModifierDeadZone>(InputMap));
	InputMap->MapKey(JumpAction, EKeys::SpaceBar);
	InputMap->MapKey(JumpAction, EKeys::Gamepad_FaceButton_Bottom);
	InputMap->MapKey(SprintAction, EKeys::LeftShift);
	InputMap->MapKey(SprintAction, EKeys::Gamepad_RightTrigger);
	// The left mouse button is kept free for fighting.
	InputMap->MapKey(LaunchAction, EKeys::RightMouseButton);
	InputMap->MapKey(LaunchAction, EKeys::Gamepad_LeftTrigger);
	InputMap->MapKey(GrappleAction, EKeys::E);
	InputMap->MapKey(GrappleAction, EKeys::Gamepad_RightShoulder);
	InputMap->MapKey(RestartAction, EKeys::R);
	InputMap->MapKey(RestartAction, EKeys::Gamepad_Special_Left);
}

void AChaseHero::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	const APlayerController* Player = Cast<APlayerController>(Controller);
	if (!ensureMsgf(Input && Player, TEXT("The hero needs Enhanced Input and a player.")))
	{
		return;
	}
	if (!InputMap)
	{
		BuildInput();
	}
	if (UEnhancedInputLocalPlayerSubsystem* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(Player->GetLocalPlayer()))
	{
		Subsystem->AddMappingContext(InputMap, 0);
	}
	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AChaseHero::Move);
	Input->BindAction(LookMouseAction, ETriggerEvent::Triggered, this, &AChaseHero::LookMouse);
	Input->BindAction(LookStickAction, ETriggerEvent::Triggered, this, &AChaseHero::LookStick);
	Input->BindAction(JumpAction, ETriggerEvent::Started, this, &AChaseHero::PressJump);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, this, &AChaseHero::ReleaseJump);
	Input->BindAction(LaunchAction, ETriggerEvent::Started, this, &AChaseHero::PressLaunch);
	Input->BindAction(LaunchAction, ETriggerEvent::Completed, this, &AChaseHero::ReleaseLaunch);
	Input->BindAction(GrappleAction, ETriggerEvent::Started, this, &AChaseHero::PressGrapple);
	Input->BindAction(SprintAction, ETriggerEvent::Started, this, &AChaseHero::PressSprint);
	Input->BindAction(SprintAction, ETriggerEvent::Completed, this, &AChaseHero::ReleaseSprint);
	Input->BindAction(RestartAction, ETriggerEvent::Started, this, &AChaseHero::Restart);
}

void AChaseHero::Move(const FInputActionValue& Value)
{
	if (bWaitingToStomp)
	{
		return;
	}
	const FVector2D Stick = Value.Get<FVector2D>();
	const FRotationMatrix Facing(FRotator(0.f, GetControlRotation().Yaw, 0.f));
	AddMovementInput(Facing.GetUnitAxis(EAxis::X), Stick.Y);
	AddMovementInput(Facing.GetUnitAxis(EAxis::Y), Stick.X);
}

void AChaseHero::LookMouse(const FInputActionValue& Value)
{
	const FVector2D Look = Value.Get<FVector2D>();
	AddControllerYawInput(Look.X);
	AddControllerPitchInput(-Look.Y);
}

void AChaseHero::LookStick(const FInputActionValue& Value)
{
	const FVector2D Look = Value.Get<FVector2D>() * StickTurnRate * GetWorld()->GetDeltaSeconds();
	if (Controller)
	{
		FRotator Rotation = Controller->GetControlRotation();
		Rotation.Yaw += Look.X;
		Rotation.Pitch = FMath::ClampAngle(Rotation.Pitch + Look.Y, -85.f, 85.f);
		Controller->SetControlRotation(Rotation);
	}
}

void AChaseHero::PressJump()
{
	if (!bWaitingToStomp)
	{
		ChaseMovement->PressJump();
	}
}

void AChaseHero::ReleaseJump()
{
	ChaseMovement->ReleaseJump();
}

void AChaseHero::PressLaunch()
{
	if (bWaitingToStomp)
	{
		// The opening stomp fires on the press, at full power.
		bWaitingToStomp = false;
		ChaseMovement->StompLaunch(1.f, GetLaunchDirection());
		return;
	}
	ChaseMovement->PressLaunch();
}

void AChaseHero::ReleaseLaunch()
{
	ChaseMovement->ReleaseLaunch(GetLaunchDirection());
}

void AChaseHero::PressGrapple()
{
	if (bWaitingToStomp)
	{
		return;
	}
	if (ChaseMovement->IsGrappling())
	{
		ChaseMovement->StopGrapple();
		return;
	}
	FindHookTarget();
	if (AChaseHookPoint* Hook = HookTarget.Get())
	{
		LastHook = Hook;
		ChaseMovement->StartGrapple(Hook->GetAnchor());
		SwingPhase = ChaseMovement->GetSwingPhase();
	}
}

void AChaseHero::PressSprint()
{
	ChaseMovement->SetSprinting(true);
}

void AChaseHero::ReleaseSprint()
{
	ChaseMovement->SetSprinting(false);
}

void AChaseHero::Restart()
{
	ChaseMovement->ResetMoves();
	SetActorTransform(StartTransform, false, nullptr, ETeleportType::ResetPhysics);
	Trauma = LandLeft = DipDepth = FallSpeed = SinkFall = HookCooldown = 0.f;
	SetHookTarget(nullptr);
	bWaitingToStomp = bStartKneeling;
	if (Controller)
	{
		Controller->SetControlRotation(FRotator(bWaitingToStomp ? KneelViewPitch : -8.f, StartTransform.Rotator().Yaw, 0.f));
	}
}

FVector AChaseHero::GetLaunchDirection() const
{
	const FVector Wish = GetLastMovementInputVector().GetSafeNormal2D();
	return Wish.IsNearlyZero() ? FRotator(0.f, GetControlRotation().Yaw, 0.f).Vector() : Wish;
}

FString AChaseHero::GetMoveName() const
{
	if (bWaitingToStomp)
	{
		return TEXT("Kneel");
	}
	switch (ChaseMovement->GetChaseMove())
	{
	case EChaseMove::WallRun:	return TEXT("WallRun");
	case EChaseMove::WallClimb:	return TEXT("WallClimb");
	case EChaseMove::Grapple:	return TEXT("Grapple");
	default:					break;
	}
	return ChaseMovement->IsMovingOnGround() ? TEXT("Ground") : TEXT("Air");
}

// --- Hooks -------------------------------------------------------------------

FVector AChaseHero::GetGrappleTarget() const
{
	const AChaseHookPoint* Hook = HookTarget.Get();
	return Hook ? Hook->GetAnchor() : FVector::ZeroVector;
}

void AChaseHero::SetHookTarget(AChaseHookPoint* NewTarget)
{
	if (HookTarget.Get() == NewTarget)
	{
		return;
	}
	if (AChaseHookPoint* Old = HookTarget.Get())
	{
		Old->SetLit(false);
	}
	HookTarget = NewTarget;
	if (NewTarget)
	{
		NewTarget->SetLit(true);
	}
}

void AChaseHero::FindHookTarget()
{

	const FVector View = GetControlRotation().Vector();
	const FVector Body = GetActorLocation();
	const float MinDot = FMath::Cos(FMath::DegreesToRadians(Tuning->GrappleViewAngle));
	FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseHook), false, this);

	// The hook nearest the middle of the view wins, with a small preference for closer ones.
	AChaseHookPoint* Best = nullptr;
	float BestScore = -UE_BIG_NUMBER;
	for (TActorIterator<AChaseHookPoint> It(GetWorld()); It; ++It)
	{
		AChaseHookPoint* Hook = *It;
		const FVector ToHook = Hook->GetAnchor() - Body;
		const float Distance = ToHook.Size();
		const float Dot = FVector::DotProduct(View.GetSafeNormal2D(), ToHook.GetSafeNormal2D());
		const bool bReady = Hook != LastHook.Get() || HookCooldown <= 0.f;
		if (!bReady || Distance > Tuning->GrappleRange || Distance < HookMinDistance || ToHook.Z < HookMinHeight || Dot < MinDot)
		{
			continue;
		}
		const float Score = Dot - 0.3f * Distance / Tuning->GrappleRange;
		if (Score > BestScore && !GetWorld()->LineTraceTestByChannel(Body, Hook->GetAnchor(), ECC_Visibility, Params))
		{
			Best = Hook;
			BestScore = Score;
		}
	}
	SetHookTarget(Best);
}

// --- Reactions ---------------------------------------------------------------

void AChaseHero::HandleStomp(float Charge)
{
	Trauma = FMath::Min(1.f, Trauma + 0.45f + 0.5f * Charge);
	LandLeft = DipDepth = 0.f;
	StompLag = Tuning->StompCameraLag * (0.4f + 0.6f * Charge);

	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	Chunks.Reset(ChunkCount);
	Debris->ClearInstances();
	for (int32 Index = 0; Index < ChunkCount; ++Index)
	{
		const float Turn = UE_TWO_PI * (Index + FMath::FRand() * 0.6f) / ChunkCount;
		const FVector Out(FMath::Cos(Turn), FMath::Sin(Turn), 0.f);
		FChunk Chunk;
		Chunk.Location = Feet + Out * 60.f;
		Chunk.Velocity = Out * FMath::FRandRange(900.f, 2600.f) * (0.4f + Charge) + FVector(0.f, 0.f, FMath::FRandRange(900.f, 3000.f) * (0.4f + Charge));
		Chunk.Size = FMath::FRandRange(0.07f, 0.35f);
		Chunks.Add(Chunk);
		Debris->AddInstance(FTransform(FRotator::ZeroRotator, Chunk.Location, FVector(Chunk.Size)), true);
	}
	ChunkLife = ChunkSeconds;
	BurstDust(18 + FMath::RoundToInt32(14.f * Charge), 1.f + Charge, FVector::ZeroVector);
}

void AChaseHero::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);
	if (bWaitingToStomp || FallSpeed < LandMinFall)
	{
		return;
	}
	SinkFall = FMath::Min(ImpactSpeed, CameraSinkFall);
	SinkAge = 0.f;
	if (!IsSteering())
	{
		// Only a planted landing shakes the view. Running on, the camera has to stay smooth.
		Trauma = FMath::Min(1.f, Trauma + FMath::Clamp(FallSpeed / 12000.f, 0.f, 0.4f));
	}
	const float Hard = FMath::Clamp((FallSpeed - LandMinFall) / (LandDeepFall - LandMinFall), 0.f, 1.f);
	if (IsSteering())
	{
		// He keeps his speed and runs straight out of it. Only his knees show how hard the landing was.
		DipDepth = FMath::Lerp(DipLight, DipDeep, Hard);
		DipAge = 0.f;
		BurstDust(4 + FMath::RoundToInt32(5.f * Hard), 0.35f + 0.25f * Hard, ChaseMovement->Velocity * 0.12f);
	}
	else if (LandPoses.IsValidIndex(LandDepth) && LandPoses[LandDepth])
	{
		if (Pose != EHeroPose::Land)
		{
			LandStart = LandTouch;
		}
		LandLeft = LandPoses[LandDepth]->GetPlayLength() - LandTouch - LandClipTail;
		BurstDust(5 + FMath::RoundToInt32(27.f * Hard), 0.6f + 0.8f * Hard, ChaseMovement->Velocity * 0.12f);
	}
}

bool AChaseHero::IsSteering() const
{
	return ChaseMovement->GetCurrentAcceleration().SizeSquared2D() > 1.f;
}

float AChaseHero::GetTimeToGround() const
{
	const FVector Speed = ChaseMovement->Velocity;
	const FVector Path = Speed * LandReach + FVector(0.f, 0.f, 0.5f * ChaseMovement->GetGravityZ() * FMath::Square(LandReach));
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseLand), false, this);
	const FVector From = GetActorLocation();
	const bool bHit = GetWorld()->SweepSingleByChannel(Hit, From, From + Path, FQuat::Identity, ECC_Pawn, GetCapsuleComponent()->GetCollisionShape(), Params);
	return bHit && ChaseMovement->IsWalkable(Hit) ? Hit.Time * LandReach : -1.f;
}

float AChaseHero::GetDip() const
{
	if (DipAge < DipDown)
	{
		return DipDepth * FMath::InterpEaseOut(0.f, 1.f, DipAge / DipDown, 2.f);
	}
	return DipDepth * (1.f - FMath::SmoothStep(0.f, DipUp, DipAge - DipDown));
}

float AChaseHero::GetCameraSink() const
{
	// The camera arm alone stops within a tenth of a second. This is the difference between that and a slower spring
	// that starts at the same place and speed, so the camera rides on down a little and eases back.
	const float Soft = (1.f / CameraFollow + (CameraSettle / CameraFollow - 1.f) * SinkAge) * FMath::Exp(-CameraSettle * SinkAge);
	return SinkFall * (Soft - FMath::Exp(-CameraFollow * SinkAge) / CameraFollow);
}

void AChaseHero::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bSetStartView && Controller)
	{
		// Done here because the game mode resets the view after BeginPlay. Low behind him, looking up at where he is about to go.
		bSetStartView = false;
		Controller->SetControlRotation(FRotator(bWaitingToStomp ? KneelViewPitch : 0.f, GetActorRotation().Yaw, 0.f));
	}
	if (!ChaseMovement->IsMovingOnGround())
	{
		ImpactSpeed = FMath::Max(0.f, -ChaseMovement->Velocity.Z);
		FallSpeed = ImpactSpeed > 0.f ? FMath::Max(FallSpeed, ImpactSpeed) : 0.f;
	}
	else
	{
		FallSpeed = 0.f;
	}
	if (ChaseMovement->IsGrappling())
	{
		HookCooldown = HookRegrabDelay;
	}
	else
	{
		HookCooldown = FMath::Max(0.f, HookCooldown - DeltaSeconds);
		FindHookTarget();
	}
	UpdateCamera(DeltaSeconds);
	UpdatePose(DeltaSeconds);
	UpdateRope();
	UpdateDebris(DeltaSeconds);
	UpdateDust(DeltaSeconds);
}

void AChaseHero::UpdateCamera(float DeltaSeconds)
{
	const float Fast = FMath::Clamp(ChaseMovement->Velocity.Size() / Tuning->CameraFastSpeed, 0.f, 1.f);
	const float Squeeze = 1.f - 0.25f * ChaseMovement->GetCharge();
	const float Distance = bWaitingToStomp ? 430.f : FMath::Lerp(Tuning->CameraDistance, Tuning->CameraDistanceFast, Fast) * Squeeze;
	const bool bSwinging = ChaseMovement->IsGrappling();
	CameraArm->TargetArmLength = Ease(CameraArm->TargetArmLength, bSwinging ? Tuning->SwingCameraDistance : Distance, 5.f, DeltaSeconds);
	CameraArm->SocketOffset.Y = Ease(CameraArm->SocketOffset.Y, bSwinging ? Tuning->SwingCameraSide : 0.f, 4.f, DeltaSeconds);
	Camera->SetFieldOfView(Ease(Camera->FieldOfView, FMath::Lerp(Tuning->FieldOfView, Tuning->FieldOfViewFast, Fast), 6.f, DeltaSeconds));

	SinkAge += DeltaSeconds;
	Camera->SetRelativeLocation(CameraArm->GetSocketRotation(USpringArmComponent::SocketName).UnrotateVector(FVector(0.f, 0.f, GetCameraSink())));

	StompLag = Ease(StompLag, 0.f, bSwinging ? 14.f : 3.f, DeltaSeconds);
	CameraArm->CameraLagMaxDistance = (bSwinging ? CameraLagSwing : CameraLagNormal) + StompLag;
	CameraArm->CameraLagSpeed = FMath::Lerp(CameraFollow, 1.2f, FMath::Clamp(StompLag / FMath::Max(Tuning->StompCameraLag, 1.f), 0.f, 1.f));

	Trauma = FMath::Max(0.f, Trauma - DeltaSeconds * 1.6f);
	const float Shake = FMath::Square(Trauma) * Tuning->ShakeAmount;
	const float Time = GetWorld()->GetTimeSeconds() * 22.f;
	Camera->SetRelativeRotation(FRotator(
		FMath::PerlinNoise1D(Time) * 5.f * Shake,
		FMath::PerlinNoise1D(Time + 100.f) * 5.f * Shake,
		FMath::PerlinNoise1D(Time + 200.f) * 7.f * Shake));
}

void AChaseHero::PlayPose(EHeroPose NewPose, float Rate)
{
	UAnimInstance* Anim = GetMesh()->GetAnimInstance();
	if (!Anim)
	{
		return;
	}
	if (NewPose != Pose)
	{
		Pose = NewPose;
		UAnimSequence* Sequence = nullptr;
		switch (NewPose)
		{
		case EHeroPose::Kneel:	Sequence = KneelPose; break;
		case EHeroPose::Crouch:	Sequence = CrouchPose; break;
		case EHeroPose::Sprint:	Sequence = SprintPose; break;
		case EHeroPose::Air:	Sequence = AirPose; break;
		case EHeroPose::Land:	Sequence = LandPoses.IsValidIndex(LandDepth) ? LandPoses[LandDepth].Get() : nullptr; break;
		case EHeroPose::Swing:	Sequence = SwingPose; break;
		case EHeroPose::Stand:	Sequence = StandPose; break;
		case EHeroPose::HandsBack:	Sequence = HandsBackPose; break;
		case EHeroPose::Rest:	Sequence = RestPose; break;
		default:				break;
		}
		if (Sequence)
		{
			const int32 Loops = NewPose == EHeroPose::Land || NewPose == EHeroPose::Swing || NewPose == EHeroPose::HandsBack ? 1 : MAX_int32;
			const float BlendIn = NewPose == EHeroPose::Rest || NewPose == EHeroPose::HandsBack ? RestBlend : NewPose == EHeroPose::Stand ? StandBlend : PoseBlend;
			float StartAt = 0.f;
			switch (NewPose)
			{
			case EHeroPose::Kneel:	StartAt = KneelStart; break;
			case EHeroPose::Air:	StartAt = GetAirRunStart(Sequence); break;
			case EHeroPose::Land:	StartAt = LandStart; break;
			case EHeroPose::Sprint:	StartAt = RunStart; break;
			default:				break;
			}
			Anim->PlaySlotAnimationAsDynamicMontage(Sequence, PoseSlot, BlendIn, PoseBlend, Rate, Loops, -1.f, StartAt);
		}
		else
		{
			Anim->StopSlotAnimation(PoseBlend, PoseSlot);
		}
	}
	else if (UAnimMontage* Montage = Anim->GetCurrentActiveMontage())
	{
		Anim->Montage_SetPlayRate(Montage, Rate);
	}
}

float AChaseHero::GetAirRunStart(const UAnimSequence* Sequence) const
{
	// The clip opens with the right leg reaching forward. If his left foot is ahead at take-off, start half a loop later so the stride carries on.
	const FVector Feet = GetMesh()->GetSocketLocation(TEXT("foot_l")) - GetMesh()->GetSocketLocation(TEXT("foot_r"));
	return FVector::DotProduct(Feet, GetActorForwardVector()) > 0.f ? Sequence->GetPlayLength() * 0.5f : 0.f;
}

void AChaseHero::UpdatePose(float DeltaSeconds)
{
	LandLeft = FMath::Max(0.f, LandLeft - DeltaSeconds);
	DipAge += DeltaSeconds;
	if (IsSteering() || ChaseMovement->IsCharging() || !ChaseMovement->IsMovingOnGround())
	{
		LandLeft = 0.f;		// any move breaks him out of the landing at once
	}
	RunStart = 0.f;
	const float Speed = ChaseMovement->Velocity.Size();
	const float FlatSpeed = ChaseMovement->Velocity.Size2D();
	const EChaseMove MoveNow = ChaseMovement->GetChaseMove();
	const float SprintRate = FMath::Clamp(Speed / SprintAnimSpeed, 0.75f, MaxRunRate);	// long strides at speed, not a blur of feet

	JumpRise = ChaseMovement->IsFalling() ? FMath::Max(JumpRise, ChaseMovement->Velocity.Z) : 0.f;

	if (FlatSpeed > StandSpeed || !ChaseMovement->IsMovingOnGround() || ChaseMovement->IsCharging())
	{
		StillTime = 0.f;
	}

	FQuat WantedTilt = FQuat::Identity;
	if (bWaitingToStomp)
	{
		PlayPose(EHeroPose::Kneel, 0.05f);
	}
	else if (MoveNow == EChaseMove::WallRun)
	{
		PlayPose(EHeroPose::Sprint, SprintRate);
		const float Side = FVector::DotProduct(ChaseMovement->GetWallNormal(), GetActorRightVector());
		WantedTilt = FRotator(0.f, 0.f, 28.f * FMath::Sign(Side)).Quaternion();
	}
	else if (MoveNow == EChaseMove::WallClimb)
	{
		PlayPose(EHeroPose::Sprint, SprintRate);
		WantedTilt = FRotator(62.f, 0.f, 0.f).Quaternion();
	}
	else if (MoveNow == EChaseMove::Grapple)
	{
		// The clip is not played, it is scrubbed: his legs follow where he is on the arc.
		PlayPose(EHeroPose::Swing, 0.001f);
		SwingPhase = Ease(SwingPhase, FMath::Clamp(ChaseMovement->GetSwingPhase() * SwingPoseGain, -1.f, 1.f), 12.f, DeltaSeconds);
		UAnimInstance* Anim = GetMesh()->GetAnimInstance();
		if (UAnimMontage* Montage = Anim ? Anim->GetCurrentActiveMontage() : nullptr)
		{
			Anim->Montage_SetPosition(Montage, (SwingPhase * 0.5f + 0.5f) * SwingClipEnd);
		}
		const FVector RopeUp = GetActorQuat().UnrotateVector((ChaseMovement->GetAnchor() - GetActorLocation()).GetSafeNormal());
		WantedTilt = FQuat::FindBetweenNormals(FVector::UpVector, RopeUp);
	}
	else if (!ChaseMovement->IsMovingOnGround())
	{
		const float ToGround = ChaseMovement->Velocity.Z < -LandMinFall ? GetTimeToGround() : -1.f;
		if (ToGround < 0.f)
		{
			PlayPose(EHeroPose::Air, 1.f);
		}
		else if (IsSteering())
		{
			// Whichever foot is ahead reaches down, and the run is timed so it meets the ground as he does.
			if (SprintPose && Pose != EHeroPose::Sprint)
			{
				const FVector Feet = GetMesh()->GetSocketLocation(TEXT("foot_l")) - GetMesh()->GetSocketLocation(TEXT("foot_r"));
				const bool bLeftAhead = FVector::DotProduct(Feet, GetActorForwardVector()) > 0.f;
				const float Length = SprintPose->GetPlayLength();
				RunStart = FMath::Fmod((RunTouch + (bLeftAhead ? 0.5f : 0.f) + 1.f) * Length - ToGround * SprintRate, Length);
			}
			PlayPose(EHeroPose::Sprint, SprintRate);
		}
		else
		{
			if (Pose != EHeroPose::Land)
			{
				const float Hard = FMath::Clamp((-ChaseMovement->Velocity.Z - LandLightFall) / (LandDeepFall - LandLightFall), 0.f, 1.f);
				LandDepth = FMath::RoundToInt32(Hard * FMath::Max(0, LandPoses.Num() - 1));
				LandStart = FMath::Max(0.f, LandTouch - ToGround);
			}
			PlayPose(EHeroPose::Land, 1.f);
		}
		// Tipped back at take-off, upright at the top, leaning into the landing.
		const float Through = FMath::Clamp((JumpRise - ChaseMovement->Velocity.Z) / (2.f * FMath::Max(JumpRise, JumpRiseMin)), 0.f, 1.f);
		WantedTilt = FRotator(FMath::Lerp(JumpLeanStart, JumpLeanEnd, Through), 0.f, 0.f).Quaternion();
	}
	else if (LandLeft > 0.f)
	{
		PlayPose(EHeroPose::Land, 1.f);
	}
	else if (ChaseMovement->IsCharging() && FlatSpeed < 500.f)
	{
		PlayPose(EHeroPose::Crouch, 1.f);
	}
	else if (FlatSpeed > RunPoseSpeed)
	{
		PlayPose(EHeroPose::Sprint, SprintRate);
	}
	else if (FlatSpeed < StandSpeed)
	{
		StillTime += DeltaSeconds;
		const float HandsBackEnd = RestAfter + (HandsBackPose ? HandsBackPose->GetPlayLength() - HandsBackTail : 0.f);
		PlayPose(!RestPose || StillTime <= RestAfter ? EHeroPose::Stand : StillTime < HandsBackEnd ? EHeroPose::HandsBack : EHeroPose::Rest, 1.f);
	}
	else
	{
		PlayPose(EHeroPose::Default, 1.f);
	}

	BodyTilt = FQuat::Slerp(BodyTilt, WantedTilt, 1.f - FMath::Exp(-10.f * DeltaSeconds));
	GetMesh()->SetRelativeRotation(BodyTilt * GetBaseRotationOffset());

	// Undo the tilt at the head. On a rope or straight up a wall he looks where his body goes.
	const bool bLookWithBody = MoveNow == EChaseMove::Grapple || MoveNow == EChaseMove::WallClimb;
	HeadLevel = Ease(HeadLevel, bLookWithBody ? 0.f : 1.f, 10.f, DeltaSeconds);
	if (UChaseHeroMesh* Body = Cast<UChaseHeroMesh>(GetMesh()))
	{
		const FQuat Base = GetBaseRotationOffset();
		Body->SetLandingDip(ChaseMovement->IsMovingOnGround() ? GetDip() : 0.f);
		Body->SetHeadTurn(FQuat::Slerp(FQuat::Identity, Base.Inverse() * BodyTilt.Inverse() * Base, HeadLevel));
	}
}

void AChaseHero::UpdateRope()
{
	const bool bShow = ChaseMovement->IsGrappling();
	if (Rope->IsVisible() != bShow)
	{
		Rope->SetVisibility(bShow);
	}
	if (bShow)
	{
		const FVector Hand = GetMesh()->GetSocketLocation(TEXT("middle_01_r"));
		const FVector Line = ChaseMovement->GetAnchor() - Hand;
		const FVector Tail = Hand - Line.GetSafeNormal() * RopeTail;
		const FVector Whole = ChaseMovement->GetAnchor() - Tail;
		Rope->SetWorldLocationAndRotation(Tail + Whole * 0.5f, FRotationMatrix::MakeFromZ(Whole).ToQuat());
		Rope->SetWorldScale3D(FVector(RopeRadius / 50.f, RopeRadius / 50.f, Whole.Size() / 100.f));
	}
}

void AChaseHero::UpdateDebris(float DeltaSeconds)
{
	if (ChunkLife <= 0.f)
	{
		return;
	}
	ChunkLife -= DeltaSeconds;
	if (ChunkLife <= 0.f)
	{
		Debris->ClearInstances();
		Chunks.Reset();
		return;
	}
	const float Shrink = FMath::Clamp(ChunkLife / (ChunkSeconds * 0.4f), 0.f, 1.f);
	for (int32 Index = 0; Index < Chunks.Num(); ++Index)
	{
		FChunk& Chunk = Chunks[Index];
		Chunk.Velocity.Z -= 2600.f * DeltaSeconds;
		Chunk.Location += Chunk.Velocity * DeltaSeconds;
		Debris->UpdateInstanceTransform(Index, FTransform(Chunk.Velocity.Rotation(), Chunk.Location, FVector(Chunk.Size * Shrink)), true, Index == Chunks.Num() - 1, true);
	}
}

// --- Dust --------------------------------------------------------------------

void AChaseHero::BurstDust(int32 Count, float Power, const FVector& Drift)
{
	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	for (int32 Index = 0; Index < Count; ++Index)
	{
		const float Angle = UE_TWO_PI * (Index + FMath::FRand() * 0.8f) / Count;
		const FVector Out(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
		FPuff Puff;
		Puff.Location = Feet + Out * FMath::FRandRange(20.f, 55.f) + FVector(0.f, 0.f, 10.f);
		Puff.Velocity = Out * FMath::FRandRange(250.f, 700.f) * (0.5f + 0.35f * Power) + FVector(0.f, 0.f, FMath::FRandRange(20.f, 160.f) * Power) + Drift;
		Puff.Size = FMath::FRandRange(35.f, 65.f) * (0.7f + 0.5f * Power);
		Puff.Age = 0.f;
		Puff.Life = FMath::FRandRange(0.7f, 1.3f) * (0.8f + 0.3f * Power);
		Puff.Seed = FMath::FRand();
		Puffs.Add(Puff);
	}
}

void AChaseHero::UpdateDust(float DeltaSeconds)
{
	if (Puffs.IsEmpty() && Dust->GetInstanceCount() == 0)
	{
		return;
	}
	Puffs.RemoveAll([DeltaSeconds](FPuff& Puff)
	{
		Puff.Age += DeltaSeconds;
		return Puff.Age >= Puff.Life;
	});
	while (Dust->GetInstanceCount() > Puffs.Num())
	{
		Dust->RemoveInstance(Dust->GetInstanceCount() - 1);
	}
	const FVector Eye = Camera->GetComponentLocation();
	for (int32 Index = 0; Index < Puffs.Num(); ++Index)
	{
		FPuff& Puff = Puffs[Index];
		Puff.Velocity *= FMath::Exp(-DustDrag * DeltaSeconds);
		Puff.Location += Puff.Velocity * DeltaSeconds;
		const float Through = Puff.Age / Puff.Life;
		const float Size = Puff.Size * (1.f + 2.2f * FMath::Sqrt(Through));
		// The plane faces up its own Z, so point that at the camera and spin each puff a little differently.
		const FQuat Face = FRotationMatrix::MakeFromZX(Eye - Puff.Location, FVector::UpVector).ToQuat() * FQuat(FVector::ZAxisVector, Puff.Seed * UE_TWO_PI + Through * 0.5f);
		const FTransform Place(Face, Puff.Location + FVector(0.f, 0.f, Size * 0.25f), FVector(Size / 100.f));
		if (Index >= Dust->GetInstanceCount())
		{
			Dust->AddInstance(Place, true);
		}
		else
		{
			Dust->UpdateInstanceTransform(Index, Place, true, false, true);
		}
		Dust->SetCustomDataValue(Index, 0, (1.f - Through) * FMath::Min(1.f, Puff.Age / 0.04f), false);
		Dust->SetCustomDataValue(Index, 1, Puff.Seed, false);
	}
	Dust->MarkRenderStateDirty();
}