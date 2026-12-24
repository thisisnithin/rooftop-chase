#include "ChaseTraffic.h"
#include "Algo/BinarySearch.h"
#include "Async/ParallelFor.h"
#include "Camera/PlayerCameraManager.h"
#include "ClaudeGame.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/TextureLightProfile.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Math/Float16.h"
#include "TextureResource.h"

namespace
{
	// How people drive: the Intelligent Driver Model (Treiber, Hennecke and Helbing, 2000).
	constexpr float PushMax = 170.f;			// cm/s2 a driver speeds up
	constexpr float BrakeEasy = 220.f;			// cm/s2 of a calm stop
	constexpr float BrakeHard = 900.f;
	constexpr float KeepTime = 1.25f;			// s to the car ahead
	constexpr float KeepGap = 190.f;			// cm between bumpers when standing
	constexpr float LookAhead = 9000.f;			// cm
	constexpr float Amber = 3.f;				// s, the same as in M_SignalLamp
	constexpr float BlinkFrom = 4500.f;			// cm before a turn that the indicator goes on
	constexpr float TurnAngle = 35.f;			// degrees that count as a turn
	constexpr float NoGap = 1.e6f;
	constexpr float HeroWide = 170.f;			// cm to either side of a car's path in which he is in the way
	constexpr float LongestStep = 0.05f;		// s
	constexpr float WheelReach = 9000.f;		// cm; wheels further away are not seen to turn
	constexpr float GlassReach = 13000.f;		// cm; past it a dark opening looks the same as glass
	constexpr int32 LookData = 4;				// paint, braking, indicator, cm rolled

	constexpr int32 LitCars = 36;
	constexpr float LitReach = 16000.f;			// cm from the camera
	constexpr float LitFade = 4000.f;			// cm over which the lights fade in, so they never pop
	constexpr float KeepLit = 0.8f;				// a car that has lights counts as this much nearer, so they do not jump about
	constexpr float BeamReach = 5500.f;			// cm
	constexpr float BeamAxis = 8.f;				// degrees below level that the light points. Only the middle of its cone: where the beam ends is up to GetDipped
	constexpr float BeamInner = 26.f;			// degrees, half the cone
	constexpr float BeamOuter = 44.f;
	constexpr int32 BeamCells = 1024;			// 0.18 degrees each, so the cut-off stays sharp
	constexpr float BeamPeak = 18400.f;			// cd, the most GetDipped gives. The same in M_CarHead
	constexpr float BeamHaze = 0.04f;			// rain is thinner than fog: a beam shows, but never as a white wall
	constexpr float HazeNear = 1500.f;			// cm; cars this close together light the same air
	constexpr float HazeShare = 0.35f;			// how much each such neighbour takes off the haze of a car
	constexpr int32 SolidCars = 20;
	constexpr float SolidReach = 5000.f;		// cm from the hero
	constexpr float HideFrom = 15000.f;			// cm; a car that leaves the map comes back in at least this far from the camera

	/**
	 * Candela that a real dipped headlight sends Kerb degrees towards the kerb and Up degrees above level.
	 * Kept inside the limits for a class B passing beam in UN Regulation No. 112, 6.2.4, mirrored for driving on the left:
	 * 10100 or more at 0.57 down 1.15 to the kerb, 350 or less at 0.57 up 3.43 towards oncoming drivers, 625 or less in zone III above.
	 */
	float GetDipped(float Kerb, float Up)
	{
		// Level and 1% down on the side of oncoming drivers, rising at 15 degrees towards the kerb.
		const float Cut = -0.57f + 0.268f * FMath::Clamp(Kerb, 0.f, 5.86f);
		const float Drop = Cut - Up;
		const float Wide = FMath::Exp(-FMath::Square((Kerb - 1.f) / 5.f)) + 0.16f * FMath::Exp(-FMath::Square(Kerb / 22.f));
		const float Main = 16000.f * Wide * FMath::SmoothStep(-0.1f, 0.3f, Drop) / (1.f + FMath::Pow(FMath::Max(Drop, 0.f) / 3.f, 1.5f));
		const float Stray = 330.f * FMath::Exp(-FMath::Max(-Drop, 0.f) / 4.f) * FMath::Exp(-FMath::Square(Kerb / 25.f)) + 40.f;
		return Main + Stray;
	}

