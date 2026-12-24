#include "ChaseCoat.h"
#include "ClaudeGame.h"
#include "Components/SkeletalMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"

using namespace UE::Geometry;

namespace
{
	TAutoConsoleVariable<float> ShapeTest(TEXT("chase.CoatGive"), 1.f, TEXT("Times as much give in the ties that keep the skirt round."));
	constexpr int32 ShellRows = 16;				// rows from the top that have a backstop: cloth that can never get behind it, so the front cannot slip through him
	constexpr float ShellDeep = 1.2f;			// cm the backstop lies inside the cut at the waist
	constexpr float ShellDeeper = 0.55f;		// cm more for every row further down
	constexpr float FlapAhead = 7.f;			// cm in front of his hips that a flap may reach: the weight in the hem keeps it beside his legs
	constexpr float FlapRise = 0.60f;			// how far above the waist cloth may fly, as a share of how far down it was cut. Any higher and the skirt turns inside out and stays there
	constexpr float FlapAside = 0.45f;			// share of its cut distance from the middle that a flap always keeps, so it never crosses over
	constexpr float StepTime = 1.f / 240.f;		// s; short steps keep the threads stiff
	constexpr int32 MaxSteps = 24;
	constexpr float LongestFrame = 0.1f;		// s; after a longer stall the coat is carried along for the rest of it
	constexpr float Gravity = 981.f;			// cm/s2
	constexpr float AirWeight = 1.2f;			// kg/m3
	constexpr float Drag = 1.3f;				// a flat sheet across the wind
	constexpr float Calm = 0.6f;				// 1/s, what is lost in the folds
	constexpr float Cushion = 0.3f;				// share of the wind that still presses the skirt inwards: the air caught under it pushes back
	constexpr float Grip = 0.35f;				// how much wet cloth sticks to what it slides over, 0 to 1
	constexpr float Jump = 250.f;				// cm; moved further than this in a frame, he was put somewhere else
	constexpr float Gap = 0.8f;					// cm between the cloth and him

	/** The limbs it can lie on: from bone, to bone, how thick at each. */
	struct FLimbSize { const TCHAR* From; const TCHAR* To; float Wide; float Narrow; };
	const FLimbSize LimbSizes[] = {
		{ TEXT("thigh_l"), TEXT("calf_l"), 11.6f, 9.8f }, { TEXT("thigh_r"), TEXT("calf_r"), 11.6f, 9.8f },
		{ TEXT("calf_l"), TEXT("foot_l"), 9.8f, 9.4f }, { TEXT("calf_r"), TEXT("foot_r"), 9.8f, 9.4f },
		{ TEXT("foot_l"), TEXT("ball_l"), 6.2f, 5.f }, { TEXT("foot_r"), TEXT("ball_r"), 6.2f, 5.f },
		{ TEXT("thigh_l"), TEXT("thigh_r"), 13.2f, 13.2f },
		// No arms: hands held behind his back would catch the skirt and drag its front open.
	};
}

UChaseCoat::UChaseCoat()
{
	PrimaryComponentTick.bCanEverTick = false;		// the hero moves it on when his pose is final
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetUsingAbsoluteLocation(true);
	SetUsingAbsoluteRotation(true);
	SetUsingAbsoluteScale(true);
	SetGenerateOverlapEvents(false);
}

