#include "ChaseCrowd.h"
#include "ChaseWeather.h"
#include "ClaudeGame.h"
#include "Animation/AnimSequence.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/PlayerController.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

namespace
{
	constexpr float SeenFrom = 16000.f;			// cm; further off nobody can be made out
	constexpr float TurnLength = 70.f;			// cm walked while turning round at the end of the way
	constexpr float FaceYaw = -90.f;			// degrees; people are modelled looking along +Y
	constexpr float GustTip = 16.f;				// degrees an umbrella is pushed over by the strongest gust
	constexpr float ClothReach = 2500.f;		// cm from the camera; past it nobody can see cloth move. A little more than in WIND of make_people.py
	const FName HandBone(TEXT("hand_r"));

	/** The parts of the body that sleeves and trouser legs hang round, and where the cloth materials read which way each one points. */
	struct FLimb
	{
		FName Upper;
		FName Lower;
		int32 Data;
	};
	const FLimb Limbs[] = {
		{ TEXT("upperarm_l"), TEXT("lowerarm_l"), 4 }, { TEXT("lowerarm_l"), TEXT("hand_l"), 8 },
		{ TEXT("upperarm_r"), TEXT("lowerarm_r"), 12 }, { TEXT("lowerarm_r"), TEXT("hand_r"), 16 },
		{ TEXT("calf_l"), TEXT("foot_l"), 20 }, { TEXT("calf_r"), TEXT("foot_r"), 24 } };
}

AChaseCrowd::AChaseCrowd()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics;		// after the bodies have moved, so umbrellas stay in the hands
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

int32 AChaseCrowd::AddModel(USkeletalMesh* Mesh, UAnimSequence* Walk, float Stride)
{
	FChaseWalkerModel& Model = Models.AddDefaulted_GetRef();
	Model.Mesh = Mesh;
	Model.Walk = Walk;
	Model.Stride = Stride;
	return Models.Num() - 1;
}

void AChaseCrowd::AddWalker(int32 Model, FVector From, FVector To, float Start, float Pace, float Umbrella)
{
	FChaseWalker& Walker = Walkers.AddDefaulted_GetRef();
	Walker.Model = Model;
	Walker.From = From;
	Walker.To = To;
	Walker.Start = Start;
	Walker.Pace = Pace;
	Walker.Umbrella = Umbrella;
}

void AChaseCrowd::BeginPlay()
{
	Super::BeginPlay();
	const int32 Wrong = Walkers.RemoveAll([this](const FChaseWalker& Walker)
	{
		return !Models.IsValidIndex(Walker.Model) || !Models[Walker.Model].Mesh || !Models[Walker.Model].Walk || Models[Walker.Model].Stride <= 0.f || FVector::Dist(Walker.From, Walker.To) < 2.f * TurnLength;
	});
	if (Wrong > 0 || !UmbrellaMesh)
	{
		UE_LOG(LogChase, Error, TEXT("%s: %d people have no body, no walk or no room to walk, umbrella %s."), *GetName(), Wrong, *GetNameSafe(UmbrellaMesh));
	}
	Weather = Cast<AChaseWeather>(UGameplayStatics::GetActorOfClass(this, AChaseWeather::StaticClass()));
	Umbrellas = NewObject<UInstancedStaticMeshComponent>(this);
	Umbrellas->SetMobility(EComponentMobility::Movable);
	Umbrellas->SetStaticMesh(UmbrellaMesh);
	Umbrellas->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Umbrellas->SetNumCustomDataFloats(1);
	Umbrellas->SetupAttachment(RootComponent);
	Umbrellas->RegisterComponent();
	for (FChaseWalker& Walker : Walkers)
	{
		const FChaseWalkerModel& Model = Models[Walker.Model];
		USkeletalMeshComponent* Body = NewObject<USkeletalMeshComponent>(this);
		Body->SetMobility(EComponentMobility::Movable);
		Body->SetSkeletalMeshAsset(Model.Mesh);
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Body->SetupAttachment(RootComponent);
		Body->SetCullDistance(SeenFrom);
		Body->SetWorldPositionOffsetDisableDistance(FMath::RoundToInt32(ClothReach));
		Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
		Body->bEnableUpdateRateOptimizations = true;
		Body->SetCustomPrimitiveDataFloat(0, FMath::Frac(Walker.Start * 0.6180f));		// which clothes, read by the cloth materials
		Body->RegisterComponent();
		Body->PlayAnimation(Model.Walk, true);
		Body->SetPlayRate(Walker.Pace);
		Body->SetPosition(FMath::Fmod(Walker.Start * 0.37f, Model.Walk->GetPlayLength()), false);
		Bodies.Add(Body);
		if (Walker.Umbrella >= 0.f && UmbrellaMesh)
		{
			Walker.Copy = Umbrellas->AddInstance(FTransform::Identity, true);
			Umbrellas->SetCustomDataValue(Walker.Copy, 0, Walker.Umbrella);
			Held.Add(FTransform::Identity);
		}
	}
}