	/** The beam as a light profile. Across: 0 to 180 degrees off the way the light points. Down: once round it, the way ComputeLightProfileMultiplier reads it. */
	UTextureLightProfile* MakeBeam()
	{
		// The engine keeps profiles at 256 cells, 0.7 degrees each, which would blur the cut-off.
		if (IConsoleVariable* Cells = IConsoleManager::Get().FindConsoleVariable(TEXT("r.IESAtlas.Resolution")))
		{
			Cells->Set(BeamCells, ECVF_SetByGameSetting);
		}
		TArray<FFloat16> Shares;
		Shares.SetNumZeroed(BeamCells * BeamCells);
		const FRotator Down(-BeamAxis, 0.f, 0.f);
		ParallelFor(BeamCells, [&Shares, &Down](int32 Row)
		{
			const float Round = ((Row + 0.5f) / BeamCells - 0.5f) * 2.f * UE_PI;
			for (int32 Column = 0; Column < BeamCells; ++Column)
			{
				const float Off = (Column + 0.5f) / BeamCells * UE_PI;
				if (Off > FMath::DegreesToRadians(BeamOuter + 2.f))
				{
					break;
				}
				const FVector Way = Down.RotateVector(FVector(FMath::Cos(Off), FMath::Sin(Off) * FMath::Cos(Round), FMath::Sin(Off) * FMath::Sin(Round)));
				const float Up = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(static_cast<float>(Way.Z), -1.f, 1.f)));
				const float Kerb = -FMath::RadiansToDegrees(FMath::Atan2(static_cast<float>(Way.Y), static_cast<float>(Way.X)));
				Shares[Row * BeamCells + Column] = FFloat16(GetDipped(Kerb, Up) / BeamPeak);
			}
		});
		UTextureLightProfile* Made = NewObject<UTextureLightProfile>(GetTransientPackage(), NAME_None, RF_Transient);
		Made->SetPlatformData(new FTexturePlatformData());
		Made->GetPlatformData()->SizeX = BeamCells;
		Made->GetPlatformData()->SizeY = BeamCells;
		Made->GetPlatformData()->SetNumSlices(1);
		Made->GetPlatformData()->PixelFormat = PF_R16F;
		FTexture2DMipMap* Mip = new FTexture2DMipMap(BeamCells, BeamCells, 1);
		Made->GetPlatformData()->Mips.Add(Mip);
		const int64 Bytes = static_cast<int64>(Shares.Num()) * sizeof(FFloat16);
		Mip->BulkData.Lock(LOCK_READ_WRITE);
		FMemory::Memcpy(Mip->BulkData.Realloc(Bytes), Shares.GetData(), Bytes);
		Mip->BulkData.Unlock();
		Made->bNotOfflineProcessed = true;
		Made->SRGB = false;
		Made->CompressionSettings = TC_HDR;
		Made->AddressX = TA_Clamp;
		Made->AddressY = TA_Clamp;
		Made->TextureMultiplier = 1.f;			// the profile only shapes the light: HeadBrightness is its brightest point
		Made->UpdateResource();
		return Made;
	}
}