void UChaseCoat::Wear(USkeletalMeshComponent* InBody, UChaseCoatShape* InShape)
{
	Body = InBody;
	Shape = InShape;
	bReady = false;
	if (!Body || !Body->GetSkeletalMeshAsset() || !Shape || Shape->Columns < 3 || Shape->Rest.Num() < Shape->Columns * (Shape->SewnRows + 2))
	{
		UE_LOG(LogChase, Warning, TEXT("%s: no body or no coat to wear."), *GetName());
		return;
	}
	const FReferenceSkeleton& Skeleton = Body->GetSkeletalMeshAsset()->GetRefSkeleton();
	Hips = Skeleton.FindBoneIndex(TEXT("pelvis"));
	Waist = Skeleton.FindBoneIndex(TEXT("spine_01"));
	const TArray<FMatrix44f>& Binds = Body->GetSkeletalMeshAsset()->GetRefBasesInvMatrix();
	if (!Binds.IsValidIndex(Hips) || !Binds.IsValidIndex(Waist))
	{
		UE_LOG(LogChase, Error, TEXT("%s: this body has no pelvis or spine_01 to sew the coat to."), *GetName());
		return;
	}
	HipsBind = FMatrix(Binds[Hips]);
	WaistBind = FMatrix(Binds[Waist]);
	Columns = Shape->Columns;
	Rows = Shape->Rest.Num() / Columns;
	const TArray<FVector>& Rest = Shape->Rest;

	Limbs.Reset();
	for (const FLimbSize& Size : LimbSizes)
	{
		const int32 From = Skeleton.FindBoneIndex(Size.From);
		const int32 To = Skeleton.FindBoneIndex(Size.To);
		if (From != INDEX_NONE && To != INDEX_NONE)
		{
			Limbs.Add({ From, To, Size.Wide, Size.Narrow });
		}
	}

	Threads.Reset();
	double Area = 0.0;
	auto Tie = [this, &Rest](int32 A, int32 B, float Give)
	{
		if (A / Columns >= Shape->SewnRows || B / Columns >= Shape->SewnRows)
		{
			Threads.Add({ A, B, float((Rest[A] - Rest[B]).Size()), Give });
		}
	};
	const float Bend = FMath::Lerp(0.05f, 0.0002f, Shape->Stiffness);
	const float Hold = FMath::Lerp(16.f, 0.05f, Shape->Stiffness);
	for (int32 Row = 0; Row < Rows; ++Row)
	{
		for (int32 Column = 0; Column < Columns; ++Column)
		{
			const int32 Here = Point(Row, Column);
			const bool bRight = Column + 1 < Columns;
			const bool bDown = Row + 1 < Rows;
			if (bDown) { Tie(Here, Point(Row + 1, Column), 0.f); }
			if (bRight) { Tie(Here, Point(Row, Column + 1), 0.f); }
			if (bRight && bDown)
			{
				Tie(Here, Point(Row + 1, Column + 1), 0.0004f);
				Tie(Point(Row, Column + 1), Point(Row + 1, Column), 0.0004f);
				Area += ((Rest[Point(Row, Column + 1)] - Rest[Here]) ^ (Rest[Point(Row + 1, Column)] - Rest[Here])).Size() * 1.e-4;
			}
			if (Row + 2 < Rows) { Tie(Here, Point(Row + 2, Column), Bend); }
			if (Column + 2 < Columns) { Tie(Here, Point(Row, Column + 2), Bend); }
			// Leather cut on the round keeps its curve. Without these long ties the skirt sinks in between his legs and looks like trousers.
			for (const int32 Span : { 7, 14 })
			{
				if (Column + Span < Columns && Row >= Shape->SewnRows) { Tie(Here, Point(Row, Column + Span), Hold); Threads.Last().bShape = true; }
			}
		}
	}
	for (int32 Row = Shape->SewnRows; Row < FMath::Min(Shape->ZippedRows, Rows); ++Row)		// the zip holds the two front edges together
	{
		Tie(Point(Row, 0), Point(Row, Columns - 1), 0.f);
	}
	PointWeight = FMath::Max(1.e-4f, float(Area) * Shape->Weight / (Rows * Columns));

	// What is drawn: the outside, the lining a little further in, and a strip round the edges to join them.
	const int32 Count = Rows * Columns;
	FDynamicMesh3 Drawn;
	Drawn.EnableAttributes();
	FDynamicMeshUVOverlay* Uvs = Drawn.Attributes()->PrimaryUV();
	FDynamicMeshNormalOverlay* Face = Drawn.Attributes()->PrimaryNormals();
	for (int32 Side = 0; Side < 2; ++Side)
	{
		for (int32 Index = 0; Index < Count; ++Index)
		{
			Drawn.AppendVertex(FVector3d(Rest[Index]));
			Uvs->AppendElement(FVector2f(float(Index % Columns) / (Columns - 1), float(Index / Columns) / (Rows - 1)));
			Face->AppendElement(FVector3f::UpVector);
		}
	}
	auto Add = [&](int32 A, int32 B, int32 C)
	{
		const FIndex3i Corners(A, B, C);
		const int32 Triangle = Drawn.AppendTriangle(Corners);
		if (Triangle >= 0)
		{
			Uvs->SetTriangle(Triangle, Corners);
			Face->SetTriangle(Triangle, Corners);
		}
	};
	for (int32 Row = 0; Row + 1 < Rows; ++Row)
	{
		for (int32 Column = 0; Column + 1 < Columns; ++Column)
		{
			const int32 A = Point(Row, Column), B = A + 1, C = Point(Row + 1, Column), D = C + 1;
			Add(A, C, B);
			Add(B, C, D);
			Add(Count + A, Count + B, Count + C);
			Add(Count + B, Count + D, Count + C);
		}
	}
	auto Rim = [&](int32 A, int32 B)
	{
		Add(A, Count + A, B);
		Add(B, Count + A, Count + B);
	};
	for (int32 Column = 0; Column + 1 < Columns; ++Column)
	{
		Rim(Point(Rows - 1, Column), Point(Rows - 1, Column + 1));
	}
	for (int32 Row = 0; Row + 1 < Rows; ++Row)
	{
		Rim(Point(Row, 0), Point(Row + 1, 0));
		Rim(Point(Row + 1, Columns - 1), Point(Row, Columns - 1));
	}
	SetMesh(MoveTemp(Drawn));
	SetMaterial(0, Shape->Material);
	Normals.SetNumZeroed(Count);
	Reset();
}

