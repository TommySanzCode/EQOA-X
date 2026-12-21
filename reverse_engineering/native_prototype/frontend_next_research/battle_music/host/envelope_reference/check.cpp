// Adapted PCSX2 test wrapper; GPL-3.0-or-later. No audio output.
// Reference methods below: Copyright2002-2026 PCSX2 Dev Team.
#include <algorithm>
#include <array>
#include <cassert>
#include <climits>
#include <cstdint>
#include <iostream>
using s32=std::int32_t;using s16=std::int16_t;using u32=std::uint32_t;
#define pxAssume(x) assert(x)
struct V_ADSR {
 enum{PHASE_STOPPED,PHASE_ATTACK,PHASE_DECAY,PHASE_SUSTAIN,PHASE_RELEASE};
 struct Cache{bool Decr=false,Exp=false;int Shift=0,Step=0,Target=0;};
 std::array<Cache,5>CachedPhases{};
 // All decoded fields come from the recovered original ADSR1=ADSR2=0.
 int AttackMode=0,AttackShift=0,AttackStep=0,DecayShift=0,SustainLevel=0;
 int SustainDir=0,SustainMode=0,SustainShift=0,SustainStep=0,ReleaseMode=0,ReleaseShift=0;
 int Phase=0,Value=0;u32 Counter=0;
 void UpdateCache();bool Calculate(int);void Attack();void Release();
};
static constexpr s32 ADSR_MAX_VOL = 0x7fff;

void V_ADSR::UpdateCache()
{
	CachedPhases[PHASE_ATTACK].Decr = false;
	CachedPhases[PHASE_ATTACK].Exp = AttackMode;
	CachedPhases[PHASE_ATTACK].Shift = AttackShift;
	CachedPhases[PHASE_ATTACK].Step = 7 - AttackStep;
	CachedPhases[PHASE_ATTACK].Target = ADSR_MAX_VOL;

	CachedPhases[PHASE_DECAY].Decr = true;
	CachedPhases[PHASE_DECAY].Exp = true;
	CachedPhases[PHASE_DECAY].Shift = DecayShift;
	CachedPhases[PHASE_DECAY].Step = -8;
	CachedPhases[PHASE_DECAY].Target = (SustainLevel + 1) << 11;

	CachedPhases[PHASE_SUSTAIN].Decr = SustainDir;
	CachedPhases[PHASE_SUSTAIN].Exp = SustainMode;
	CachedPhases[PHASE_SUSTAIN].Shift = SustainShift;
	CachedPhases[PHASE_SUSTAIN].Step = 7 - SustainStep;

	if (CachedPhases[PHASE_SUSTAIN].Decr)
		CachedPhases[PHASE_SUSTAIN].Step = ~CachedPhases[PHASE_SUSTAIN].Step;

	CachedPhases[PHASE_SUSTAIN].Target = 0;

	CachedPhases[PHASE_RELEASE].Decr = true;
	CachedPhases[PHASE_RELEASE].Exp = ReleaseMode;
	CachedPhases[PHASE_RELEASE].Shift = ReleaseShift;
	CachedPhases[PHASE_RELEASE].Step = -8;
	CachedPhases[PHASE_RELEASE].Target = 0;
}

bool V_ADSR::Calculate(int voiceidx)
{
	pxAssume(Phase != PHASE_STOPPED);

	auto& p = CachedPhases.at(Phase);

	// maybe not correct for the "infinite" settings
	u32 counter_inc = 0x8000 >> std::max(0, p.Shift - 11);
	s32 level_inc = p.Step << std::max(0, 11 - p.Shift);

	if (p.Exp)
	{
		if (!p.Decr && Value > 0x6000)
		{
			counter_inc >>= 2;
		}

		if (p.Decr)
		{
			level_inc = (s16)((level_inc * Value) >> 15);
		}
	}

	counter_inc = std::max<u32>(1, counter_inc);
	Counter += counter_inc;

	if (Counter >= 0x8000)
	{
		Counter = 0;
		Value = std::clamp<s32>(Value + level_inc, 0, INT16_MAX);
	}

	// Stay in sustain until key off or silence
	if (Phase == PHASE_SUSTAIN)
	{
		return Value != 0;
	}

	// Check if target is reached to advance phase
	if ((!p.Decr && Value >= p.Target) || (p.Decr && Value <= p.Target))
	{
		Phase++;
	}

	// All phases done, stop the voice
	if (Phase > PHASE_RELEASE)
	{
		return false;
	}

	return true;
}

void V_ADSR::Attack()
{
	Phase = PHASE_ATTACK;
	Counter = 0;
	Value = 0;
}

void V_ADSR::Release()
{
	if (Phase != PHASE_STOPPED)
	{
		Phase = PHASE_RELEASE;
		Counter = 0;
	}
}


int main(){unsigned checks=0;
 for(int phase=1;phase<=4;++phase)for(int level=0;level<=32767;++level){
  V_ADSR a;a.UpdateCache();a.Phase=phase;a.Value=level;
  bool live=a.Calculate(46);int want=level,next=phase;
  if(phase==1){want=std::min(32767,level+14336);if(want>=32767)next=2;}
  if(phase==2){want=level+int((std::int64_t(-16384)*level)>>15);if(want<=2048)next=3;}
  if(phase==3)want=std::min(32767,level+14336);
  if(phase==4){want=std::max(0,level-16384);if(want==0)next=5;}
  assert(a.Value==want&&a.Phase==next&&live==(next<=4));++checks;
 }
 for(int value=1;value<=32767;++value){V_ADSR a;a.UpdateCache();a.Phase=3;a.Value=value;
  a.Release();assert(a.Phase==4&&a.Value==value);unsigned samples=0;
  while(a.Calculate(46)){++samples;assert(samples<=1);}++samples;
  assert(samples==unsigned(value<=16384?1:2));++checks;
 }
 V_ADSR a;a.UpdateCache();a.Attack();int wanted[]={14336,28672,32767,16383,8191,4095,2047,16383,30719,32767};
 for(int n:wanted){assert(a.Calculate(46));assert(a.Value==n);++checks;}
 std::cout<<checks<<" checks\n";
}