AChaseTraffic::AChaseTraffic()
{
	PrimaryActorTick.bCanEverTick = true;		// the cars drive
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

int32 AChaseTraffic::AddModel(UStaticMesh* Mesh, UStaticMesh* Glass, FVector HeadLamp, FVector TailLamp, FVector Size, float Axle, float Bonnet)
{
	FChaseCarModel& Model = Models.AddDefaulted_GetRef();
	Model.Mesh = Mesh;
	Model.Glass = Glass;
	Model.HeadLamp = HeadLamp;
	Model.TailLamp = TailLamp;
	Model.Size = Size;
	Model.Axle = Axle;
	Model.Bonnet = Bonnet;
	return Models.Num() - 1;
}

int32 AChaseTraffic::AddLane(const TArray<FVector>& Points, float Speed, const TArray<int32>& Next, const TArray<float>& Odds, int32 Light)
{
	FChaseLane& Lane = Lanes.AddDefaulted_GetRef();
	Lane.Points = Points;
	Lane.Speed = Speed;
	Lane.Next = Next;
	Lane.Odds = Odds;
	Lane.Light = Light;
	return Lanes.Num() - 1;
}

int32 AChaseTraffic::AddLight(float Cycle, float Start, float Green)
{
	FChaseLight& Light = Lights.AddDefaulted_GetRef();
	Light.Cycle = Cycle;
	Light.Start = Start;
	Light.Green = Green;
	return Lights.Num() - 1;
}

void AChaseTraffic::AddCar(int32 Model, int32 Lane, float At, float Paint)
{
	FChaseCar& Car = Cars.AddDefaulted_GetRef();
	Car.Model = Model;
	Car.Lane = Lane;
	Car.At = At;
	Car.Paint = Paint;
}

void AChaseTraffic::BeginPlay()
{
	Super::BeginPlay();
	int32 Broken = 0;
	for (int32 Index = 0; Index < Lanes.Num(); ++Index)
	{
		FChaseLane& Lane = Lanes[Index];
		if (Lane.Points.Num() < 2 || Lane.Next.Num() != Lane.Odds.Num() || Lane.Next.ContainsByPredicate([this](int32 Next) { return !Lanes.IsValidIndex(Next); }))
		{
			++Broken;
			Lane.Points = { FVector::ZeroVector, FVector(1.0, 0.0, 0.0) };
			Lane.Next.Reset();
			Lane.Odds.Reset();
		}
		for (int32 Point = 0; Point < Lane.Points.Num(); ++Point)
		{
			Lane.Long += Point ? FVector::Dist(Lane.Points[Point - 1], Lane.Points[Point]) : 0.f;
			Lane.Along.Add(Lane.Long);
		}
		for (const int32 Next : Lane.Next)
		{
			Lanes[Next].Before.Add(Index);
		}
		if (!Lights.IsValidIndex(Lane.Light))
		{
			Lane.Light = INDEX_NONE;
		}
		const float From = (Lane.Points[1] - Lane.Points[0]).Rotation().Yaw;
		Lane.Turn = FMath::FindDeltaAngleDegrees(From, (Lane.Points.Last() - Lane.Points.Last(1)).Rotation().Yaw);
	}
	for (int32 Index = 0; Index < Lanes.Num(); ++Index)
	{
		if (Lanes[Index].Before.IsEmpty() && !Lanes[Index].Next.IsEmpty())
		{
			Entries.Add(Index);
		}
	}
	const int32 Lost = Cars.RemoveAll([this](const FChaseCar& Car) { return !Models.IsValidIndex(Car.Model) || !Models[Car.Model].Mesh || !Lanes.IsValidIndex(Car.Lane); });
	if (Broken > 0 || Lost > 0 || Cars.IsEmpty() || Entries.IsEmpty())
	{
		UE_LOG(LogChase, Error, TEXT("%s: %d lanes are broken, %d cars have no model or lane, %d cars and %d ways in are left."), *GetName(), Broken, Lost, Cars.Num(), Entries.Num());
	}
	for (FChaseCarModel& Model : Models)
	{
		auto MakeCopies = [this](UStaticMesh* Mesh)
		{
			UInstancedStaticMeshComponent* Copy = NewObject<UInstancedStaticMeshComponent>(this);
			Copy->SetMobility(EComponentMobility::Movable);
			Copy->SetStaticMesh(Mesh);
			Copy->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Copy->SetNumCustomDataFloats(LookData);
			Copy->SetupAttachment(RootComponent);
			return Copy;
		};
		UInstancedStaticMeshComponent* Body = MakeCopies(Model.Mesh);
		Body->SetWorldPositionOffsetDisableDistance(WheelReach);
		Body->RegisterComponent();
		Copies.Add(Body);
		UInstancedStaticMeshComponent* Glass = MakeCopies(Model.Glass);
		Glass->SetCastShadow(false);
		Glass->bVisibleInRayTracing = false;
		Glass->SetCullDistances(GlassReach * 0.8f, GlassReach);
		Glass->RegisterComponent();
		Windows.Add(Glass);
	}
	Cars.Sort([](const FChaseCar& A, const FChaseCar& B) { return A.Lane != B.Lane ? A.Lane < B.Lane : A.At > B.At; });
	for (int32 Index = 0; Index < Cars.Num(); ++Index)
	{
		FChaseCar& Car = Cars[Index];
		Car.Copy = Copies[Car.Model]->AddInstance(FTransform::Identity, true);
		Windows[Car.Model]->AddInstance(FTransform::Identity, true);
		Models[Car.Model].Places.Add(FTransform::Identity);
		Models[Car.Model].Data.AddZeroed(LookData);
		Lanes[Car.Lane].Queue.Add(Index);
		Car.Haste = FMath::FRandRange(0.88f, 1.08f);
		Car.Speed = Lanes[Car.Lane].Speed * 0.6f;
		ChooseNext(Car);
	}
	Pushes.SetNumZeroed(Cars.Num());
	Beam = MakeBeam();
	for (int32 Index = 0; Index < LitCars; ++Index)
	{
		for (int32 Side = 0; Side < 2; ++Side)
		{
			USpotLightComponent* Head = NewObject<USpotLightComponent>(this);
			Head->SetMobility(EComponentMobility::Movable);
			Head->SetupAttachment(RootComponent);
			Head->SetIntensityUnits(ELightUnits::Candelas);
			Head->SetLightColor(FLinearColor(1.f, 0.93f, 0.82f));
			Head->SetAttenuationRadius(BeamReach);
			Head->SetInnerConeAngle(BeamInner);
			Head->SetOuterConeAngle(BeamOuter);
			Head->SetIESTexture(Beam);
			Head->SetSourceRadius(6.f);
			Head->SetVolumetricScatteringIntensity(BeamHaze);
			Head->SetVisibility(false);
			Head->RegisterComponent();
			HeadLights.Add(Head);
		}
		UPointLightComponent* Tail = NewObject<UPointLightComponent>(this);
		Tail->SetMobility(EComponentMobility::Movable);
		Tail->SetupAttachment(RootComponent);
		Tail->SetIntensityUnits(ELightUnits::Candelas);
		Tail->SetLightColor(FLinearColor(1.f, 0.03f, 0.01f));
		Tail->SetAttenuationRadius(900.f);
		Tail->SetSourceRadius(10.f);
		Tail->SetVisibility(false);
		Tail->RegisterComponent();
		TailLights.Add(Tail);
		Lit.Add(INDEX_NONE);
	}
	for (int32 Index = 0; Index < SolidCars; ++Index)
	{
		for (int32 Part = 0; Part < 2; ++Part)
		{
			UBoxComponent* Box = NewObject<UBoxComponent>(this);
			Box->SetMobility(EComponentMobility::Movable);
			Box->SetupAttachment(RootComponent);
			Box->SetCollisionProfileName(TEXT("BlockAllDynamic"));
			Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Box->SetGenerateOverlapEvents(false);
			Box->RegisterComponent();
			Solids.Add(Box);
		}
		Hard.Add(INDEX_NONE);
	}
}

void AChaseTraffic::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Drive(FMath::Min(DeltaSeconds, LongestStep));
	PlaceCars();
	PlaceLights();
	PlaceSolids();
}