void UChaseCoat::PlacePins()
{
	ByHips = HipsBind * Body->GetBoneTransform(Hips).ToMatrixWithScale();
	const FMatrix ByWaist = WaistBind * Body->GetBoneTransform(Waist).ToMatrixWithScale();
	Pins.SetNum(Rows * Columns);
	for (int32 Index = 0; Index < Shape->SewnRows * Columns; ++Index)
	{
		Pins[Index] = (FVector(ByHips.TransformPosition(Shape->Rest[Index])) + FVector(ByWaist.TransformPosition(Shape->Rest[Index]))) * 0.5;
	}
	Shell.SetNum(FMath::Min(ShellRows, Rows) * Columns);
	ShellOut.SetNum(Shell.Num());
	for (int32 Row = 0; Row * Columns < Shell.Num(); ++Row)
	{
		const FVector Axis = (Shape->Rest[Point(Row, 0)] + Shape->Rest[Point(Row, Columns - 1)]) * 0.25 + Shape->Rest[Point(Row, Columns / 2)] * 0.5;
		for (int32 Column = 0; Column < Columns; ++Column)
		{
			const FVector& Cut = Shape->Rest[Point(Row, Column)];
			const FVector Out = (Cut - Axis).GetSafeNormal2D();
			Shell[Point(Row, Column)] = FVector(ByHips.TransformPosition(Cut - Out * (ShellDeep + ShellDeeper * Row)));
			ShellOut[Point(Row, Column)] = FVector(ByHips.TransformVector(Out)).GetSafeNormal();
		}
	}
}

void UChaseCoat::PlaceLimbs()
{
	for (FLimb& Limb : Limbs)
	{
		Limb.WasA = Limb.A;
		Limb.WasB = Limb.B;
		Limb.A = Body->GetBoneTransform(Limb.From).GetLocation();
		Limb.B = Body->GetBoneTransform(Limb.To).GetLocation();
	}
}

void UChaseCoat::Reset()
{
	PlacePins();
	PlaceLimbs();
	PlaceLimbs();
	Places.SetNum(Rows * Columns);
	for (int32 Index = 0; Index < Places.Num(); ++Index)
	{
		Places[Index] = Index < Shape->SewnRows * Columns ? Pins[Index] : FVector(ByHips.TransformPosition(Shape->Rest[Index]));
	}
	OldPins = Pins;
	OldShell = Shell;
	Before = Places;
	Speeds.Init(FVector::ZeroVector, Places.Num());
	bReady = true;
}

