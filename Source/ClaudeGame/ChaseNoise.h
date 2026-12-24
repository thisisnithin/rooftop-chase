#pragma once

#include "CoreMinimal.h"

/** The same sums as hash, noise and cloud in Tools/make_city_materials.py, so the game knows what the graphics card draws. Keep them the same. */
namespace ChaseNoise
{
	inline float Part(float X) { return X - FMath::FloorToFloat(X); }

	inline float Hash(FVector2f P)
	{
		P = FVector2f(Part(P.X * 0.1031f), Part(P.Y * 0.1030f));
		const float Add = P.X * (P.Y + 33.33f) + P.Y * (P.X + 33.33f);
		P += FVector2f(Add, Add);
		return Part((P.X + P.Y) * P.X);
	}

	inline float Noise(const FVector2f& P)
	{
		const FVector2f I(FMath::FloorToFloat(P.X), FMath::FloorToFloat(P.Y));
		FVector2f F = P - I;
		F = F * F * (FVector2f(3.f, 3.f) - F * 2.f);
		return FMath::Lerp(FMath::Lerp(Hash(I), Hash(I + FVector2f(1.f, 0.f)), F.X), FMath::Lerp(Hash(I + FVector2f(0.f, 1.f)), Hash(I + FVector2f(1.f, 1.f)), F.X), F.Y);
	}

	inline float Cloud(const FVector2f& P)
	{
		auto Shift = [](const FVector2f& Q, float By) { return Q + FVector2f(By, By); };
		return Noise(P) * 0.5f + Noise(Shift(P * 2.03f, 17.f)) * 0.27f + Noise(Shift(P * 4.1f, 5.f)) * 0.15f + Noise(Shift(P * 8.3f, 9.f)) * 0.08f;
	}
}