// --- Driving -----------------------------------------------------------------

bool AChaseTraffic::IsGreen(int32 Light, float& SecondsSinceRed) const
{
	const FChaseLight& Lamp = Lights[Light];
	const float Time = FMath::Fmod(GetWorld()->GetTimeSeconds() - Lamp.Start + Lamp.Cycle, Lamp.Cycle);
	SecondsSinceRed = Time - Lamp.Green;
	return Time < Lamp.Green;
}

void AChaseTraffic::ChooseNext(FChaseCar& Car)
{
	const FChaseLane& Lane = Lanes[Car.Lane];
	float All = 0.f;
	for (const float Odd : Lane.Odds)
	{
		All += Odd;
	}
	float Draw = FMath::FRand() * All;
	Car.Choice = 0;
	for (int32 Index = 0; Index < Lane.Odds.Num(); ++Index)
	{
		Draw -= Lane.Odds[Index];
		if (Draw <= 0.f)
		{
			Car.Choice = Index;
			break;
		}
	}
}

float AChaseTraffic::GetPush(const FChaseCar& Car, int32 Index, const FVector& HeroFeet, bool bHero) const
{
	const FChaseLane& Lane = Lanes[Car.Lane];
	const float Half = Models[Car.Model].Size.X;
	float Wanted = Lane.Speed * Car.Haste;
	float Gap = NoGap;
	float Closing = 0.f;
	auto Behind = [&](float NewGap, float LeadSpeed)
	{
		if (NewGap < Gap)
		{
			Gap = NewGap;
			Closing = Car.Speed - LeadSpeed;
		}
	};
	const int32 Rank = Lane.Queue.Find(Index);
	float Left = Lane.Long - Car.At;			// cm to the end of the lanes looked at so far
	if (Rank > 0)
	{
		const FChaseCar& Lead = Cars[Lane.Queue[Rank - 1]];
		Behind(Lead.At - Car.At - Half - Models[Lead.Model].Size.X, Lead.Speed);
	}
	else
	{
		const float ToLine = Left - Half;
		if (Lane.Light != INDEX_NONE && ToLine > -60.f)
		{
			float SinceRed = 0.f;
			const bool bGreen = IsGreen(Lane.Light, SinceRed);
			const bool bCannotStop = SinceRed < Amber && FMath::Square(Car.Speed) / (2.f * BrakeEasy * 1.6f) > ToLine;
			bool bFull = false;
			if (bGreen && !Lane.Next.IsEmpty())
			{
				// Do not drive into a junction that cannot be left again.
				const FChaseLane& Over = Lanes[Lane.Next[Car.Choice]];
				if (!Over.Next.IsEmpty())
				{
					const FChaseLane& Out = Lanes[Over.Next[0]];
					float Room = Out.Long;
					if (!Out.Queue.IsEmpty())
					{
						const FChaseCar& Rear = Cars[Out.Queue.Last()];
						Room = Rear.Speed > 250.f ? NoGap : Rear.At - Models[Rear.Model].Size.X;
					}
					for (const int32 Other : Over.Queue)
					{
						Room -= 2.f * Models[Cars[Other].Model].Size.X + KeepGap;
					}
					bFull = Room < 2.f * Half + KeepGap;
				}
			}
			if (!bCannotStop && (!bGreen || bFull))
			{
				Behind(ToLine + KeepGap * 0.6f, 0.f);
			}
		}
		// Cars further on, and cars from other lanes that will be in front of it where the lanes join.
		int32 Here = Car.Lane;
		int32 Choice = Car.Choice;
		for (int32 Step = 0; Step < 4 && Left < LookAhead && Lanes[Here].Next.IsValidIndex(Choice); ++Step)
		{
			const int32 To = Lanes[Here].Next[Choice];
			Wanted = FMath::Min(Wanted, FMath::Sqrt(FMath::Square(Lanes[To].Speed * Car.Haste) + 2.f * BrakeEasy * 0.6f * FMath::Max(0.f, Left)));
			for (const int32 Other : Lanes[To].Before)
			{
				if (Other != Here && !Lanes[Other].Queue.IsEmpty())
				{
					const FChaseCar& Rival = Cars[Lanes[Other].Queue[0]];
					const float RivalLeft = Lanes[Other].Long - Rival.At;
					const bool bComing = Lanes[Other].Light == INDEX_NONE && Lanes[Other].Next[Rival.Choice] == To;
					if (bComing && RivalLeft < 2500.f && (RivalLeft < Left || (RivalLeft == Left && Lanes[Other].Queue[0] < Index)))
					{
						Behind(FMath::Max(Left - RivalLeft - Half - Models[Rival.Model].Size.X, 20.f), Rival.Speed);
					}
				}
			}
			if (!Lanes[To].Queue.IsEmpty())
			{
				const FChaseCar& Lead = Cars[Lanes[To].Queue.Last()];
				Behind(Left + Lead.At - Half - Models[Lead.Model].Size.X, Lead.Speed);
				break;
			}
			Left += Lanes[To].Long;
			Here = To;
			Choice = 0;
		}
	}
	if (bHero)
	{
		const FVector Local = Car.Place.InverseTransformPositionNoScale(HeroFeet);
		if (Local.X > Half * 0.5f && Local.X < 4500.f && FMath::Abs(Local.Y) < HeroWide && FMath::Abs(Local.Z) < 150.f)
		{
			Behind(FMath::Max(Local.X - Half - 80.f, 1.f), 0.f);
		}
	}
	const float Close = FMath::Max(KeepGap + Car.Speed * KeepTime + Car.Speed * Closing / (2.f * FMath::Sqrt(PushMax * BrakeEasy)), KeepGap * 0.5f);
	const float Push = PushMax * (1.f - FMath::Pow(Car.Speed / FMath::Max(Wanted, 1.f), 4.f) - FMath::Square(Close / FMath::Max(Gap, 5.f)));
	return FMath::Clamp(Push, -BrakeHard, PushMax);
}

