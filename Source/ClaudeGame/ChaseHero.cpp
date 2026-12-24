#include "ChaseHero.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "ChaseCameraArm.h"
#include "ChaseHeroMesh.h"
#include "ChaseHookPoint.h"
#include "ChaseMovementComponent.h"
#include "ChaseMoveTuning.h"
#include "ChaseCoat.h"
#include "ChaseGameMode.h"
#include "GroomAsset.h"
#include "GroomComponent.h"
#include "ChaseWeather.h"
#include "ClaudeGame.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Camera/PlayerCameraManager.h"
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
#include "Kismet/KismetSystemLibrary.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FName PoseSlot(TEXT("DefaultSlot"));
	constexpr float PoseBlend = 0.14f;
	constexpr float KneelStart = 2.6f;			// seconds into the clip where he is fully down on one knee
	constexpr float KneelViewPitch = 9.f;		// degrees, looking up from behind him
	constexpr float HairTeleport = 400.f;		// cm in one frame: he was put somewhere else
	constexpr float HairLag = 0.06f;			// s for the air round his head to follow a change of speed
	constexpr float KneelViewTurn = 12.f;		// degrees he can look to either side before the first stomp
	constexpr float CameraLagNormal = 260.f;	// cm
	constexpr float CameraLagSwing = 110.f;		// cm
	constexpr float SprintAnimSpeed = 900.f;	// ground speed at which the sprint clip looks right at rate 1
	constexpr float MaxRunRate = 1.f;			// the clip is his real stride, 0.61 s, so never faster than the film
	constexpr float JumpLeanStart = 10.f;		// degrees tipped back at take-off
	constexpr float JumpLeanEnd = -5.f;			// degrees; negative is forward, reached as he lands
	constexpr float JumpRiseMin = 600.f;		// cm/s; stops tiny hops and falls from snapping through the lean
	constexpr float AirRateRising = 1.25f;		// fastest his legs go on the way up, so the leap still floats
	constexpr float AirRateMax = 2.2f;			// and on the way down, finishing the last step
	constexpr float AirRateMin = 0.8f;
	constexpr float AirLookAhead = 3.f;			// seconds of flight checked for ground
	constexpr float AirLookStep = 0.06f;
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
	constexpr float WaterDrag = 1.2f;			// drops keep their speed and fall back down
	constexpr float WaterFall = 980.f;			// cm/s2, real gravity
	constexpr float DropShutter = 0.011f;		// s of flight each drop is drawn over
	constexpr float BlastSpeed = 5200.f;		// cm/s of the mist torn off the wave at a full charge; the air slows it at once
	constexpr int32 BlastClouds = 110;
	constexpr float LandBlast = 0.45f;			// share of a full stomp for the hardest planted landing
	constexpr float LandShed = 0.5f;			// s that water streams off his legs after a jump or a landing
	constexpr float LandAhead = 35.f;			// cm in front of him that the water is pushed from: his boots come down ahead of his weight
	constexpr float JumpKick = 250.f;			// cm/s upwards; slower than this he only ran off an edge
	constexpr float ShedSeconds = 1.1f;		// how long water streams off him after a stomp
	constexpr float ShedRate = 2200.f;			// drops per second at a full charge
	constexpr float StepSpeed = 250.f;			// cm/s; slower steps throw up no water
	constexpr float StepHeight = 17.f;			// cm from the floor to the foot bone when that foot is down
	const FName FootBones[] = { TEXT("foot_l"), TEXT("foot_r") };
	const FName ToeBones[] = { TEXT("ball_l"), TEXT("ball_r") };
	constexpr float PlowFull = 900.f;			// cm/s of a slide that pushes the water as hard as it can
	constexpr float PlowStop = 45.f;
	constexpr float PlowRate = 5.5f;			// drops for each cm a foot slides through a full puddle
	constexpr float ToeReach = 9.f;				// cm from the ball of the foot to the tip of the shoe
	constexpr float WaterLevel = -160.f;		// cm; the river and the sea
	constexpr float SoakDark = 0.45f;			// s from the splash to black
	constexpr float SoakBack = 0.75f;			// and until he stands on dry ground again
	constexpr float DryEvery = 0.4f;			// s between two places that are remembered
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
	constexpr float GrabBuffer = 0.35f;			// seconds; pressing this early still grabs
	constexpr float GrabReachTime = 0.22f;		// seconds from first touch to a firm hold
	constexpr float ArmUpTime = 0.3f;			// seconds before that he raises his arm for it
	constexpr float HangSwingSpeed = 3.2f;		// how fast his body swings under the bar, radians per second
	constexpr float HangSwingFade = 0.55f;		// 1/s
	constexpr float HangSwingMax = 58.f;		// degrees
	constexpr float HangSwingPerSpeed = 58.f / 3500.f;	// degrees per cm/s he arrives with
	constexpr float HangCameraDistance = 900.f;	// cm, far enough back to see the helicopter above him
	constexpr float HangSway = 0.35f;			// how far his legs swing, 0 to 1
	const FVector HangReach(0.f, 0.f, 110.f);	// cm from his middle to his raised hand, before the pose has settled
	const FVector FeetPoint(0.f, 0.f, -92.f);	// the body tilts about here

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
	SpawnCollisionHandlingMethod = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;	// the engine's own nudge puts him under the pavement
	bUseControllerRotationYaw = false;

	CameraArm = CreateDefaultSubobject<UChaseCameraArm>(TEXT("CameraArm"));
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
	Dust->SetNumCustomDataFloats(3);			// how solid, which cloud shape, and 1 for a drop
	Dust->SetStaticMesh(Plane.Object);

	Coat = CreateDefaultSubobject<UChaseCoat>(TEXT("Coat"));
	Coat->SetupAttachment(RootComponent);
	Hair = CreateDefaultSubobject<UGroomComponent>(TEXT("Hair"));
	Hair->SetupAttachment(GetMesh());
}

