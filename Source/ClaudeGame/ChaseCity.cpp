#include "ChaseCity.h"
#include "Camera/PlayerCameraManager.h"
#include "ChaseNoise.h"
#include "ClaudeGame.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/PlayerController.h"

namespace
{
	/** The kinds of front, as BAYS in facade_kit.py and SPAN in city_model.py. Metres. */
	struct FStyle
	{
		float Bay;
		float Floor;
		int32 Span;			// windows to a room
		float Pier;
		float Band;
	};
	constexpr FStyle Styles[] = { { 2.4f, 3.6f, 2, 0.95f, 1.25f }, { 3.6f, 3.8f, 1, 0.25f, 1.55f }, { 1.8f, 3.7f, 3, 0.40f, 0.55f }, { 1.6f, 3.9f, 3, 0.10f, 0.22f }, { 2.2f, 3.4f, 2, 1.10f, 1.50f } };
	constexpr float RoomWide = 4.8f;
	constexpr float RoomDeep = 5.5f;
	constexpr float RoomHigh = 3.6f;
	constexpr int32 LookSize = 4;				// numbers that come with every piece
	constexpr float LetGo = 1.25f;				// a front stays until its building is this much further away than FrontReach
	constexpr double ShowTime = 0.0012;			// s of every frame that may go into putting pieces up
	constexpr int32 PlanAtOnce = 24;
	constexpr float Cut = 5000.f;				// cm; a building nearer than this must not wait
	TAutoConsoleVariable<float> ReachTest(TEXT("chase.FrontReach"), 0.f, TEXT("Cm from the camera within which buildings get their real front. 0 uses the city's own setting."));
	TAutoConsoleVariable<float> TraceTest(TEXT("chase.FrontTrace"), 1.f, TEXT("0 keeps real fronts out of ray tracing."));
	const TCHAR* const FlatSlots[] = { TEXT("Front"), TEXT("FrontMetal"), TEXT("Glass") };

	// What is behind a window. M_Glass in make_city_materials.py asks the same questions, so nothing changes when the real rooms come.
	using ChaseNoise::Hash;
	FVector2f Plus(const FVector2f& P, float By) { return P + FVector2f(By, By); }
	bool IsLit(const FVector2f& Room, float Seed, bool bHome)
	{
		const float Own = Hash(Plus(Room, Seed));
		if (bHome)
		{
			return Own > 0.55f;
		}
		const float Group = Hash(Plus(FVector2f(FMath::FloorToFloat(Room.X / 3.f), Room.Y), Seed * 3.f));
		return (Group > 0.52f && Own > 0.14f) || Own > 0.94f || Hash(FVector2f(Room.Y, Seed)) > 0.94f;
	}
	float GetWarmth(const FVector2f& Room, float Seed, bool bHome)
	{
		return FMath::Clamp((bHome ? 0.85f : Hash(FVector2f(Seed, 7.f))) + (Hash(Plus(Room, Seed + 3.f)) - 0.5f) * 0.3f, 0.f, 1.f);
	}
	float GetPower(const FVector2f& Room, float Seed) { return 0.16f + 0.95f * FMath::Square(Hash(Plus(Room, Seed + 21.f))); }		// late at night most rooms are dim
	float GetBlind(const FVector2f& Window, float Seed)
	{
		const float Draw = Hash(Plus(Window, Seed + 9.f));
		return Draw > 0.66f ? 0.1f + (Draw - 0.66f) * 2.5f : 0.f;
	}
	int32 GetKind(const FVector2f& Room, float Seed, bool bHome)
	{
		const float Draw = Hash(Plus(Room, Seed + 33.f));
		if (bHome)
		{
			return Draw < 0.4f ? 5 : Draw < 0.7f ? 6 : 7;
		}
		const float Group = Hash(Plus(FVector2f(FMath::FloorToFloat(Room.X / 3.f) + 5.f, Room.Y + 3.f), Seed));
		return Draw < 0.16f ? 2 : Draw < 0.28f ? 3 : Draw < 0.36f ? 4 : Group < 0.6f ? 0 : 1;
	}
}