void UChaseCoat::Follow(float DeltaSeconds, const FVector& Wind)
{
	if (!bReady || DeltaSeconds <= 0.f)
	{
		return;
	}
	OldPins = Pins;
	OldShell = Shell;
	PlacePins();
	PlaceLimbs();
	if ((Pins[0] - OldPins[0]).SizeSquared() > FMath::Square(FMath::Max(Jump, 6000.f * DeltaSeconds)))
	{
		Reset();
	}
	else if (DeltaSeconds > LongestFrame)
	{
		const FVector Carried = (Pins[0] - OldPins[0]) * (1.0 - LongestFrame / DeltaSeconds);
		for (int32 Index = 0; Index < Places.Num(); ++Index)
		{
			Places[Index] += Carried;
			OldPins[Index] += Carried;
			if (OldShell.IsValidIndex(Index))
			{
				OldShell[Index] += Carried;
			}
		}
		for (FLimb& Limb : Limbs)
		{
			Limb.WasA += Carried;
			Limb.WasB += Carried;
		}
	}
	const FVector Middle = Body->GetBoneTransform(Hips).GetLocation();
	FHitResult Ground;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(ChaseCoat), false, GetOwner());
	Floor = GetWorld()->LineTraceSingleByChannel(Ground, Middle, Middle - FVector(0.f, 0.f, 180.f), ECC_Visibility, Query) ? Ground.ImpactPoint.Z + Gap : -1.e9f;

	const int32 Steps = FMath::Clamp(FMath::CeilToInt(DeltaSeconds / StepTime), 1, MaxSteps);
	const float Seconds = FMath::Min(DeltaSeconds, LongestFrame) / Steps;
	for (int32 Index = 0; Index < Steps; ++Index)
	{
		Step(Seconds, float(Index + 1) / Steps, 1.f / Steps, Wind);
	}
	Show();
}