void AChaseHero::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	StartTransform = DryPlace = DryPlaceNext = GetActorTransform();		// before BeginPlay: the chase may restart him in its own
}

void AChaseHero::BeginPlay()
{
	Super::BeginPlay();
	if (!Tuning)
	{
		UE_LOG(LogChase, Error, TEXT("%s has no Tuning asset. Using the built-in defaults."), *GetName());
		Tuning = NewObject<UChaseMoveTuning>(this);
	}
	if (CoatShape)
	{
		Coat->Wear(GetMesh(), CoatShape);
	}
	const USkeletalMesh* Body = GetMesh()->GetSkeletalMeshAsset();
	if (const int32 Head = Body ? Body->GetRefSkeleton().FindBoneIndex(TEXT("head")) : INDEX_NONE; HairGroom && Head != INDEX_NONE)
	{
		const FTransform Rest = FAnimationRuntime::GetComponentSpaceTransformRefPose(Body->GetRefSkeleton(), Head);
		Hair->AttachToComponent(GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, TEXT("head"));
		Hair->SetRelativeTransform(FTransform(HairOffset).GetRelativeTransform(Rest));		// his scalp does not move, so the roots can ride on the head bone
		FHairSimulationSettings& Sway = Hair->SimulationSettings;
		Sway.bOverrideSettings = true;
		Sway.SolverSettings.bEnableSimulation = true;
		Sway.SimulationSetup.bLocalSimulation = true;		// worked out around his head, so sprinting far from the world's centre stays exact
		Sway.SimulationSetup.LocalBone = TEXT("head");
		Sway.SimulationSetup.TeleportDistance = 400.f;
		Sway.SimulationSetup.LinearVelocityScale = 0.f;		// MoveHair blows it instead
		Sway.SimulationSetup.AngularVelocityScale = 0.f;
		Sway.MaterialConstraints.CollisionRadius = 0.1f;
		Hair->ResetCollisionComponents();
		Hair->AddCollisionComponent(GetMesh());
		Hair->SetGroomAsset(HairGroom);
		Hair->SetTickGroup(TG_PostUpdateWork);		// after his pose and place are final, or it is drawn a frame behind his head
		Hair->AddTickPrerequisiteActor(this);
		for (int32 i = 0; HairMaterial && i < Hair->GetNumMaterials(); ++i)
		{
			Hair->SetMaterial(i, HairMaterial);
		}
	}
	ChaseMovement->ApplyTuning(Tuning);
	ChaseMovement->OnStompLaunch.AddUObject(this, &AChaseHero::HandleStomp);
	Camera->SetFieldOfView(Tuning->FieldOfView);
	const TActorIterator<AChaseWeather> Storm(GetWorld());
	Weather = Storm ? *Storm : nullptr;
	if (Weather.IsValid() && Weather->GetSprayMaterial())
	{
		Dust->SetMaterial(0, Weather->GetSprayMaterial());
		if (Weather->ChunkMesh)
		{
			Debris->SetStaticMesh(Weather->ChunkMesh);
		}
	}
	else if (DustMaterial)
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
	QuitAction = MakeAction(TEXT("IA_ChaseQuit"), EInputActionValueType::Boolean);
	QualityAction = MakeAction(TEXT("IA_ChaseQuality"), EInputActionValueType::Boolean);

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
#if !WITH_EDITOR		// in the editor these keys are the editor's own
	InputMap->MapKey(QuitAction, EKeys::Escape);
	InputMap->MapKey(QualityAction, EKeys::F2);
#endif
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
	Input->BindAction(QuitAction, ETriggerEvent::Started, this, &AChaseHero::Quit);
	Input->BindAction(QualityAction, ETriggerEvent::Started, this, &AChaseHero::ChangeQuality);
}

