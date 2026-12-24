#include "ChaseHUD.h"
#include "ChaseDirector.h"
#include "ChaseGameMode.h"
#include "ChaseHero.h"
#include "ChaseHelicopter.h"
#include "ChaseMovementComponent.h"
#include "ChaseRoute.h"
#include "EngineUtils.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "HAL/IConsoleManager.h"

void AChaseHUD::DrawLabel(const FString& Text, float X, float Y, float Scale, const FLinearColor& Colour, bool bCentred)
{
	UFont* Font = GEngine->GetLargeFont();
	float Width = 0.f;
	float Height = 0.f;
	GetTextSize(Text, Width, Height, Font, Scale);
	const float Left = bCentred ? X - Width * 0.5f : X;
	DrawText(Text, FLinearColor(0.f, 0.f, 0.f, 0.8f), Left + 2.f, Y + 2.f, Font, Scale);
	DrawText(Text, Colour, Left, Y, Font, Scale);
}

namespace
{
	TAutoConsoleVariable<int32> FilmTest(TEXT("chase.Film"), 0, TEXT("1 leaves everything off the picture that a film would not show."));
	bool IsFilming() { return FilmTest.GetValueOnGameThread() != 0; }
	FString ToClock(float Seconds)
	{
		return FString::Printf(TEXT("%d:%04.1f"), FMath::FloorToInt32(Seconds / 60.f), FMath::Fmod(Seconds, 60.f));
	}
}

void AChaseHUD::DrawHelicopterMark(const AChaseRoute& Route, float Size)
{
	const FVector Target = Route.GetHelicopter()->GetActorLocation();
	const FVector ToTarget = Target - PlayerOwner->PlayerCameraManager->GetCameraLocation();
	const FRotationMatrix View(PlayerOwner->PlayerCameraManager->GetCameraRotation());
	const FString Metres = FString::Printf(TEXT("%.0f m"), FVector::Dist(Target, GetOwningPawn()->GetActorLocation()) / 100.f);
	const FLinearColor Colour = FMath::Lerp(FLinearColor(1.f, 0.2f, 0.15f), FLinearColor(1.f, 0.9f, 0.6f), FMath::Clamp(Route.GetCloseness() * 2.f, 0.f, 1.f));
	const FVector Mark = Project(Target);
	const float Edge = 70.f * Size;
	if (FVector::DotProduct(ToTarget, View.GetUnitAxis(EAxis::X)) > 0.f && Mark.X > Edge && Mark.X < Canvas->ClipX - Edge)
	{
		const float Y = FMath::Clamp(Mark.Y, 190.f * Size, Canvas->ClipY - 150.f * Size);
		DrawLabel(Metres, Mark.X, Y - 62.f * Size, 1.9f * Size, Colour, true);
		return;
	}
	// Out of view: an arrow at the side he should turn to.
	const bool bRight = FVector::DotProduct(ToTarget, View.GetUnitAxis(EAxis::Y)) > 0.f;
	DrawLabel(bRight ? Metres + TEXT("  >>") : TEXT("<<  ") + Metres, bRight ? Canvas->ClipX - 130.f * Size : 130.f * Size, Canvas->ClipY * 0.45f, 2.6f * Size, Colour, true);
}