void UChaseCoat::Step(float Seconds, float Share, float Slice, const FVector& Wind)
{
	Age += Seconds;
	const int32 Sewn = Shape->SewnRows * Columns;
	const FVector Along = (Pins[0] - OldPins[0]).GetSafeNormal();
	const FVector Core = Body->GetBoneTransform(Hips).GetLocation();

	// Air pushes on each piece of cloth across its face: half the weight of the air, times its speed twice over.
	for (int32 Row = 0; Row + 1 < Rows; ++Row)
	{
		for (int32 Column = 0; Column + 1 < Columns; ++Column)
		{
			const int32 A = Point(Row, Column), B = A + 1, C = Point(Row + 1, Column), D = C + 1;
			const FVector Across = (Places[D] - Places[A]) ^ (Places[C] - Places[B]);			// twice the area, cm2
			const double Size = Across.Size();
			if (Size < 1.e-3)
			{
				continue;
			}
			const FVector Out = Across / Size;
			const FVector Centre = (Places[A] + Places[B] + Places[C] + Places[D]) * 0.25;
			const FVector Speed = (Speeds[A] + Speeds[B] + Speeds[C] + Speeds[D]) * 0.25;
			FVector Rush = Wind - Speed;
			const double Fast = Rush.Size();
			// The air behind a running man is torn into swirls about as wide as he is.
			const FVector Where = Centre / 38.0 - Along * (Age * Fast / 60.0);
			Rush += FVector(FMath::PerlinNoise3D(Where), FMath::PerlinNoise3D(Where + FVector(31.7)), FMath::PerlinNoise3D(Where + FVector(77.1))) * Fast * 0.55;
			double Into = Rush.Dot(Out);
			if (((Centre - Core) * FVector(1.0, 1.0, 0.0)).Dot(Out * Into) < 0.0)
			{
				Into *= Cushion;
			}
			const double Force = 0.5 * AirWeight * Drag * Shape->Air * (Fast * 0.01) * (Into * 0.01) * (Size * 0.5e-4);		// N
			FVector Push = Out * (Force / (4.0 * PointWeight) * Seconds * 100.0);				// cm/s for each corner
			Push = Push.GetClampedToMaxSize(FMath::Abs(Into) * 0.5);							// air never throws cloth faster than it blows
			for (const int32 Corner : { A, B, C, D })
			{
				Speeds[Corner] += Push;
			}
		}
	}

	const float Keep = FMath::Exp(-Calm * Seconds);
	for (int32 Index = 0; Index < Places.Num(); ++Index)
	{
		Before[Index] = Places[Index];
		if (Index < Sewn)
		{
			Places[Index] = FMath::Lerp(OldPins[Index], Pins[Index], double(Share));
			continue;
		}
		Speeds[Index] = Speeds[Index] * Keep - FVector(0.f, 0.f, Gravity * Seconds);
		Places[Index] += Speeds[Index] * Seconds;
	}

	const float Light = 1.f / PointWeight;
	const float ShapeGive = ShapeTest.GetValueOnGameThread();
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		for (int32 Turn = 0; Turn < Threads.Num(); ++Turn)
		{
			const FThread& Thread = Threads[Turn];
			const float WeightA = Thread.A < Sewn ? 0.f : Light;
			const float WeightB = Thread.B < Sewn ? 0.f : Light;
			FVector Line = Places[Thread.B] - Places[Thread.A];
			const double Long = Line.Size();
			if (Long < 1.e-4)
			{
				continue;
			}
			const double Pull = (Long - Thread.Length) / (WeightA + WeightB + Thread.Give * (Thread.bShape ? ShapeGive : 1.f) / (Seconds * Seconds)) / Long;
			Line *= Pull;
			Places[Thread.A] += Line * WeightA;
			Places[Thread.B] -= Line * WeightB;
		}
	}

	// The flaps below the zip stay on their own side and out of the way of his legs.
	const FMatrix ToCut = ByHips.Inverse();
	for (int32 Index = Shape->ZippedRows * Columns; Index < Places.Num(); ++Index)
	{
		const FVector& Cut = Shape->Rest[Index];
		FVector Here = ToCut.TransformPosition(Places[Index] + (Pins[0] - OldPins[0]) * (1.0 - Share));
		const FVector Was = Here;
		Here.Y = FMath::Min(Here.Y, FMath::Max(Cut.Y, 0.0) + FlapAhead);
		const double Waistline = Shape->Rest[0].Z;
		const double Ceiling = Waistline - 3.0 + (Waistline - Cut.Z) * FlapRise * (0.75 + 0.6 * FMath::PerlinNoise2D(FVector2D((Index % Columns) * 0.09, Age * 1.9)));
		Here.Z -= FMath::Max(0.0, Here.Z - Ceiling) * 0.4;
		if (Cut.Y > -12.0 && Here.Y > -14.0)		// once it streams out behind him it may go where it likes
		{
			const double Side = Cut.X < 0.0 ? -1.0 : 1.0;
			Here.X = Side * FMath::Max(Here.X * Side, FMath::Abs(Cut.X) * FlapAside);
		}
		if (!Here.Equals(Was, 1.e-3))
		{
			Places[Index] += FVector(ByHips.TransformVector(Here - Was)) * 0.5;
		}
	}
	for (const FLimb& Limb : Limbs)
	{
		const FVector A = FMath::Lerp(Limb.WasA, Limb.A, double(Share));
		const FVector B = FMath::Lerp(Limb.WasB, Limb.B, double(Share));
		const FVector Carry = (Limb.A - Limb.WasA + Limb.B - Limb.WasB) * 0.5 * Slice;		// how far the limb moves in this step
		const FVector Bone = B - A;
		const double Square = FMath::Max(Bone.SizeSquared(), 1.0);
		for (int32 Index = Sewn; Index < Places.Num(); ++Index)
		{
			const double T = FMath::Clamp((Places[Index] - A).Dot(Bone) / Square, 0.0, 1.0);
			const FVector Off = Places[Index] - (A + Bone * T);
			const double Radius = FMath::Lerp(Limb.Wide, Limb.Narrow, float(T)) + Gap;
			const double Near = Off.SizeSquared();
			if (Near < Radius * Radius && Near > 1.e-6)
			{
				Places[Index] += Off * (Radius / FMath::Sqrt(Near) - 1.0);
				Places[Index] -= (Places[Index] - Before[Index] - Carry) * (Grip * Seconds * 60.0);		// wet cloth drags along with the leg
			}
		}
	}
	for (int32 Index = Sewn; Index < Shell.Num(); ++Index)
	{
		const double Behind = (FMath::Lerp(OldShell[Index], Shell[Index], double(Share)) - Places[Index]).Dot(ShellOut[Index]);
		if (Behind > 0.0)
		{
			Places[Index] += ShellOut[Index] * Behind;
		}
	}
	for (int32 Index = Sewn; Index < Places.Num(); ++Index)
	{
		if (Places[Index].Z < Floor)
		{
			Places[Index].Z = Floor;
			Places[Index] -= (Places[Index] - Before[Index]) * FVector(Grip, Grip, 0.0);
		}
	}
	for (int32 Index = 0; Index < Places.Num(); ++Index)
	{
		Speeds[Index] = (Places[Index] - Before[Index]) / Seconds;
	}
}