AChaseCity::AChaseCity()
{
	PrimaryActorTick.bCanEverTick = true;		// fronts come and go with the camera
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Static);
}

void AChaseCity::AddHouse(UStaticMeshComponent* Plain, const FTransform& Place, int32 Style, float Seed, bool bHome, float Base, float Floor, int32 Floors, float Thin, const TArray<float>& Sides)
{
	FChaseHouse& House = Houses.AddDefaulted_GetRef();
	House.Plain = Plain;
	House.Place = Place;
	House.Style = Style;
	House.Seed = Seed;
	House.bHome = bHome;
	House.Base = Base;
	House.Floor = Floor;
	House.Floors = Floors;
	House.Thin = Thin;
	House.Sides = Sides;
}

FVector AChaseCity::CountFronts() const
{
	FVector Found(0.0, 0.0, Houses.Num());
	for (const FLive& Live : Lives)
	{
		Found.X += Live.bShown ? 1.0 : 0.0;
		Found.Y += Live.Pieces;
	}
	return Found;
}

void AChaseCity::BeginPlay()
{
	Super::BeginPlay();
	const int32 Lost = Houses.RemoveAll([](const FChaseHouse& House) { return !House.Plain || House.Style < 0 || House.Style >= UE_ARRAY_COUNT(Styles) || House.Sides.Num() % 6 != 0; });
	if (Lost > 0 || Houses.IsEmpty() || Bays.Num() != UE_ARRAY_COUNT(Styles) || Bays.Contains(nullptr) || Rooms.Num() != 8 || Rooms.Contains(nullptr) || !Blind || !Pane || !Nothing)
	{
		UE_LOG(LogChase, Error, TEXT("%s: %d buildings are broken, %d are left; %d bays and %d rooms. Fronts stay flat if any piece is missing."), *GetName(), Lost, Houses.Num(), Bays.Num(), Rooms.Num());
		SetActorTickEnabled(false);
		return;
	}
	for (const FChaseHouse& House : Houses)
	{
		Bounds.Add(House.Plain->Bounds.GetBox());
	}
}

void AChaseCity::EndPlay(const EEndPlayReason::Type Why)
{
	for (FLive& Live : Lives)
	{
		Live.Work.Wait();
	}
	Super::EndPlay(Why);
}

float AChaseCity::GetAway(int32 House, const FVector& Eye) const
{
	return FMath::Sqrt(Bounds[House].ComputeSquaredDistanceToPoint(Eye));
}