void AChaseHero::Quit()
{
	UKismetSystemLibrary::QuitGame(this, Cast<APlayerController>(Controller), EQuitPreference::Quit, false);
}

void AChaseHero::ChangeQuality()
{
	if (AChaseGameMode* Mode = GetWorld()->GetAuthGameMode<AChaseGameMode>())
	{
		Mode->NextQuality();
	}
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

void AChaseHero::FaceTheChase()
{
	if (!bWaitingToStomp || !Controller)
	{
		return;
	}
	FRotator View = Controller->GetControlRotation();
	const float Ahead = StartTransform.Rotator().Yaw;
	const float Off = FMath::FindDeltaAngleDegrees(Ahead, View.Yaw);
	if (FMath::Abs(Off) > KneelViewTurn)
	{
		View.Yaw = Ahead + FMath::Clamp(Off, -KneelViewTurn, KneelViewTurn);
		Controller->SetControlRotation(View);
	}
}

void AChaseHero::PressLaunch()
{
	if (bWaitingToStomp)
	{
		FaceTheChase();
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
	if (bWaitingToStomp || bHanging)
	{
		return;
	}
	if (GrabBar.IsValid())
	{
		bReaching = true;
		return;
	}
	GrabWish = GrabBuffer;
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
	if (RestartInstead.IsBound() && RestartInstead.Execute())
	{
		return;
	}
	ClearMoves();
	SetActorTransform(StartTransform, false, nullptr, ETeleportType::ResetPhysics);
	bWaitingToStomp = bStartKneeling;
	if (Controller)
	{
		Controller->SetControlRotation(FRotator(bWaitingToStomp ? KneelViewPitch : -8.f, StartTransform.Rotator().Yaw, 0.f));
	}
	OnRestart.Broadcast();
}

void AChaseHero::RestartAt(const FTransform& Place)
{
	ClearMoves();
	bWaitingToStomp = false;
	SetActorTransform(Place, false, nullptr, ETeleportType::ResetPhysics);
	ChaseMovement->Velocity = Place.GetUnitAxis(EAxis::X) * Tuning->JogSpeed;
	if (Controller)
	{
		Controller->SetControlRotation(FRotator(-4.f, Place.Rotator().Yaw, 0.f));
	}
}

void AChaseHero::ClearMoves()
{
	ChaseMovement->ResetMoves();
	Trauma = LandLeft = DipDepth = FallSpeed = SinkFall = HookCooldown = StompLag = GrabWish = 0.f;
	SetHookTarget(nullptr);
	GrabBar = nullptr;
	bHanging = bReaching = false;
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
	if (bHanging)
	{
		return TEXT("Hang");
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

// --- Hanging from the helicopter ---------------------------------------------

FVector AChaseHero::GetReachPoint() const
{
	return GetActorLocation() + HangReach;
}

void AChaseHero::SetGrabBar(USceneComponent* Bar, float Reach)
{
	if (bHanging)
	{
		return;
	}
	GrabBar = Bar;
	GrabReach = Reach;
	bReaching = Bar && (bReaching || GrabWish > 0.f);
}

void AChaseHero::StartHanging()
{
	bHanging = true;
	bReaching = false;
	GrabAge = -GetWorld()->GetDeltaSeconds();	// this frame's flight is already done
	GrabFrom = GetActorLocation();
	GrabSpeed = ChaseMovement->Velocity;
	HandOffset = HangReach - FeetPoint;
	SetHookTarget(nullptr);
	ChaseMovement->StopMovementImmediately();
	ChaseMovement->SetMovementMode(MOVE_None);
}

void AChaseHero::UpdateHanging(float DeltaSeconds)
{
	const USceneComponent* Bar = GrabBar.Get();
	if (!Bar)
	{
		bHanging = false;
		ChaseMovement->SetMovementMode(MOVE_Falling);
		return;
	}
	GrabAge += DeltaSeconds;
	const FRotator Facing(0.f, FMath::RInterpTo(GetActorRotation(), FRotator(0.f, Bar->GetComponentRotation().Yaw, 0.f), DeltaSeconds, 5.f).Yaw, 0.f);

	// Where his hand is on the untilted body settles as the pose blends in. The swing is then put back exactly, so the hand stays on the bar.
	const FVector Hand = GetActorQuat().UnrotateVector(GetMesh()->GetSocketLocation(TEXT("middle_01_r")) - GetActorLocation());
	HandOffset = FMath::Lerp(HandOffset, BodyTilt.UnrotateVector(Hand - FeetPoint), 1.f - FMath::Exp(-10.f * DeltaSeconds));
	const FVector Held = Bar->GetComponentLocation() - Facing.RotateVector(FeetPoint + BodyTilt.RotateVector(HandOffset));

	// He flies on at his own speed while the hand closes the last bit.
	const float Hold = FMath::SmoothStep(0.f, 1.f, FMath::Clamp(GrabAge / GrabReachTime, 0.f, 1.f));
	const FVector Flying = GrabFrom + GrabSpeed * FMath::Min(GrabAge, GrabReachTime) * (1.f - 0.5f * GrabAge / GrabReachTime);
	// Not a teleport: that would tell the renderer he stands still, and motion blur would smear him as if he shook.
	SetActorLocationAndRotation(Hold < 1.f ? FMath::Lerp(Flying, Held, Hold) : Held, Facing, false, nullptr, ETeleportType::None);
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
		Chunk.Size = FMath::Lerp(0.02f, 0.16f, FMath::Cube(FMath::FRand()));		// mostly grit
		Chunks.Add(Chunk);
		Debris->AddInstance(FTransform(FRotator::ZeroRotator, Chunk.Location, FVector(Chunk.Size)), true);
	}
	ChunkLife = ChunkSeconds;
	if (Weather.IsValid())
	{
		BlastWater(Feet, 0.4f + 0.6f * Charge);
		ShedLeft = ShedSeconds;
		ShedPower = 0.4f + 0.6f * Charge;
	}
	else
	{
		BurstDust(18 + FMath::RoundToInt32(14.f * Charge), 1.f + Charge, FVector::ZeroVector);
	}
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
		if (Weather.IsValid())
		{
			const FVector Sole = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
			Weather->Land(Sole + ChaseMovement->Velocity.GetSafeNormal2D() * LandAhead, Hard);
			Shed(LandShed, FMath::Lerp(0.08f, 0.24f, Hard) * AChaseWeather::GetWater(Sole));
		}
		else
		{
			BurstDust(4 + FMath::RoundToInt32(5.f * Hard), 0.35f + 0.25f * Hard, ChaseMovement->Velocity * 0.12f);
		}
	}
	else if (LandPoses.IsValidIndex(LandDepth) && LandPoses[LandDepth])
	{
		if (Pose != EHeroPose::Land)
		{
			LandStart = LandTouch;
		}
		LandLeft = LandPoses[LandDepth]->GetPlayLength() - LandTouch - LandClipTail;
		if (Weather.IsValid())
		{
			BlastWater(GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight()), LandBlast * (0.35f + 0.65f * Hard));
		}
		else
		{
			BurstDust(5 + FMath::RoundToInt32(27.f * Hard), 0.6f + 0.8f * Hard, ChaseMovement->Velocity * 0.12f);
		}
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

void AChaseHero::StepFlight(FVector& Place, FVector& Speed, float Step) const
{
	const float Before = Speed.Z;
	Speed.Z = FMath::Max(Before - Tuning->GetRiseGravity() * (Before < 0.f ? Tuning->FallGravity : 1.f) * Step, -Tuning->MaxFallSpeed);
	Place += FVector(Speed.X, Speed.Y, 0.5f * (Before + Speed.Z)) * Step;
}

float AChaseHero::GetAirTimeLeft() const
{
	FVector Place = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	FVector Speed = ChaseMovement->Velocity;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ChaseAirTime), false, this);
	for (float Time = 0.f; Time < AirLookAhead; Time += AirLookStep)
	{
		FVector Next = Place;
		StepFlight(Next, Speed, AirLookStep);
		FHitResult Hit;
		if (Speed.Z < 0.f && GetWorld()->LineTraceSingleByChannel(Hit, Place, Next, ECC_Visibility, Params))
		{
			if (!ChaseMovement->IsWalkable(Hit))
			{
				return -1.f;
			}
			// Easing into a run makes the last stretch take a little longer than a plain fall.
			const float Fall = -Speed.Z;
			const float Soft = Tuning->SoftLandingSpeed;
			const float Extra = IsSteering() && Fall > Soft ? Tuning->SoftLandingHeight * (2.f / (Fall + Soft) - 1.f / Fall) : 0.f;
			return Time + Hit.Time * AirLookStep + FMath::Max(0.f, Extra);
		}
		Place = Next;
	}
	return -1.f;
}

float AChaseHero::GetAirRunRate() const
{
	const UAnimInstance* Anim = GetMesh()->GetAnimInstance();
	const UAnimMontage* Montage = Anim && Pose == EHeroPose::Air ? Anim->GetCurrentActiveMontage() : nullptr;
	const float Left = GetAirTimeLeft() - LandReach;
	if (!Montage || !AirPose || Left <= 0.02f)
	{
		return 1.f;
	}
	// One loop of the clip is a step with each leg, and a leg is stretched out ahead at the start and the middle of it.
	const float Step = AirPose->GetPlayLength() * 0.5f;
	const float Done = Anim->Montage_GetPosition(Montage) / Step;
	float Goal = FMath::CeilToFloat(Done + Left / Step - 0.05f);
	if ((Goal - Done) * Step / Left > AirRateMax)
	{
		Goal -= 1.f;		// no time for another step
	}
	return FMath::Clamp((Goal - Done) * Step / Left, AirRateMin, ChaseMovement->Velocity.Z > 0.f ? AirRateRising : AirRateMax);
}

void AChaseHero::OnMovementModeChanged(EMovementMode Before, uint8 BeforeCustom)
{
	Super::OnMovementModeChanged(Before, BeforeCustom);
	if (Before == MOVE_Walking && ChaseMovement && ChaseMovement->MovementMode == MOVE_Falling && ChaseMovement->Velocity.Z > JumpKick && Weather.IsValid())
	{
		// He pushes off with all his weight, and the water leaves backwards from under that foot.
		const FVector Left = GetMesh()->GetSocketLocation(FootBones[0]);
		const FVector Right = GetMesh()->GetSocketLocation(FootBones[1]);
		FVector Sole = Left.Z < Right.Z ? Left : Right;
		Sole.Z = GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		Weather->Splash(Sole, ChaseMovement->Velocity.GetSafeNormal2D() * -1.f, 1.f);
		Shed(LandShed, 0.12f * AChaseWeather::GetWater(Sole));
	}
}

void AChaseHero::Shed(float Seconds, float Power)
{
	ShedLeft = Seconds;
	ShedPower = Power * ShedSeconds / Seconds;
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
	GrabWish = FMath::Max(0.f, GrabWish - DeltaSeconds);
	if (bReaching && GrabBar.IsValid() && FVector::DistSquared(GetReachPoint(), GrabBar->GetComponentLocation()) < FMath::Square(GrabReach))
	{
		StartHanging();
	}
	if (bHanging)
	{
		SetHookTarget(nullptr);
	}
	else if (ChaseMovement->IsGrappling())
	{
		HookCooldown = HookRegrabDelay;
	}
	else
	{
		HookCooldown = FMath::Max(0.f, HookCooldown - DeltaSeconds);
		FindHookTarget();
	}
	FaceTheChase();
	UpdateCamera(DeltaSeconds);
	UpdatePose(DeltaSeconds);
	if (bHanging)
	{
		UpdateHanging(DeltaSeconds);
	}
	UpdateRope();
	UpdateDebris(DeltaSeconds);
	UpdateFootsteps();
	PlowWater(DeltaSeconds);
	UpdateSoaking(DeltaSeconds);
	ShedWater(DeltaSeconds);
	UpdateDust(DeltaSeconds);
	const FVector Wind = Weather.IsValid() ? Weather->GetWind() : FVector::ZeroVector;
	Coat->Follow(DeltaSeconds, Wind * CoatWindShare);
	MoveHair(DeltaSeconds, Wind * HairWindShare);
}

void AChaseHero::MoveHair(float DeltaSeconds, const FVector& Wind)
{
	// Unreal tells hair only about changes of speed, so at a steady sprint it hung still and every push threw it about.
	// What blows it is the air his head runs into: backwards when he runs, upwards when he falls.
	const FVector Head = GetMesh()->GetSocketLocation(TEXT("head"));
	const FVector Moved = Head - LastHead;
	LastHead = Head;
	if (DeltaSeconds <= 0.f || Moved.Size() > HairTeleport)
	{
		return;
	}
	const FVector Met = (Wind - Moved / DeltaSeconds).GetClampedToMaxSize(HairTopSpeed);
	HairAir = FMath::VInterpTo(HairAir, Met, DeltaSeconds, 1.f / HairLag);
	// Behind a head the air breaks into swirls, a share of its speed, so locks lift and fall at different moments.
	const float Now = GetWorld()->GetTimeSeconds();
	auto Swirl = [Now](float Seed) { return FMath::PerlinNoise1D(Now * 2.7f + Seed) + 0.6f * FMath::PerlinNoise1D(Now * 6.9f + Seed * 2.f); };
	FHairSimulationSettings& Sway = Hair->SimulationSettings;
	Sway.ExternalForces.AirVelocity = HairAir + FVector(Swirl(3.f), Swirl(40.f), Swirl(77.f)) * (HairFlutter * HairAir.Size());
	Sway.ExternalForces.AirDrag = HairAirDrag;
	Sway.MaterialConstraints.BendStiffness = HairStiffness;
	Sway.MaterialConstraints.BendDamping = HairDamping;
	Sway.MaterialConstraints.StrandsViscosity = HairCling;
}

void AChaseHero::UpdateCamera(float DeltaSeconds)
{
	const float Fast = FMath::Clamp(ChaseMovement->Velocity.Size() / Tuning->CameraFastSpeed, 0.f, 1.f);
	const float Squeeze = 1.f - 0.25f * ChaseMovement->GetCharge();
	const float Distance = bWaitingToStomp ? 430.f : FMath::Lerp(Tuning->CameraDistance, Tuning->CameraDistanceFast, Fast) * Squeeze;
	const bool bSwinging = ChaseMovement->IsGrappling();
	CameraArm->TargetArmLength = Ease(CameraArm->TargetArmLength, bHanging ? HangCameraDistance : bSwinging ? Tuning->SwingCameraDistance : Distance, bHanging ? 2.f : 5.f, DeltaSeconds);
	// Out from the wall he runs along, and a moment longer: straight behind him, the camera swings into the building when he turns away from it.
	if (ChaseMovement->IsWallRunning())
	{
		WallSide = FVector::DotProduct(ChaseMovement->GetWallNormal(), CameraArm->GetTargetRotation().RotateVector(FVector::RightVector)) > 0.f ? Tuning->WallCameraSide : -Tuning->WallCameraSide;
		WallSideLeft = Tuning->WallCameraHold;
	}
	WallSideLeft = FMath::Max(0.f, WallSideLeft - DeltaSeconds);
	const bool bBesideWall = WallSideLeft > 0.f && !bSwinging;
	CameraArm->SocketOffset.Y = Ease(CameraArm->SocketOffset.Y, bSwinging ? Tuning->SwingCameraSide : bBesideWall ? WallSide : 0.f, bBesideWall ? 5.f : 4.f, DeltaSeconds);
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
	else if (bHanging)
	{
		// The rope swing's pose. The speed he arrived with throws his body forward under the bar, then it dies down to a drift in the wind.
		PlayPose(EHeroPose::Swing, 0.001f);
		const float Throw = FMath::Clamp(FVector::DotProduct(GrabSpeed, GetActorForwardVector()) * HangSwingPerSpeed, -HangSwingMax, HangSwingMax);
		const float Swing = FMath::Sin(GrabAge * HangSwingSpeed) * FMath::Exp(-HangSwingFade * GrabAge);
		WantedTilt = FRotator(Throw * Swing, 0.f, 0.f).Quaternion();
		SwingPhase = Ease(SwingPhase, FMath::Clamp(-0.2f + Swing + HangSway * FMath::Sin(GrabAge * 1.7f), -1.f, 1.f), 6.f, DeltaSeconds);
		UAnimInstance* Anim = GetMesh()->GetAnimInstance();
		if (UAnimMontage* Montage = Anim ? Anim->GetCurrentActiveMontage() : nullptr)
		{
			Anim->Montage_SetPosition(Montage, (SwingPhase * 0.5f + 0.5f) * SwingClipEnd);
		}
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
		const bool bArmUp = bReaching && GrabBar.IsValid()
			&& FVector::Dist(GetReachPoint(), GrabBar->GetComponentLocation()) < GrabReach + Speed * ArmUpTime;
		if (bArmUp)
		{
			PlayPose(EHeroPose::Swing, 0.001f);
		}
		else if (ToGround < 0.f)
		{
			PlayPose(EHeroPose::Air, GetAirRunRate());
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
		Body->SetHeadTurn(FQuat(FVector::XAxisVector, FMath::DegreesToRadians(bWaitingToStomp ? HeadLift : 0.f)) * FQuat::Slerp(FQuat::Identity, Base.Inverse() * BodyTilt.Inverse() * Base, HeadLevel));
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
	if (Weather.IsValid())
	{
		Splash(Feet, 1.f + 1.5f * Power, Drift);		// one for both feet: they stand in the same water
		return;
	}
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

void AChaseHero::UpdateFootsteps()
{
	if (!Weather.IsValid() || !ChaseMovement->IsMovingOnGround())
	{
		return;
	}
	const float Floor = GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Motion = FVector(ChaseMovement->Velocity.X, ChaseMovement->Velocity.Y, 0.f);
	const float Speed = Motion.Size();
	for (int32 Foot = 0; Foot < UE_ARRAY_COUNT(FootBones); ++Foot)
	{
		const FVector Place = GetMesh()->GetSocketLocation(FootBones[Foot]);
		const bool bDown = Place.Z - Floor < StepHeight;
		if (bDown != bFootDown[Foot] && Speed > StepSpeed)
		{
			const float Force = FMath::Clamp(Speed / Tuning->CameraFastSpeed, 0.2f, 1.f);
			const FVector Sole(Place.X, Place.Y, Floor);
			// The simulated splash covers the whole step, from the sole landing to the toes pushing off.
			if (bDown)
			{
				Splash(Sole, Force, Motion);
			}
			else
			{
				Weather->Disturb(Sole, Force * 0.45f);
			}
		}
		bFootDown[Foot] = bDown;
	}
}

void AChaseHero::Splash(const FVector& Sole, float Force, const FVector& Way)
{
	Weather->Splash(Sole, Way, Force);
}

void AChaseHero::BlastWater(const FVector& Sole, float Power)
{
	Weather->Blast(Sole, Power);
	const float Front = BlastSpeed * Power;
	// Water beaten so fine that it rolls along the roof behind the wave, as dust rolls out from under a falling building.
	const int32 Clouds = FMath::RoundToInt32(BlastClouds * Power);
	for (int32 Index = 0; Index < Clouds; ++Index)
	{
		const float Angle = UE_TWO_PI * (Index + FMath::FRand()) / Clouds;
		const FVector Out(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
		FPuff Mist;
		Mist.Location = Sole + Out * FMath::FRandRange(30.f, 80.f) + FVector(0.f, 0.f, 12.f);
		Mist.Velocity = Out * Front * FMath::FRandRange(1.2f, 2.9f) + FVector(0.f, 0.f, FMath::FRandRange(100.f, 1000.f) * Power);	// air stops mist within a few metres
		Mist.Size = FMath::FRandRange(140.f, 360.f) * (0.4f + 0.6f * Power);
		Mist.Age = 0.f;
		Mist.Life = FMath::FRandRange(0.9f, 2.2f);
		Mist.Seed = FMath::FRand();
		Puffs.Add(Mist);
	}
}

void AChaseHero::ShedWater(float DeltaSeconds)
{
	if (ShedLeft <= 0.f || !Weather.IsValid())
	{
		return;
	}
	const float Share = ShedLeft / ShedSeconds;
	ShedLeft -= DeltaSeconds;
	ShedOwed += ShedRate * ShedPower * Share * DeltaSeconds;
	const FVector Speed = ChaseMovement->Velocity;
	for (; ShedOwed >= 1.f; ShedOwed -= 1.f)
	{
		const FVector Foot = GetMesh()->GetSocketLocation(FootBones[FMath::RandRange(0, 1)]);
		FPuff Drop;
		Drop.Kind = FMath::FRand() < 0.08f ? 0 : 1;
		Drop.Location = Foot - Speed * DeltaSeconds * FMath::FRand() + FMath::VRand() * 14.f;
		Drop.Velocity = Speed * FMath::FRandRange(0.35f, 0.92f) + FMath::VRand() * 130.f;
		Drop.Size = Drop.Kind ? FMath::Lerp(0.5f, 1.9f, FMath::Pow(FMath::FRand(), 2.f)) : FMath::FRandRange(50.f, 130.f);
		Drop.Age = 0.f;
		Drop.Life = Drop.Kind ? 1.6f : 0.9f;
		Drop.Seed = FMath::FRand();
		Puffs.Add(Drop);
	}
}

void AChaseHero::PlowWater(float DeltaSeconds)
{
	const FVector Motion(ChaseMovement->Velocity.X, ChaseMovement->Velocity.Y, 0.f);
	const float Speed = Motion.Size();
	if (!Weather.IsValid() || !ChaseMovement->IsLandSliding() || Speed < PlowStop)
	{
		bPlowing = false;
		return;
	}
	const float Floor = GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Way = Motion / Speed;
	const FVector Side(-Way.Y, Way.X, 0.f);
	const float Power = FMath::Clamp(Speed / PlowFull, 0.f, 1.3f);
	for (int32 Foot = 0; Foot < UE_ARRAY_COUNT(ToeBones); ++Foot)
	{
		FVector Toes = GetMesh()->GetSocketLocation(ToeBones[Foot]) + Way * ToeReach;
		Toes.Z = Floor;
		if (!bPlowing)
		{
			PlowFrom[Foot] = PlowLast[Foot] = Toes;
		}
		Weather->Slide(Foot, PlowFrom[Foot], Toes, Power);
		// Only water that lies in his way is thrown: a full puddle gives five times what damp roof does.
		PlowOwed += FVector::Dist2D(Toes, PlowLast[Foot]) * PlowRate * Weather->GetDepth(Toes) / 4.f;
		for (; PlowOwed >= 1.f; PlowOwed -= 1.f)
		{
			// Most of it leaves the shoe at a flat angle, forward and to the side, as water does ahead of a braking tyre.
			const float Turn = FMath::FRandRange(-1.f, 1.f);
			const float Ahead = 1.f - 0.55f * FMath::Abs(Turn);
			FPuff Drop;
			Drop.Kind = FMath::FRand() < 0.04f ? 0 : 1;
			Drop.Location = FMath::Lerp(PlowLast[Foot], Toes, FMath::FRand()) + Side * Turn * 6.f + FVector(0.f, 0.f, 1.5f);
			Drop.Velocity = Way * Speed * Ahead * FMath::FRandRange(1.05f, 1.75f) + Side * Turn * Speed * FMath::FRandRange(0.35f, 0.95f) + FVector(0.f, 0.f, FMath::FRandRange(30.f, 260.f) * FMath::Sqrt(Power));
			Drop.Size = Drop.Kind ? FMath::Lerp(0.35f, 1.7f, FMath::Pow(FMath::FRand(), 2.f)) : FMath::FRandRange(25.f, 60.f);
			Drop.Age = 0.f;
			Drop.Life = Drop.Kind ? 1.2f : 0.5f;
			Drop.Seed = FMath::FRand();
			Drop.Floor = Floor;
			Puffs.Add(Drop);
		}
		PlowLast[Foot] = Toes;
	}
	bPlowing = true;
}

void AChaseHero::UpdateSoaking(float DeltaSeconds)
{
	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	APlayerController* Player = Cast<APlayerController>(Controller);
	if (SoakTime >= 0.f)
	{
		SoakTime += DeltaSeconds;
		if (SoakTime >= SoakBack)
		{
			SoakTime = -1.f;
			RestartAt(DryPlace);
			ChaseMovement->StopMovementImmediately();
			if (Player && Player->PlayerCameraManager)
			{
				Player->PlayerCameraManager->StartCameraFade(1.f, 0.f, SoakDark, FLinearColor::Black);
			}
		}
		return;
	}
	if (Feet.Z < WaterLevel)
	{
		SoakTime = 0.f;
		if (Weather.IsValid())
		{
			BlastWater(FVector(Feet.X, Feet.Y, WaterLevel), 0.8f);
		}
		if (Player && Player->PlayerCameraManager)
		{
			Player->PlayerCameraManager->StartCameraFade(0.f, 1.f, SoakDark, FLinearColor::Black, false, true);
		}
		return;
	}
	DryAge += DeltaSeconds;
	if (ChaseMovement->IsMovingOnGround() && DryAge > DryEvery)
	{
		DryAge = 0.f;
		DryPlace = DryPlaceNext;			// the place before the last one, so he is never put down on the very edge
		DryPlaceNext = FTransform(FRotator(0.f, GetActorRotation().Yaw, 0.f), GetActorLocation() + FVector(0.f, 0.f, 4.f));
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
		return Puff.Age >= Puff.Life || (Puff.Kind == 1 && Puff.Velocity.Z < 0.f && Puff.Location.Z < Puff.Floor);
	});
	while (Dust->GetInstanceCount() > Puffs.Num())
	{
		Dust->RemoveInstance(Dust->GetInstanceCount() - 1);
	}
	// Whatever camera is on screen, so the puffs also face a film or cutscene camera.
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const FVector Eye = Player && Player->PlayerCameraManager ? Player->PlayerCameraManager->GetCameraLocation() : Camera->GetComponentLocation();
	for (int32 Index = 0; Index < Puffs.Num(); ++Index)
	{
		FPuff& Puff = Puffs[Index];
		Puff.Velocity *= FMath::Exp(-(Puff.Kind ? WaterDrag : DustDrag) * DeltaSeconds);
		Puff.Velocity.Z -= Puff.Kind ? WaterFall * DeltaSeconds : 0.f;
		Puff.Location += Puff.Velocity * DeltaSeconds;
		const float Through = Puff.Age / Puff.Life;
		const float Size = Puff.Size * (1.f + 2.2f * FMath::Sqrt(Through));
		// The plane faces up its own Z, so point that at the camera and spin each puff a little differently.
		const FQuat Face = FRotationMatrix::MakeFromZX(Eye - Puff.Location, FVector::UpVector).ToQuat() * FQuat(FVector::ZAxisVector, Puff.Seed * UE_TWO_PI + Through * 0.5f);
		FTransform Place(Face, Puff.Location + FVector(0.f, 0.f, Size * 0.25f), FVector(Size / 100.f));
		if (Puff.Kind == 1)
		{
			// Drawn out along its flight, as an eye or a camera sees a fast drop.
			const float Long = FMath::Clamp(Puff.Velocity.Size() * DropShutter, Puff.Size, 60.f);
			Place = FTransform(FRotationMatrix::MakeFromXZ(Puff.Velocity, Eye - Puff.Location).ToQuat(), Puff.Location, FVector(Long, Puff.Size, 1.f) / 100.f);
		}
		if (Index >= Dust->GetInstanceCount())
		{
			Dust->AddInstance(Place, true);
		}
		else
		{
			Dust->UpdateInstanceTransform(Index, Place, true, false, true);
		}
		Dust->SetCustomDataValue(Index, 0, Puff.Kind == 1 ? 1.f : (1.f - Through) * FMath::Min(1.f, Puff.Age / 0.04f), false);
		Dust->SetCustomDataValue(Index, 2, static_cast<float>(Puff.Kind), false);
		Dust->SetCustomDataValue(Index, 1, Puff.Seed, false);
	}
	Dust->MarkRenderStateDirty();
}