void AChaseHUD::DrawChase(const AChaseRoute& Route, float Size)
{
	const float MidX = Canvas->ClipX * 0.5f;
	const EChaseState State = Route.GetState();
	if (State == EChaseState::Caught || State == EChaseState::Waiting)
	{
		return;
	}
	if (State == EChaseState::Lost)
	{
		const float Shown = 1.f - FMath::Clamp(Route.GetLostTime() - 2.5f, 0.f, 1.f);
		if (Shown > 0.f)
		{
			DrawLabel(Route.GetFailText(), MidX, Canvas->ClipY * 0.2f, 4.5f * Size, FLinearColor(1.f, 0.25f, 0.2f, Shown), true);
		}
		DrawLabel(TEXT("The city is yours.    R  -  back to the chase"), MidX, Canvas->ClipY * 0.9f, 1.9f * Size, FLinearColor(1.f, 1.f, 1.f, 0.8f), true);
		return;
	}
	DrawHelicopterMark(Route, Size);

	// How close he is: full right behind them, empty when they are about to get away.
	const float Width = 460.f * Size;
	const float Top = 92.f * Size;
	const float Close = Route.GetCloseness();
	DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), MidX - Width * 0.5f - 3.f * Size, Top - 3.f * Size, Width + 6.f * Size, 20.f * Size);
	DrawRect(FMath::Lerp(FLinearColor(1.f, 0.1f, 0.08f), FLinearColor(0.35f, 0.9f, 0.5f), FMath::Clamp(Close * 1.6f, 0.f, 1.f)), MidX - Width * 0.5f, Top, Width * Close, 14.f * Size);
	DrawLabel(ToClock(Route.GetRunTime()), Canvas->ClipX - 170.f * Size, Top - 10.f * Size, 2.2f * Size, FLinearColor::White, false);

	const float Seconds = Route.GetSecondsToLose();
	if (Seconds >= 0.f)
	{
		DrawLabel(FString::Printf(TEXT("THEY ARE GETTING AWAY   %.0f"), FMath::CeilToFloat(Seconds)), MidX, Top + 28.f * Size, 2.6f * Size, FLinearColor(1.f, 0.25f, 0.2f), true);
	}
	if (State == EChaseState::Chasing && !Route.GetHint().IsEmpty())
	{
		DrawLabel(Route.GetHint(), MidX, Canvas->ClipY * 0.72f, 2.1f * Size, FLinearColor(1.f, 1.f, 1.f, 0.95f), true);
	}
	const float Dark = Route.GetDarkness();
	if (Dark > 0.f)
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, Dark), 0.f, 0.f, Canvas->ClipX, Canvas->ClipY);
	}
}

void AChaseHUD::DrawScene(const AChaseDirector& Scene, float Size)
{
	constexpr float BarHigh = 0.115f;		// share of the picture under each black bar
	const float MidX = Canvas->ClipX * 0.5f;
	if (Scene.GetDarkness() > 0.f)
	{
		DrawRect(FLinearColor(0.f, 0.f, 0.f, Scene.GetDarkness()), 0.f, 0.f, Canvas->ClipX, Canvas->ClipY);
	}
	const float High = Canvas->ClipY * BarHigh * FMath::InterpEaseInOut(0.f, 1.f, Scene.GetBars(), 2.f);
	DrawRect(FLinearColor::Black, 0.f, 0.f, Canvas->ClipX, High);
	DrawRect(FLinearColor::Black, 0.f, Canvas->ClipY - High, Canvas->ClipX, High);
	const float Opening = Scene.GetOpeningTime();
	if (Opening >= 0.f && !IsFilming())
	{
		const float Shown = FMath::Clamp((Opening - 3.f) / 1.5f, 0.f, 0.75f);
		DrawLabel(TEXT("RIGHT MOUSE  -  STOMP"), MidX, Canvas->ClipY - High * 0.68f, 1.7f * Size, FLinearColor(1.f, 1.f, 1.f, Shown), true);
	}
	const float Ending = Scene.GetEndingTime();
	const AChaseRoute* Route = ChaseRoute.Get();
	if (Ending > 9.5f && Route)
	{
		const float Shown = FMath::Clamp((Ending - 9.5f) / 1.5f, 0.f, 1.f);
		DrawLabel(TEXT("GOT IT"), MidX, Canvas->ClipY * 0.36f, 6.f * Size, FLinearColor(1.f, 0.9f, 0.6f, Shown), true);
		DrawLabel(FString::Printf(TEXT("%s        falls  %d        best  %s"), *ToClock(Route->GetRunTime()), Route->GetFails(), *ToClock(Route->GetBestTime())), MidX, Canvas->ClipY * 0.50f, 2.2f * Size, FLinearColor(1.f, 1.f, 1.f, Shown), true);
	}
	if (Ending > 2.5f && !IsFilming())
	{
		DrawLabel(TEXT("R  -  run it again"), MidX, Canvas->ClipY - High * 0.68f, 1.7f * Size, FLinearColor(1.f, 1.f, 1.f, 0.75f), true);
	}
}

