#include "ChaseHUD.h"
#include "ChaseHero.h"
#include "ChaseMovementComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"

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

	if (Hero->IsWaitingToStomp())
	{
		DrawLabel(TEXT("RIGHT MOUSE  -  STOMP"), MidX, Canvas->ClipY * 0.86f, 2.4f * Size, FLinearColor(1.f, 0.25f, 0.2f), true);
	}
	else
	{
		DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.7f), MidX - 2.f * Size, MidY - 2.f * Size, 4.f * Size, 4.f * Size);
		if (Hero->HasGrappleTarget() && !Movement->IsGrappling())
		{
			FVector Mark = Project(Hero->GetGrappleTarget());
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
	DrawLabel(TEXT("WASD run    SHIFT sprint    SPACE jump    RIGHT MOUSE hold + release: stomp launch    E grab a lit hook    R restart"), 40.f * Size, 30.f * Size, 1.6f * Size, FLinearColor(1.f, 1.f, 1.f, 0.85f), false);
}
