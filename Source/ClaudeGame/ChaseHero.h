#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "ChaseHero.generated.h"

class AChaseHookPoint;
class UAnimSequence;
class UCameraComponent;
class UChaseMovementComponent;
class UChaseCoat;
class UChaseCoatShape;
class UGroomAsset;
class UGroomComponent;
class UChaseMoveTuning;
class UInputAction;
class UInputMappingContext;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class USpringArmComponent;
class UStaticMesh;
struct FInputActionValue;

DECLARE_MULTICAST_DELEGATE(FOnHeroRestart);
DECLARE_DELEGATE_RetVal(bool, FRestartInstead);

UENUM()
enum class EHeroPose : uint8
{
	Default,
	Kneel,
	Crouch,
	Sprint,
	Air,
	Land,
	Swing,
	Stand,
	HandsBack,
	Rest
};

/** The masked hero: turns input into moves, and moves into camera, poses and debris. */
UCLASS()
class CLAUDEGAME_API AChaseHero : public ACharacter
{
	GENERATED_BODY()

public:
	explicit AChaseHero(const FObjectInitializer& ObjectInitializer);

	virtual void Tick(float DeltaSeconds) override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void Landed(const FHitResult& Hit) override;
	virtual void OnMovementModeChanged(EMovementMode Before, uint8 BeforeCustom) override;

	// Buttons. Also called by the automatic play test.
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void PressJump();
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void ReleaseJump();
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void PressLaunch();
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void ReleaseLaunch();
	/** Grabs the helicopter if it is in reach, else throws the rope at the lit hook, or lets go if he is already swinging. */
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void PressGrapple();
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void PressSprint();
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void ReleaseSprint();
	UFUNCTION(BlueprintCallable, Category = "Chase")
	void Restart();

	/** Name of the current move, for the HUD and the play test. */
	UFUNCTION(BlueprintPure, Category = "Chase")
	FString GetMoveName() const;
	UFUNCTION(BlueprintPure, Category = "Chase")
	bool IsWaitingToStomp() const { return bWaitingToStomp; }
	UFUNCTION(BlueprintPure, Category = "Chase")
	bool HasGrappleTarget() const { return HookTarget.IsValid(); }

	/** Puts him down running at Place, for checkpoints. */
	void RestartAt(const FTransform& Place);
	/** Offers a bar that is about to come within Reach of his hand. Null when there is none. Ignored once he hangs, so nobody can prise him off. */
	void SetGrabBar(USceneComponent* Bar, float Reach);
	/** Where his raised hand is, near enough for planning. */
	FVector GetReachPoint() const;
	/** Moves a point and its speed one step along his flight. */
	void StepFlight(FVector& Place, FVector& Speed, float Step) const;
	/** For the opening: lifts his bowed head by this many degrees. */
	void LiftHead(float Degrees) { HeadLift = Degrees; }
	const USceneComponent* GetGrabBar() const { return bHanging ? nullptr : GrabBar.Get(); }
	UFUNCTION(BlueprintPure, Category = "Chase")
	bool IsHanging() const { return bHanging; }

	/** He went back to the very start. */
	FOnHeroRestart OnRestart;
	/** Asked first when the restart button is pressed. True means it has been dealt with. */
	FRestartInstead RestartInstead;

	FVector GetGrappleTarget() const;
	const UChaseMovementComponent* GetChaseMovement() const { return ChaseMovement; }

protected:
	virtual void PostInitializeComponents() override;
	virtual void BeginPlay() override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Chase")
	TObjectPtr<UChaseMoveTuning> Tuning;
	/** Start kneeling, holding still until the player presses the stomp button. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Chase")
	bool bStartKneeling = true;

	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> KneelPose;
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> CrouchPose;
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> SprintPose;
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> AirPose;
	/** The low, wide landing when no direction is held, from a light hop to a big fall. */
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TArray<TObjectPtr<UAnimSequence>> LandPoses;
	/** The proud stance when he is standing still. */
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> StandPose;
	/** His hands travelling slowly from the stance to behind his back. */
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> HandsBackPose;
	/** Hands behind his back, once he has stood still for a while. */
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> RestPose;
	/** Hanging from the rope. Time runs from legs trailing behind to legs kicked forward. */
	UPROPERTY(EditDefaultsOnly, Category = "Chase|Poses")
	TObjectPtr<UAnimSequence> SwingPose;
	/** Soft see-through material for the dust at his feet. */
	UPROPERTY(EditDefaultsOnly, Category = "Chase")
	TObjectPtr<UMaterialInterface> DustMaterial;
	/** The loose half of his coat. Made by Tools/make_hero.py. */
	UPROPERTY(EditAnywhere, Category = "Hero")
	TObjectPtr<UChaseCoatShape> CoatShape;
	/** Share of the storm that reaches his coat. The edge of the roof and the plant on it break the wind down where the skirt hangs, and a full gust would else blow as hard as his own sprint. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Chase|Coat", meta = (ClampMin = "0", ClampMax = "1"))
	float CoatWindShare = 0.42f;
	/** Real hair strands, and how far they move from the standard head to sit on his. Set by Tools/make_hero.py. */
	UPROPERTY(EditAnywhere, Category = "Hero")
	TObjectPtr<UGroomAsset> HairGroom;
	UPROPERTY(EditAnywhere, Category = "Hero")
	TObjectPtr<UMaterialInterface> HairMaterial;
	UPROPERTY(EditAnywhere, Category = "Hero", meta = (Units = "cm"))
	FVector HairOffset = FVector::ZeroVector;