AChaseCity::FFront AChaseCity::Plan(const FChaseHouse& House, int32 RoomKinds, double Inward)
{
	const int32 BlindAt = 1 + RoomKinds;
	FFront Front;
	Front.SetNum(RoomKinds + 3);
	const FStyle& Style = Styles[House.Style];
	const float Tall = House.Floor / Style.Floor;
	const float Seed = FMath::FloorToFloat(House.Seed * 997.f + 0.5f);
	auto Add = [&Front, &House](int32 Piece, const FVector& Metres, const FQuat& Turn, const FVector& Size, float Lamp, float Warm, float Own)
	{
		Front[Piece].Places.Add(FTransform(Turn, Metres * 100.0, Size) * House.Place);
		Front[Piece].Look.Append({ House.Seed, Lamp, Warm, Own });
	};
	for (int32 Side = 0; Side < House.Sides.Num(); Side += 6)
	{
		const FVector2D From(House.Sides[Side], House.Sides[Side + 1]);
		const FVector2D To(House.Sides[Side + 2], House.Sides[Side + 3]);
		const int32 Windows = FMath::RoundToInt32(House.Sides[Side + 4]);
		const int32 FirstCell = FMath::RoundToInt32(House.Sides[Side + 5]);
		const float Long = FVector2D::Distance(From, To);
		const FVector2D Way = (To - From) / FMath::Max(Long, 0.01f);
		const float Wide = Long / Windows;
		const FQuat Turn(FVector::ZAxisVector, FMath::Atan2(Way.Y, Way.X));
		auto At = [&](float Along, float Up) { return FVector(From + Way * Along, House.Base + Up); };
		// Where two sides meet at a sharp angle, or the building is thin, a full room would stick out of the other side.
		const FVector2D Back = FVector2D(-Way.Y, Way.X) * Inward;
		auto GetDepth = [&](float Along)
		{
			const FVector2D Eye = From + Way * FMath::Clamp(Along, 0.05f, Long - 0.05f) + Back * 0.05;
			double Free = RoomDeep;
			for (int32 Other = 0; Other < House.Sides.Num(); Other += 6)
			{
				if (Other == Side)
				{
					continue;
				}
				const FVector2D A(House.Sides[Other], House.Sides[Other + 1]);
				const FVector2D Run = FVector2D(House.Sides[Other + 2], House.Sides[Other + 3]) - A;
				const double Cross = FVector2D::CrossProduct(Back, Run);
				if (FMath::Abs(Cross) > 1.e-6)
				{
					const double Far = FVector2D::CrossProduct(A - Eye, Run) / Cross;
					const double Where = FVector2D::CrossProduct(A - Eye, Back) / Cross;
					if (Far > 0.0 && Where >= 0.0 && Where <= 1.0)
					{
						Free = FMath::Min(Free, Far - 0.25);
					}
				}
			}
			return Free;
		};
		// At a corner the rooms of the side before already lie behind the first windows.
		int32 Skip = Long > 12.f ? FMath::DivideAndRoundUp(FMath::CeilToInt32(RoomDeep / Wide), Style.Span) * Style.Span : 0;
		Skip = Skip > Windows / 2 ? 0 : Skip;
		Add(BlindAt + 1, At(0.f, 0.f), Turn, FVector(Long, 1.0, House.Floor * House.Floors), Windows, House.Floors, Hash(FVector2f(Side, Seed)));
		for (int32 Storey = 0; Storey < House.Floors; ++Storey)
		{
			const float Up = Storey * House.Floor;
			for (int32 Window = 0; Window < Windows; ++Window)
			{
				const FVector2f Cell(FirstCell + Window, Storey);
				Add(0, At(Window * Wide, Up), Turn, FVector(Wide / Style.Bay, House.Thin, Tall), 0.f, 0.f, Hash(Plus(Cell, Seed + 50.f)));
				if (const float Drop = GetBlind(Cell, Seed); Drop > 0.f)
				{
					Add(BlindAt, At(Window * Wide + Style.Pier * 0.5f * Wide / Style.Bay, Up + House.Floor - 0.04f), Turn, FVector(Wide * (1.f - Style.Pier / Style.Bay), 1.0, Drop * (House.Floor - Style.Band * Tall)), 0.f, 0.f, Hash(FVector2f(Storey, Seed)));
				}
			}
			for (int32 Window = Skip; Window < Windows; Window += Style.Span)
			{
				const FVector2f Room((FirstCell + Window) / Style.Span, Storey);
				const float Across = FMath::Min(Style.Span, Windows - Window) * Wide;
				const double Deep = FMath::Min3(GetDepth(Window * Wide), GetDepth(Window * Wide + Across * 0.5f), GetDepth(Window * Wide + Across));
				Add(1 + GetKind(Room, Seed, House.bHome), At(Window * Wide, Up), Turn, FVector(Across / RoomWide, FMath::Max(Deep, 0.4) / RoomDeep, House.Floor / RoomHigh), IsLit(Room, Seed, House.bHome) ? GetPower(Room, Seed) : 0.f, GetWarmth(Room, Seed, House.bHome), Hash(Plus(Room, Seed + 70.f)));
			}
		}
	}
	return Front;
}