void AChaseCrowd::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Now = GetWorld()->GetTimeSeconds();
	const float Gust = Weather ? Weather->GetGust() : 0.f;
	const FVector Push = Weather ? Weather->Wind.GetSafeNormal2D() * GustTip * Gust : FVector::ZeroVector;
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const FVector Eye = Player && Player->PlayerCameraManager ? Player->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector;
	for (int32 Index = 0; Index < Walkers.Num(); ++Index)
	{
		const FChaseWalker& Walker = Walkers[Index];
		const FChaseWalkerModel& Model = Models[Walker.Model];
		const FVector Way = Walker.To - Walker.From;
		const float Long = Way.Size();
		const float Speed = Model.Stride / Model.Walk->GetPlayLength() * Walker.Pace;
		const float Gone = FMath::Fmod(Walker.Start + Speed * Now, 2.f * Long);
		const bool bBack = Gone > Long;
		const float Along = bBack ? 2.f * Long - Gone : Gone;
		// He turns round over the last steps of each leg and the first of the next.
		const float SinceTurn = bBack ? Gone - Long : Gone;
		const float ToTurn = (bBack ? 2.f * Long : Long) - Gone;
		const float Turned = SinceTurn < ToTurn ? 0.5f * FMath::SmoothStep(0.f, TurnLength, SinceTurn) - 0.5f : 0.5f * (1.f - FMath::SmoothStep(0.f, TurnLength, ToTurn));
		const float Yaw = Way.Rotation().Yaw + (bBack ? 180.f : 0.f) + 180.f * Turned;
		const FVector Place = Walker.From + Way / Long * Along;
		// Too far off to be seen: he keeps his place in the walk, but nothing of him is worked out or drawn.
		const bool bNear = FVector::DistSquared(Place, Eye) < FMath::Square(SeenFrom);
		if (Bodies[Index]->IsVisible() != bNear)
		{
			Bodies[Index]->SetVisibility(bNear);
			Bodies[Index]->SetComponentTickEnabled(bNear);
		}
		if (!bNear)
		{
			if (Walker.Copy != INDEX_NONE)
			{
				Held[Walker.Copy] = FTransform(FQuat::Identity, Place, FVector::ZeroVector);
			}
			continue;
		}
		Bodies[Index]->SetWorldLocationAndRotation(Place, FRotator(0.f, Yaw + FaceYaw, 0.f));
		if (FVector::DistSquared(Place, Eye) < FMath::Square(ClothReach))
		{
			// The cloth is blown straight away from the limb inside it, so it can never be pushed through it.
			for (const FLimb& Limb : Limbs)
			{
				Bodies[Index]->SetCustomPrimitiveDataVector3(Limb.Data, (Bodies[Index]->GetSocketLocation(Limb.Upper) - Bodies[Index]->GetSocketLocation(Limb.Lower)).GetSafeNormal());
			}
		}
		if (Walker.Copy != INDEX_NONE)
		{
			// Tipped a little into the walk, and pushed about by the wind.
			const float Phase = Walker.Start;
			const FRotator Tip(-7.f + 2.5f * FMath::Sin(1.7f * Now + Phase), Yaw, 2.5f * FMath::Sin(1.3f * Now + 2.f * Phase));
			// The gust leans it the way the wind blows.
			const FQuat Blown = FQuat::FindBetweenNormals(FVector::UpVector, (FVector::UpVector + Push * (PI / 180.f)).GetSafeNormal());
			Held[Walker.Copy] = FTransform(Blown * Tip.Quaternion(), Bodies[Index]->GetSocketTransform(HandBone).TransformPosition(Grip));
		}
	}
	if (Held.Num() > 0)
	{
		Umbrellas->BatchUpdateInstancesTransforms(0, Held, true, true, false);
	}
}