	/** How strongly moving air carries his hair, 0 to 1. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Look", meta = (ClampMin = 0, ClampMax = 1))
	float HairAirDrag = 0.09f;

	/** How much each hair drags its neighbours along. At 1 his whole head of hair moves as one lump, like a wig. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Look", meta = (ClampMin = 0, ClampMax = 1))
	float HairCling = 0.08f;

	/** How fast a swinging hair comes to rest. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Look", meta = (ClampMin = 0, ClampMax = 1))
	float HairDamping = 0.02f;

	/** Share of the storm that reaches his hair. A full gust blows as hard as his own sprint and stood it on end while he knelt. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Look", meta = (ClampMin = "0", ClampMax = "1"))
	float HairWindShare = 0.3f;

	/** How rough the air round his head is, as a share of his speed. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Look", meta = (ClampMin = 0))
	float HairFlutter = 0.55f;

	/** How hard his hair is to bend, in GPa. Wet hair is limp. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Look", meta = (ClampMin = 0))
	float HairStiffness = 0.05f;

	/** The strongest wind his hair ever feels, in cm/s, so a long fall lifts it instead of standing it on end. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Look", meta = (ClampMin = 0))
	float HairTopSpeed = 1200.f;

private:
	/** Blows his hair with the air his head runs into. */
	void MoveHair(float DeltaSeconds, const FVector& Wind);
	/** While he kneels he can only look a little to either side. The opening film hides the view, and a mouse moved during it would else send the first leap into the street. */
	void FaceTheChase();
	void Quit();
	void ChangeQuality();
	void Move(const FInputActionValue& Value);
	void LookMouse(const FInputActionValue& Value);
	void LookStick(const FInputActionValue& Value);
	void HandleStomp(float Charge);
	FVector GetLaunchDirection() const;
	void FindHookTarget();
	void SetHookTarget(AChaseHookPoint* NewTarget);
	void UpdateCamera(float DeltaSeconds);
	void UpdatePose(float DeltaSeconds);
	void UpdateRope();
	void StartHanging();
	void UpdateHanging(float DeltaSeconds);
	void ClearMoves();
	void UpdateDebris(float DeltaSeconds);
	/** Seconds until his feet meet walkable ground, or -1 if that is further off than LandReach. */
	float GetTimeToGround() const;
	/** Seconds until this jump comes down on something walkable, or -1 if nothing is in sight. */
	float GetAirTimeLeft() const;
	/** How fast to play the air run so that he finishes a whole step just as he reaches for the ground. */
	float GetAirRunRate() const;
	bool IsSteering() const;
	float GetDip() const;
	/** How far the camera is still sinking after a landing, cm. Negative is down. */
	float GetCameraSink() const;
	void BurstDust(int32 Count, float Power, const FVector& Drift);
	void UpdateDust(float DeltaSeconds);
	/** In the rain, each foot that comes down throws up water and starts a ripple. */
	void UpdateFootsteps();
	/** Water driven out from under one sole that comes down moving along Way. Force 1 is a hard running step; damp roof gives less. */
	void Splash(const FVector& Sole, float Force, const FVector& Way);
	/** All the water around him goes at once: a ring of spray and mist driven outwards, and some of it pulled up behind him. */
	void BlastWater(const FVector& Sole, float Power);
	/** Water that came up with him streams off his legs. */
	void ShedWater(float DeltaSeconds);
	/** Starts it, for this long. Power 1 is a full stomp. */
	void Shed(float Seconds, float Power);
	/** While he slides to a stop his toes push the water ahead of them and out to both sides. */
	void PlowWater(float DeltaSeconds);
	/** In the river or the sea: a big splash, then back to where he last stood. */
	void UpdateSoaking(float DeltaSeconds);
	void PlayPose(EHeroPose NewPose, float Rate);
	float GetAirRunStart(const UAnimSequence* Sequence) const;
	void BuildInput();

	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<USpringArmComponent> CameraArm;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UCameraComponent> Camera;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UStaticMeshComponent> Rope;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UInstancedStaticMeshComponent> Debris;
	UPROPERTY(VisibleAnywhere, Category = "Chase")
	TObjectPtr<UInstancedStaticMeshComponent> Dust;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Hero", meta = (AllowPrivateAccess = "true"))
	TObjectPtr<UChaseCoat> Coat;
	UPROPERTY(VisibleAnywhere, Category = "Hero")
	TObjectPtr<UGroomComponent> Hair;
	UPROPERTY(Transient)
	TObjectPtr<UChaseMovementComponent> ChaseMovement;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> InputMap;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> MoveAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> LookMouseAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> LookStickAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> JumpAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> LaunchAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> GrappleAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> SprintAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> RestartAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> QuitAction;
	UPROPERTY(Transient)
	TObjectPtr<UInputAction> QualityAction;