void AChaseCity::Show(FLive& Live, bool bAll)
{
	const FChaseHouse& House = Houses[Live.House];
	FFront& Front = Live.Work.GetResult();
	// One kind of piece at a time, so that no frame has to wait for a whole building.
	while (Live.Next < Front.Num())
	{
		const int32 Index = Live.Next++;
		FPiece& Piece = Front[Index];
		if (Piece.Places.IsEmpty())
		{
			continue;
		}
		const bool bBlind = Index == Front.Num() - 2;
		const bool bPane = Index == Front.Num() - 1;
		UInstancedStaticMeshComponent* Part = NewObject<UInstancedStaticMeshComponent>(this);
		Part->SetMobility(EComponentMobility::Static);
		Part->SetStaticMesh(Index == 0 ? Bays[House.Style] : bPane ? Pane : bBlind ? Blind : Rooms[Index - 1]);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCastShadow(!bPane && !bBlind);
		Part->bVisibleInRayTracing = !bPane && !bBlind && TraceTest.GetValueOnGameThread() > 0.f;
		Part->bAffectDistanceFieldLighting = false;
		if (bPane)
		{
			Part->SetCullDistances(19000, 20500);		// M_Pane has faded out by then
		}
		Part->SetNumCustomDataFloats(LookSize);
		Part->SetupAttachment(RootComponent);
		Part->AddInstances(Piece.Places, false, true);
		Part->PerInstanceSMCustomData = MoveTemp(Piece.Look);
		Part->RegisterComponent();
		Live.Parts.Add(Part);
		Live.Pieces += Piece.Places.Num();
		if (!bAll)
		{
			break;
		}
	}
	if (Live.Next < Front.Num())
	{
		return;		// the flat front stays until every piece is there
	}
	for (const TCHAR* Slot : FlatSlots)
	{
		if (const int32 Index = House.Plain->GetMaterialIndex(Slot); Index != INDEX_NONE)
		{
			House.Plain->SetMaterial(Index, Nothing);
		}
	}
	Live.bShown = true;
}

void AChaseCity::Hide(FLive& Live)
{
	for (const TWeakObjectPtr<UInstancedStaticMeshComponent>& Part : Live.Parts)
	{
		if (Part.IsValid())
		{
			Part->DestroyComponent();
		}
	}
	for (const TCHAR* Slot : FlatSlots)
	{
		UStaticMeshComponent* Plain = Houses[Live.House].Plain;
		if (const int32 Index = Plain->GetMaterialIndex(Slot); Index != INDEX_NONE)
		{
			Plain->SetMaterial(Index, nullptr);		// back to the model's own
		}
	}
}

void AChaseCity::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager)
	{
		return;
	}
	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
	const float Reach = ReachTest.GetValueOnGameThread() > 0.f ? ReachTest.GetValueOnGameThread() : FrontReach;
	int32 Waiting = 0;
	for (int32 Index = Lives.Num() - 1; Index >= 0; --Index)
	{
		FLive& Live = Lives[Index];
		if (GetAway(Live.House, Eye) > Reach * LetGo && Live.Work.IsCompleted())
		{
			if (Live.Next > 0)
			{
				Hide(Live);
			}
			Lives.RemoveAtSwap(Index);
			continue;
		}
		Waiting += Live.bShown ? 0 : 1;
	}
	// The nearest buildings without a front go first.
	TArray<TPair<float, int32>, TInlineAllocator<64>> Wanted;
	for (int32 House = 0; House < Houses.Num(); ++House)
	{
		const float Away = GetAway(House, Eye);
		if (Away < Reach && !Lives.ContainsByPredicate([House](const FLive& Live) { return Live.House == House; }))
		{
			Wanted.Emplace(Away, House);
		}
	}
	Wanted.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	for (const TPair<float, int32>& One : Wanted)
	{
		if (Waiting >= PlanAtOnce && One.Key > Cut)
		{
			break;
		}
		FLive& Live = Lives.AddDefaulted_GetRef();
		Live.House = One.Value;
		const int32 Kinds = Rooms.Num();
		const double Inward = Kinds > 0 && Rooms[0] && Rooms[0]->GetBounds().Origin.Y < 0.0 ? -1.0 : 1.0;		// which way the rooms go back from the window
		Live.Work = UE::Tasks::Launch(UE_SOURCE_LOCATION, [House = Houses[One.Value], Kinds, Inward] { return Plan(House, Kinds, Inward); });
		++Waiting;
	}
	const double Began = FPlatformTime::Seconds();
	for (FLive& Live : Lives)
	{
		const bool bNow = !Live.bShown && GetAway(Live.House, Eye) < Cut;
		while (!Live.bShown && (bNow || (FPlatformTime::Seconds() - Began < ShowTime && Live.Work.IsCompleted())))
		{
			Show(Live, bNow);
		}
	}
}
