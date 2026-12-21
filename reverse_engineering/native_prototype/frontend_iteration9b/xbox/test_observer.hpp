#pragma once
#include <cstdint>
#include "../native/runtime.hpp"
#include "run_log.hpp"
namespace eqoa_runtime_xbox {
// Passive debugger telemetry, never an input or game-service interface.
// Read sequence before/after; accept only equal even values. No disk/network IO.
enum ObserverWord : unsigned { ObsMagic,ObsVersion,ObsWords,ObsSequence,ObsBuild,
 ObsPhase,ObsFrames,ObsPresented,ObsDraws,ObsMissing,ObsUnsupported,ObsTitle,
 ObsOptionsVisible,ObsOptionsPage,ObsMemory,ObsEulaScroll,ObsEulaSelection,
 ObsEulaNotice,ObsStorageSession,ObsStorageLoad,ObsStorageSave,ObsMovieFrames,
 ObsMovieVisible,ObsMovieEnd,ObsLogEnabled,ObsLogStage,ObsLogError,ObsStopped,
 ObsPlayRequests,ObsPlayBoundary,ObsPlayStatus,ObsPlaySession,ObserverWords };
void observer_ui(const eqoa_frontend::RuntimeReport&,const eqoa_frontend::RuntimeStorageReport&,const RunLogStatus&,const eqoa_frontend::RuntimePlayReport&,bool presented);
void observer_movie_begin();
void observer_movie_frame(bool visible);
void observer_movie_end(int result);
void observer_stopped();
// Separate block leaves the32-word UI/movie layout intact. Sequence is local
// to this block; UiSequence associates it with the preceding UI publication.
enum PreparationObserverWord : unsigned { PrepMagic,PrepVersion,PrepWords,PrepSequence,PrepBuild,
 PrepUiSequence,PrepAttached,PrepReady,PrepCounter,PrepNode,PrepActive,PrepChildRegistered,
 PrepPending,PrepSessionCommitted,PrepMemoryBoundary,PrepTitleBoundary,PrepAdapterBoundary,
 PrepBackendBoundary,PrepViewBoundary,PrepIoStage,PrepIoError,PrepCopyStatus,
 PrepExternalCopyEnforced,PrepReserved,PreparationObserverWords };
void observer_preparation(const eqoa_frontend::RuntimePreparationReport&);
// Independent BGM block: full64-bit counters retain both halves; no service
// calls occur during publication. UiSequence identifies the preceding frame.
enum BattleObserverWord : unsigned { BgmMagic,BgmVersion,BgmWords,BgmSequence,BgmBuild,BgmUiSequence,
 BgmAttached,BgmFileOpen,BgmAudible,BgmReadPending,BgmPlayPending,BgmStopPending,
 BgmRpcBusy,BgmRpcFault,BgmReported,BgmPhase,BgmBoundary,BgmFileResult,
 BgmControlBoundary,BgmTrack,BgmFadeDirection,BgmFadeBits,BgmClassVolumeBits,
 BgmLeftAddress,BgmRightAddress,BgmFileError,BgmFileBytes,BgmPlayerFault,
 BgmReadsLow,BgmReadsHigh,BgmTransfersLow,BgmTransfersHigh,BgmKeyOnsLow,BgmKeyOnsHigh,
 BgmKeyOffsLow,BgmKeyOffsHigh,BgmEofsLow,BgmEofsHigh,BgmVblanksLow,BgmVblanksHigh,
 BgmStopRequestsLow,BgmStopRequestsHigh,BgmStopAcksLow,BgmStopAcksHigh,
 BgmBatchesLow,BgmBatchesHigh,BgmBusyFlushesLow,BgmBusyFlushesHigh,
 BgmSelection,BgmClass0VolumeBits,BgmClass1VolumeBits,BgmReserved,BattleObserverWords };
void observer_battle(const eqoa_frontend::RuntimeBattleReport&,unsigned selection,float class0_volume,float class1_volume);
// Independently sequenced read-only index/notice state, tied to the preceding
// UI publication. No native IO, network query, or focus change is performed.
enum NetworkObserverWord : unsigned { NetMagic,NetVersion,NetWords,NetSequence,NetBuild,NetUiSequence,
 NetAttached,NetQueried,NetCompleted,NetAbsent,NetHandleOwned,NetQueries,NetError,NetCloseError,NetBytes,
 NetReadBoundary,NetCountBoundary,NetType0Count,NetOriginalResult,NetNoticeConfigured,NetNoticeVisible,
 NetNoticeFocused,NetNoticeBoundary,NetNoticeRows,NetNoticeSelection,NetWindowMargin,NetWindowHeight,
 NetReserved0,NetReserved1,NetReserved2,NetReserved3,NetReserved4,NetworkObserverWords };
void observer_network(const eqoa_frontend::RuntimeNetworkReport&);
}
extern "C" volatile std::uint32_t eqoa_test_observer[eqoa_runtime_xbox::ObserverWords];
extern "C" volatile std::uint32_t eqoa_preparation_observer[eqoa_runtime_xbox::PreparationObserverWords];
extern "C" volatile std::uint32_t eqoa_battle_observer[eqoa_runtime_xbox::BattleObserverWords];
extern "C" volatile std::uint32_t eqoa_network_observer[eqoa_runtime_xbox::NetworkObserverWords];