void AChaseHUD::DrawHUD()
{
	Super::DrawHUD();
	const AChaseHero* Hero = Cast<AChaseHero>(GetOwningPawn());
	if (!Hero || !Canvas)
	{
		return;
	}
	const float Size = Canvas->ClipY / 1080.f;
	const float MidX = Canvas->ClipX * 0.5f;
	const float MidY = Canvas->ClipY * 0.5f;
	const UChaseMovementComponent* Movement = Hero->GetChaseMovement();

	if (!ChaseRoute.IsValid())
	{
		const TActorIterator<AChaseRoute> Found(GetWorld());
		ChaseRoute = Found ? *Found : nullptr;
	}
	if (const AChaseGameMode* Mode = GetWorld()->GetAuthGameMode<AChaseGameMode>(); Mode && !Mode->GetQualityText().IsEmpty())
	{
		DrawLabel(Mode->GetQualityText(), MidX, Canvas->ClipY * 0.14f, 2.4f * Size, FLinearColor::White, true);
	}
	if (!Director.IsValid())
	{
		const TActorIterator<AChaseDirector> Found(GetWorld());
		Director = Found ? *Found : nullptr;
	}
	if (Director.IsValid() && (Director->GetBars() > 0.f || Director->GetDarkness() > 0.f || Director->GetEndingTime() >= 0.f))
	{
		DrawScene(*Director, Size);
		if (Director->GetOpeningTime() >= 0.f || Director->GetEndingTime() >= 0.f)
		{
			return;		// a film has no meters on it
		}
	}
	if (IsFilming())
	{
		return;
	}
	if (const AChaseRoute* Route = ChaseRoute.Get(); Route && Route->GetHelicopter())
	{
		DrawChase(*Route, Size);
	}

	if (Hero->IsWaitingToStomp())
	{
		DrawLabel(TEXT("RIGHT MOUSE  -  STOMP"), MidX, Canvas->ClipY * 0.86f, 2.4f * Size, FLinearColor(1.f, 0.25f, 0.2f), true);
	}
	else
	{
		DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.7f), MidX - 2.f * Size, MidY - 2.f * Size, 4.f * Size, 4.f * Size);
		const USceneComponent* Bar = Hero->GetGrabBar();
		if (Bar || (Hero->HasGrappleTarget() && !Movement->IsGrappling()))
		{
			FVector Mark = Project(Bar ? Bar->GetComponentLocation() : Hero->GetGrappleTarget());
			// A hook above or beside the view keeps its marker at the screen edge.
			Mark.X = FMath::Clamp(Mark.X, 80.f * Size, Canvas->ClipX - 80.f * Size);
			Mark.Y = FMath::Clamp(Mark.Y, 150.f * Size, Canvas->ClipY - 150.f * Size);
			if (Mark.Z > 0.f)
			{
				const float Half = 9.f * Size;
				const FLinearColor Green(0.3f, 1.f, 0.5f, 0.9f);
				DrawLine(Mark.X - Half, Mark.Y, Mark.X, Mark.Y - Half, Green, 2.f);
				DrawLine(Mark.X, Mark.Y - Half, Mark.X + Half, Mark.Y, Green, 2.f);
				DrawLine(Mark.X + Half, Mark.Y, Mark.X, Mark.Y + Half, Green, 2.f);
				DrawLine(Mark.X, Mark.Y + Half, Mark.X - Half, Mark.Y, Green, 2.f);
				DrawLabel(TEXT("E"), Mark.X, Mark.Y - 58.f * Size, 2.6f * Size, Green, true);
			}
		}
		const float Grip = Movement->GetWallGripLeft();
		if (Grip > 0.f)
		{
			const float Width = 220.f * Size;
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), MidX - Width * 0.5f, Canvas->ClipY * 0.8f, Width, 8.f * Size);
			DrawRect(FLinearColor(0.3f, 0.8f, 1.f), MidX - Width * 0.5f, Canvas->ClipY * 0.8f, Width * Grip, 8.f * Size);
		}
		if (Movement->GetCharge() > 0.f)
		{
			const float Width = 300.f * Size;
			DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), MidX - Width * 0.5f, Canvas->ClipY * 0.8f, Width, 12.f * Size);
			DrawRect(FLinearColor(1.f, 0.25f, 0.2f), MidX - Width * 0.5f, Canvas->ClipY * 0.8f, Width * Movement->GetCharge(), 12.f * Size);
		}
	}

	const float KmPerHour = Movement->Velocity.Size() * 0.036f;
	DrawLabel(FString::Printf(TEXT("%.0f km/h   %s"), KmPerHour, *Hero->GetMoveName()), 40.f * Size, Canvas->ClipY - 80.f * Size, 2.2f * Size, FLinearColor::White, false);
	DrawLabel(TEXT("WASD run    SHIFT sprint    SPACE jump    RIGHT MOUSE hold + release: stomp launch    E grab    R restart    F2 picture    ESC quit"), 40.f * Size, 30.f * Size, 1.6f * Size, FLinearColor(1.f, 1.f, 1.f, 0.85f), false);
}