void AChaseTraffic::EnterLane(int32 Index, int32 Lane, float At)
{
	FChaseCar& Car = Cars[Index];
	Lanes[Car.Lane].Queue.Remove(Index);
	Car.Last = Car.Lane;
	Car.Lane = Lane;
	Car.At = At;
	int32 Rank = Lanes[Lane].Queue.Num();
	while (Rank > 0 && Cars[Lanes[Lane].Queue[Rank - 1]].At < At)
	{
		--Rank;
	}
	Lanes[Lane].Queue.Insert(Index, Rank);
	ChooseNext(Car);
}

void AChaseTraffic::Drive(float DeltaSeconds)
{
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const APawn* Hero = Player ? Player->GetPawn() : nullptr;
	const FVector Feet = Hero ? Hero->GetActorLocation() - FVector(0.0, 0.0, 92.0) : FVector::ZeroVector;
	const FVector Eye = Player && Player->PlayerCameraManager ? Player->PlayerCameraManager->GetCameraLocation() : FVector::ZeroVector;
	ParallelFor(Cars.Num(), [this, &Feet, Hero](int32 Index)
	{
		const FChaseCar& Car = Cars[Index];
		Pushes[Index] = GetPush(Car, Index, Feet, Hero && FVector::DistSquared(Car.Place.GetLocation(), Feet) < FMath::Square(5000.f));
	});
	for (int32 Index = 0; Index < Cars.Num(); ++Index)
	{
		FChaseCar& Car = Cars[Index];
		Car.bTeleported = false;
		Car.Speed = FMath::Max(0.f, Car.Speed + Pushes[Index] * DeltaSeconds);
		Car.Braking = FMath::FInterpConstantTo(Car.Braking, Pushes[Index] < -60.f || Car.Speed < 15.f ? 1.f : 0.f, DeltaSeconds, 8.f);
		Car.At += Car.Speed * DeltaSeconds;
		Car.Rolled += Car.Speed * DeltaSeconds;
		const FChaseLane& Lane = Lanes[Car.Lane];
		if (Car.At <= Lane.Long)
		{
			continue;
		}
		if (!Lane.Next.IsEmpty())
		{
			EnterLane(Index, Lane.Next[Car.Choice], Car.At - Lane.Long);
			continue;
		}
		// The road leaves the map here. It comes in again somewhere out of sight.
		Car.At = Lane.Long;
		Car.Speed = 0.f;
		const int32 Entry = Entries.IsEmpty() ? INDEX_NONE : Entries[FMath::RandRange(0, Entries.Num() - 1)];
		if (Entry != INDEX_NONE && FVector::DistSquared(Lanes[Entry].Points[0], Eye) > FMath::Square(HideFrom)
			&& (Lanes[Entry].Queue.IsEmpty() || Cars[Lanes[Entry].Queue.Last()].At > 1800.f))
		{
			EnterLane(Index, Entry, 0.f);
			Car.Last = INDEX_NONE;
			Car.Speed = Lanes[Entry].Speed * 0.7f;
			Car.bTeleported = true;
		}
	}
}

