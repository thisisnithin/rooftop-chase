#include "ChaseHeroMesh.h"
#include "Engine/SkeletalMesh.h"

namespace
{
	const FName HeadChain[] = { TEXT("neck_01"), TEXT("neck_02"), TEXT("head") };
	const FName Pelvis(TEXT("pelvis"));
	const FName Chest(TEXT("spine_02"));
	constexpr float ChestBend = 0.4f;		// degrees his chest folds forward for each cm of dip
	constexpr float SwingFootHeight = 40.f;	// cm; a foot this high is in the air and sinks with the hips
	constexpr float AnkleHeight = 9.f;		// cm from the floor to the foot bone when he stands on it
}

void UChaseHeroMesh::Turn(TArray<FTransform>& Bones, const FName& Name, const FQuat& By) const
{
	const FReferenceSkeleton& Skeleton = GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 Top = Skeleton.FindBoneIndex(Name);
	if (!Bones.IsValidIndex(Top))
	{
		return;
	}
	const FVector Pivot = Bones[Top].GetTranslation();
	for (int32 Bone = Top; Bone < Bones.Num(); ++Bone)		// children always come after their parent
	{
		if (Bone == Top || Skeleton.BoneIsChildOf(Bone, Top))
		{
			Bones[Bone].SetRotation((By * Bones[Bone].GetRotation()).GetNormalized());
			Bones[Bone].SetTranslation(Pivot + By.RotateVector(Bones[Bone].GetTranslation() - Pivot));
		}
	}
}

void UChaseHeroMesh::BendLeg(TArray<FTransform>& Bones, const FName& Thigh, const FName& Calf, const FName& Foot) const
{
	const FReferenceSkeleton& Skeleton = GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 HipBone = Skeleton.FindBoneIndex(Thigh);
	const int32 KneeBone = Skeleton.FindBoneIndex(Calf);
	const int32 FootBone = Skeleton.FindBoneIndex(Foot);
	if (!Bones.IsValidIndex(HipBone) || !Bones.IsValidIndex(KneeBone) || !Bones.IsValidIndex(FootBone))
	{
		return;
	}
	// The hips have already dropped. Put the foot back where it was, less so the higher it is off the ground.
	const FVector Hip = Bones[HipBone].GetTranslation();
	const FVector Knee = Bones[KneeBone].GetTranslation();
	const FVector Ankle = Bones[FootBone].GetTranslation();
	const FQuat FootTurn = Bones[FootBone].GetRotation();
	const float Planted = 1.f - FMath::Clamp((Ankle.Z + LandingDip - AnkleHeight) / SwingFootHeight, 0.f, 1.f);
	const FVector Goal = Ankle + FVector(0.f, 0.f, LandingDip * Planted);

	const float Upper = (Knee - Hip).Size();
	const float Lower = (Ankle - Knee).Size();
	const FVector Line = Goal - Hip;
	const float Length = FMath::Clamp(Line.Size(), FMath::Abs(Upper - Lower) + 1.f, (Upper + Lower) * 0.999f);
	const FVector Way = Line.GetSafeNormal();
	const FVector Forward(0.f, 1.f, 0.f);					// the mesh faces +Y
	const FVector Hint = (Knee - (Hip + Ankle) * 0.5f) + Forward * 5.f;
	const FVector Side = FVector::VectorPlaneProject(Hint, Way).GetSafeNormal();
	const float Along = (Upper * Upper - Lower * Lower + Length * Length) / (2.f * Length);
	const FVector NewKnee = Hip + Way * Along + Side * FMath::Sqrt(FMath::Max(0.f, Upper * Upper - Along * Along));

	Turn(Bones, Thigh, FQuat::FindBetweenVectors(Knee - Hip, NewKnee - Hip));
	Turn(Bones, Calf, FQuat::FindBetweenVectors(Bones[FootBone].GetTranslation() - Bones[KneeBone].GetTranslation(), Hip + Way * Length - Bones[KneeBone].GetTranslation()));
	Turn(Bones, Foot, FootTurn * Bones[FootBone].GetRotation().Inverse());
}

void UChaseHeroMesh::ApplyDip(TArray<FTransform>& Bones) const
{
	const FReferenceSkeleton& Skeleton = GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 Top = Skeleton.FindBoneIndex(Pelvis);
	if (!Bones.IsValidIndex(Top))
	{
		return;
	}
	for (int32 Bone = Top; Bone < Bones.Num(); ++Bone)
	{
		if (Bone == Top || Skeleton.BoneIsChildOf(Bone, Top))
		{
			Bones[Bone].AddToTranslation(FVector(0.f, 0.f, -LandingDip));
		}
	}
	BendLeg(Bones, TEXT("thigh_l"), TEXT("calf_l"), TEXT("foot_l"));
	BendLeg(Bones, TEXT("thigh_r"), TEXT("calf_r"), TEXT("foot_r"));
	const FQuat Fold(FVector::XAxisVector, FMath::DegreesToRadians(-ChestBend * LandingDip));
	Turn(Bones, Chest, Fold);
	Turn(Bones, HeadChain[0], Fold.Inverse());				// his eyes stay level
}

void UChaseHeroMesh::FinalizeBoneTransform()
{
	// Only a freshly worked-out pose is waiting to be flipped. Changing an old one again would add up.
	if (GetSkeletalMeshAsset() && bNeedToFlipSpaceBaseBuffers)
	{
		TArray<FTransform>& Bones = GetEditableComponentSpaceTransforms();
		if (LandingDip > 0.1f)
		{
			ApplyDip(Bones);
		}
		if (!HeadTurn.IsIdentity(1.e-3f))
		{
			const FQuat Step = FQuat::Slerp(FQuat::Identity, HeadTurn, 1.f / UE_ARRAY_COUNT(HeadChain));
			for (const FName& Name : HeadChain)
			{
				Turn(Bones, Name, Step);
			}
		}
	}
	Super::FinalizeBoneTransform();
}