void UChaseCoat::Show()
{
	for (FVector& Normal : Normals)
	{
		Normal = FVector::ZeroVector;
	}
	for (int32 Row = 0; Row + 1 < Rows; ++Row)
	{
		for (int32 Column = 0; Column + 1 < Columns; ++Column)
		{
			const int32 A = Point(Row, Column), B = A + 1, C = Point(Row + 1, Column), D = C + 1;
			const FVector Across = (Places[C] - Places[B]) ^ (Places[D] - Places[A]);
			Normals[A] += Across;
			Normals[B] += Across;
			Normals[C] += Across;
			Normals[D] += Across;
		}
	}
	const FVector Middle = Places[Columns / 2];
	SetWorldLocation(Middle);
	const int32 Count = Rows * Columns;
	EditMesh([this, Count, &Middle](FDynamicMesh3& Drawn)
	{
		FDynamicMeshNormalOverlay* Face = Drawn.Attributes()->PrimaryNormals();
		for (int32 Index = 0; Index < Count; ++Index)
		{
			const FVector Out = Normals[Index].GetSafeNormal();
			const FVector Here = Places[Index] - Middle;
			Drawn.SetVertex(Index, FVector3d(Here));
			Drawn.SetVertex(Count + Index, FVector3d(Here - Out * Shape->Thickness));
			Face->SetElement(Index, FVector3f(Out));
			Face->SetElement(Count + Index, FVector3f(-Out));
		}
	}, EDynamicMeshComponentRenderUpdateMode::NoUpdate);
	FastNotifyVertexAttributesUpdated(EMeshRenderAttributeFlags::Positions | EMeshRenderAttributeFlags::VertexNormals);
}

float UChaseCoat::GetStretch() const
{
	float Most = 0.f;
	for (const FThread& Thread : Threads)
	{
		if (Thread.Give <= 0.f)
		{
			Most = FMath::Max(Most, float((Places[Thread.A] - Places[Thread.B]).Size()) / FMath::Max(Thread.Length, 0.1f) - 1.f);
		}
	}
	return Most;
}

float UChaseCoat::GetDepthInside() const
{
	double Most = 0.0;
	for (const FLimb& Limb : Limbs)
	{
		const FVector Bone = Limb.B - Limb.A;
		for (int32 Index = Shape ? Shape->SewnRows * Columns : 0; Index < Places.Num(); ++Index)
		{
			const double T = FMath::Clamp((Places[Index] - Limb.A).Dot(Bone) / FMath::Max(Bone.SizeSquared(), 1.0), 0.0, 1.0);
			Most = FMath::Max(Most, FMath::Lerp(Limb.Wide, Limb.Narrow, float(T)) - (Places[Index] - Limb.A - Bone * T).Size());
		}
	}
	return float(Most);
}