FVector AChaseTraffic::CountTrouble() const
{
	FVector Found(0.0, 0.0, Cars.Num());
	for (int32 A = 0; A < Cars.Num(); ++A)
	{
		Found.Y += Cars[A].Speed < 15.f ? 1.0 : 0.0;
		const FVector Size = Models[Cars[A].Model].Size;
		for (int32 B = 0; B < Cars.Num(); ++B)
		{
			const FVector Local = Cars[A].Place.InverseTransformPositionNoScale(Cars[B].Place.GetLocation());
			if (A != B && FMath::Abs(Local.X) < Size.X && FMath::Abs(Local.Y) < Size.Y && FMath::Abs(Local.Z) < 200.0)
			{
				Found.X += 1.0;
				break;
			}
		}
	}
	return Found;
}

// --- Showing them ------------------------------------------------------------

FVector AChaseTraffic::PointOn(const FChaseLane& Lane, float Distance)
{
	const int32 Point = FMath::Clamp(Algo::UpperBound(Lane.Along, Distance) - 1, 0, Lane.Points.Num() - 2);
	const float Long = FMath::Max(1.f, Lane.Along[Point + 1] - Lane.Along[Point]);
	return Lane.Points[Point] + (Lane.Points[Point + 1] - Lane.Points[Point]) * ((Distance - Lane.Along[Point]) / Long);
}