	struct FChunk
	{
		FVector Location;
		FVector Velocity;
		float Size;
	};
	TArray<FChunk> Chunks;
	float ChunkLife = 0.f;

	struct FPuff
	{
		FVector Location;
		FVector Velocity;
		float Size;			// cm across at birth
		float Age;
		float Life;
		float Seed;
		float Floor = -UE_BIG_NUMBER;	// drops end here
		int32 Kind = 0;					// 0 a soft cloud, 1 a drop drawn out along its flight
	};
	TArray<FPuff> Puffs;
	float ShedLeft = 0.f;		// s of water still coming off him
	float ShedPower = 0.f;
	float ShedOwed = 0.f;		// part of a drop left over from the last frame
	TWeakObjectPtr<class AChaseWeather> Weather;	// only on a level with rain
	bool bFootDown[2] = {true, true};
	bool bPlowing = false;
	FVector PlowFrom[2];		// where each foot began to slide
	FVector PlowLast[2];
	float PlowOwed = 0.f;		// part of a drop left over from the last frame
	FTransform DryPlace;		// where he last stood safely
	FTransform DryPlaceNext;
	float DryAge = 0.f;
	float SoakTime = -1.f;		// s since he fell in the water, or below 0

	FTransform StartTransform;
	TWeakObjectPtr<AChaseHookPoint> HookTarget;
	TWeakObjectPtr<AChaseHookPoint> LastHook;
	float HookCooldown = 0.f;
	TWeakObjectPtr<USceneComponent> GrabBar;
	FVector GrabFrom = FVector::ZeroVector;		// where he was when he reached for the bar
	FVector GrabSpeed = FVector::ZeroVector;	// how fast he was flying then, compared with the bar
	FVector HandOffset = FVector::ZeroVector;	// from his feet to his hand, before the body swings
	float GrabReach = 0.f;
	float GrabWish = 0.f;						// seconds an early press of the grab button still counts
	float GrabAge = 0.f;
	bool bHanging = false;
	bool bReaching = false;						// the button is pressed and the bar is on its way
	float SwingPhase = 0.f;
	FQuat BodyTilt = FQuat::Identity;
	FVector HairAir = FVector::ZeroVector;		// cm/s the air passes his head
	FVector LastHead = FVector::ZeroVector;
	float HeadLift = 0.f;		// degrees his bowed head is raised, in the opening
	float HeadLevel = 1.f;		// 1 keeps his eyes ahead whatever the body does
	EHeroPose Pose = EHeroPose::Default;
	float Trauma = 0.f;
	float LandLeft = 0.f;		// seconds of the low landing still to play
	float LandStart = 0.f;		// where in the landing clip to begin
	float RunStart = 0.f;		// where in the run clip to begin, so a foot meets the ground as he does
	int32 LandDepth = 0;		// which of LandPoses
	float DipDepth = 0.f;		// cm his hips sink when he lands running
	float DipAge = 0.f;
	float SinkFall = 0.f;		// cm/s he was falling when he last landed
	float SinkAge = 0.f;
	float StillTime = 0.f;		// seconds he has been standing
	float FallSpeed = 0.f;		// fastest cm/s downwards of the current fall
	float ImpactSpeed = 0.f;	// cm/s downwards right now; lower than FallSpeed when he eases into a run
	float JumpRise = 0.f;		// fastest upward speed of the current jump, cm/s
	float StompLag = 0.f;
	/** Where the camera stands beside a wall-run, cm to his right, and for how much longer. */
	float WallSide = 0.f;
	float WallSideLeft = 0.f;
	bool bWaitingToStomp = false;
	bool bSetStartView = false;
};