FVector AChaseTraffic::PointAt(const FChaseCar& Car, float At) const
{
	const FChaseLane& Lane = Lanes[Car.Lane];
	if (At < 0.f && Lanes.IsValidIndex(Car.Last))
	{
		return PointOn(Lanes[Car.Last], Lanes[Car.Last].Long + At);
	}
	if (At > Lane.Long && Lane.Next.IsValidIndex(Car.Choice))
	{
		return PointOn(Lanes[Lane.Next[Car.Choice]], At - Lane.Long);
	}
	return PointOn(Lane, At);
}

void AChaseTraffic::PlaceCars()
{
	ParallelFor(Cars.Num(), [this](int32 Index)
	{
		FChaseCar& Car = Cars[Index];
		FChaseCarModel& Model = Models[Car.Model];
		const FVector Back = PointAt(Car, Car.At - Model.Axle);
		const FVector Front = PointAt(Car, Car.At + Model.Axle);
		Car.Place = FTransform((Front - Back).Rotation(), (Front + Back) * 0.5f);
		Model.Places[Car.Copy] = Car.Place;
		float* Look = &Model.Data[Car.Copy * LookData];
		Look[0] = Car.Paint;
		Look[1] = Car.Braking;
		const FChaseLane& Lane = Lanes[Car.Lane];
		float Turn = Lane.Next.IsValidIndex(Car.Choice) && Lane.Long - Car.At < BlinkFrom ? Lanes[Lane.Next[Car.Choice]].Turn : 0.f;
		Turn = FMath::Abs(Lane.Turn) > TurnAngle && Lane.Long < 6000.f ? Lane.Turn : Turn;
		Look[2] = Turn < -TurnAngle ? 1.f : Turn > TurnAngle ? 2.f : 0.f;
		Look[3] = FMath::Fmod(Car.Rolled, 100000.f);
	});
	for (int32 Index = 0; Index < Models.Num(); ++Index)
	{
		FChaseCarModel& Model = Models[Index];
		for (UInstancedStaticMeshComponent* Part : { Copies[Index].Get(), Windows[Index].Get() })
		{
			for (int32 Copy = 0; Copy < Model.Places.Num(); ++Copy)
			{
				Part->SetCustomData(Copy, MakeArrayView(&Model.Data[Copy * LookData], LookData), false);
			}
			if (Model.Places.Num() > 0)
			{
				Part->BatchUpdateInstancesTransforms(0, Model.Places, true, true, false);
			}
		}
	}
}

void AChaseTraffic::PlaceSolids()
{
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	const APawn* Hero = Player ? Player->GetPawn() : nullptr;
	if (!Hero)
	{
		return;
	}
	const FVector At = Hero->GetActorLocation();
	TArray<TPair<float, int32>, TInlineAllocator<256>> Near;
	for (int32 Index = 0; Index < Cars.Num(); ++Index)
	{
		const float Away = FVector::DistSquared(At, Cars[Index].Place.GetLocation());
		if (Away < FMath::Square(SolidReach))
		{
			Near.Emplace(Hard.Contains(Index) ? Away * KeepLit : Away, Index);
		}
	}
	Near.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	Near.SetNum(FMath::Min(Near.Num(), SolidCars));
	TArray<int32, TInlineAllocator<SolidCars>> Waiting;
	for (const TPair<float, int32>& One : Near)
	{
		if (!Hard.Contains(One.Value))
		{
			Waiting.Add(One.Value);
		}
	}
	for (int32 Slot = 0; Slot < SolidCars; ++Slot)
	{
		bool bNew = false;
		if (!Near.ContainsByPredicate([this, Slot](const TPair<float, int32>& One) { return One.Value == Hard[Slot]; }))
		{
			Hard[Slot] = Waiting.IsEmpty() ? INDEX_NONE : Waiting.Pop();
			bNew = true;
		}
		for (int32 Part = 0; Part < 2; ++Part)
		{
			UBoxComponent* Box = Solids[Slot * 2 + Part];
			const FChaseCarModel* Model = Hard[Slot] == INDEX_NONE ? nullptr : &Models[Cars[Hard[Slot]].Model];
			const bool bUsed = Model && (Part == 0 || Model->Bonnet > 0.f);
			if (!bUsed)
			{
				Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				continue;
			}
			const float Low = Part ? Model->Bonnet : 0.f;
			const float High = Part || Model->Bonnet <= 0.f ? Model->Size.Z : Model->Bonnet;
			const FTransform& Place = Cars[Hard[Slot]].Place;
			if (bNew)
			{
				Box->SetBoxExtent(FVector(Model->Size.X * (Part ? 0.52f : 1.f), Model->Size.Y * (Part ? 0.78f : 1.f), (High - Low) * 0.5f), false);
			}
			Box->SetWorldTransform(FTransform(Place.GetRotation(), Place.TransformPosition(FVector(Part ? -30.f : 0.f, 0.f, (High + Low) * 0.5f))), false, nullptr, bNew || Cars[Hard[Slot]].bTeleported ? ETeleportType::TeleportPhysics : ETeleportType::None);
			Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		}
	}
}

void AChaseTraffic::PlaceLights()
{
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager)
	{
		return;
	}
	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
	TArray<TPair<float, int32>, TInlineAllocator<256>> Near;
	for (int32 Index = 0; Index < Cars.Num(); ++Index)
	{
		if (Models[Cars[Index].Model].HeadLamp.IsZero())
		{
			continue;
		}
		const float Away = FVector::Dist(Eye, Cars[Index].Place.GetLocation());
		if (Away < LitReach)
		{
			Near.Emplace(Lit.Contains(Index) ? Away * KeepLit : Away, Index);
		}
	}
	TArray<FVector, TInlineAllocator<256>> Neighbours;
	for (const TPair<float, int32>& One : Near)
	{
		Neighbours.Add(Cars[One.Value].Place.GetLocation());
	}
	Near.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	if (Near.Num() > LitCars)
	{
		Near.SetNum(LitCars);
	}
	// Lights stay on the car they are on for as long as it is among the nearest.
	TArray<int32, TInlineAllocator<LitCars>> Waiting;
	for (const TPair<float, int32>& One : Near)
	{
		if (!Lit.Contains(One.Value))
		{
			Waiting.Add(One.Value);
		}
	}
	for (int32 Slot = 0; Slot < LitCars; ++Slot)
	{
		if (!Near.ContainsByPredicate([this, Slot](const TPair<float, int32>& One) { return One.Value == Lit[Slot]; }))
		{
			Lit[Slot] = Waiting.IsEmpty() ? INDEX_NONE : Waiting.Pop();
		}
		const bool bOn = Lit[Slot] != INDEX_NONE;
		HeadLights[Slot * 2]->SetVisibility(bOn);
		HeadLights[Slot * 2 + 1]->SetVisibility(bOn);
		TailLights[Slot]->SetVisibility(bOn);
		if (!bOn)
		{
			continue;
		}
		const FChaseCar& Car = Cars[Lit[Slot]];
		const FChaseCarModel& Model = Models[Car.Model];
		const float Share = FMath::Clamp((LitReach - FVector::Dist(Eye, Car.Place.GetLocation())) / LitFade, 0.f, 1.f);
		const FQuat Aim = Car.Place.GetRotation() * FRotator(-BeamAxis, 0.f, 0.f).Quaternion();
		// In a queue the beams light the same air many times over, so each car adds less to it.
		float Crowd = -1.f;			// it finds itself too
		for (const FVector& Neighbour : Neighbours)
		{
			const float Away = FVector::DistSquared(Neighbour, Car.Place.GetLocation());
			Crowd += Away < FMath::Square(3.f * HazeNear) ? FMath::Exp(-Away / FMath::Square(HazeNear)) : 0.f;
		}
		const float Haze = BeamHaze / (1.f + HazeShare * FMath::Max(Crowd, 0.f));
		for (int32 Side = 0; Side < 2; ++Side)
		{
			const FVector Lamp = Model.HeadLamp * FVector(1.f, Side ? -1.f : 1.f, 1.f);
			HeadLights[Slot * 2 + Side]->SetWorldLocationAndRotation(Car.Place.TransformPosition(Lamp), Aim);
			HeadLights[Slot * 2 + Side]->SetIntensity(HeadBrightness * Share);
			HeadLights[Slot * 2 + Side]->SetVolumetricScatteringIntensity(Haze);
		}
		TailLights[Slot]->SetWorldLocation(Car.Place.TransformPosition(Model.TailLamp * FVector(1.f, 0.f, 1.f)));
		TailLights[Slot]->SetIntensity(TailBrightness * FMath::Lerp(1.f, 4.5f, Car.Braking) * Share);
	}
}
